from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.ai_agent import BankingAIAgent
from services.banking_data_service import BankingDataService
from services.location_service import LocationService
from services.nearby_answer import is_location_query, answer_location_query
from services.intent_router import IntentRouter, CONVERSATIONAL, BANK_SPECIFIC, LOCATION, GOODBYE, THANKS
from models.user import db, User, ChatSession, ChatMessage
from sqlalchemy import func
import json
import uuid
from utils.rate_limit import rate_limit

chat_bp = Blueprint('chat', __name__)

# Explicit "no specific bank" choice; sent by the frontend as the bank name.
GENERAL_BANK = 'All Banks (General)'
ai_agent = BankingAIAgent()
banking_service = BankingDataService()
location_service = LocationService()
intent_router = IntentRouter(ai_agent.client, banking_service.get_banks_list())


def _recent_history(session_id, user_id, limit=8):
    """Last few messages of this chat (oldest first), for follow-up questions."""
    session = ChatSession.query.filter_by(session_id=session_id, user_id=user_id).first()
    if not session:
        return []
    rows = ChatMessage.query.filter_by(session_id=session_id)\
        .order_by(ChatMessage.id.desc()).limit(limit).all()
    return [{'role': m.role, 'content': m.content} for m in reversed(rows)]


def _get_or_create_session(user_id, session_id, bank_name):
    """Return the user's session, creating it on first message. None if it belongs to someone else."""
    session = ChatSession.query.filter_by(session_id=session_id).first() if session_id else None
    if session is None:
        session = ChatSession(session_id=session_id or str(uuid.uuid4()),
                              user_id=user_id, bank_name=bank_name)
        db.session.add(session)
    elif session.user_id != user_id:
        return None
    if bank_name:
        session.bank_name = bank_name
    # Commit now so no write lock is held while the AI is answering
    db.session.commit()
    return session


def _save_exchange(session, question, answer, sources, bank_name):
    """Persist one question and its reply; history must never break the chat."""
    try:
        db.session.add(ChatMessage(session_id=session.session_id, role='user',
                                   content=question, bank_name=bank_name))
        db.session.add(ChatMessage(session_id=session.session_id, role='bot',
                                   content=answer, sources=json.dumps(sources or []),
                                   bank_name=bank_name))
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Could not save chat history: {e}")


def _owned_session(user_id, session_id):
    return ChatSession.query.filter_by(session_id=session_id, user_id=user_id).first()

@chat_bp.route('/chat', methods=['POST'])
@jwt_required()
@rate_limit('chat', [(20, 60), (300, 86400)])
def chat():
    """Process chat message"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        query = data.get('message')
        session_id = data.get('session_id') or str(uuid.uuid4())
        bank_name = data.get('bank_name')
        language = data.get('language', 'en')
        
        if not query or not str(query).strip():
            return jsonify({'error': 'Message is required'}), 400
        query = str(query).strip()[:4000]

        # Answering our "which bank?" question by typing it ("SBI") instead of clicking:
        # answer the original question for that bank.
        pending = (data.get('pending_question') or '').strip()[:4000]
        if pending:
            typed_bank = intent_router.detect_bank(query)
            if typed_bank and len(query) <= 60:
                query, bank_name = pending, typed_bank

        user = User.query.filter_by(public_id=user_id).first()
        # Registered users are greeted by first name; guests get a neutral greeting
        name = user.username.split()[0] if user and not user.is_guest else None
        history = _recent_history(session_id, user_id)

        # 1) Understand the message: intent + any bank named in it ("SBI min balance")
        routed = {}
        if is_location_query(query):
            intent, mentioned_bank = LOCATION, intent_router.detect_bank(query)
        else:
            routed = intent_router.classify(query, history, language)
            intent, mentioned_bank = routed['intent'], routed['bank']

        chosen = None if bank_name in (None, '', GENERAL_BANK) else bank_name
        effective_bank = mentioned_bank or chosen
        print(f"[CHAT] intent={intent} chosen={bank_name!r} mentioned={mentioned_bank!r}")

        base = {
            'session_id': session_id,
            'language': language,
            'sources': [],
            # Tell the UI to switch the bank selector when the user named a bank
            'detected_bank': next((b for b in (mentioned_bank, bank_name)
                                   if b and b != GENERAL_BANK and b != data.get('bank_name')), None),
        }

        # 2) Greetings, thanks, small talk, off-topic: reply right away, no bank needed
        if intent in CONVERSATIONAL:
            session = _get_or_create_session(user_id, session_id, effective_bank or bank_name or None)
            if session is None:
                return jsonify({'error': 'Chat not found'}), 404
            reply = intent_router.conversational_reply(query, intent, language, name, effective_bank, history)
            suggestions = [] if intent in (GOODBYE,) else intent_router.starter_suggestions(effective_bank)
            if intent == THANKS:
                suggestions = suggestions[:2]
            _save_exchange(session, query, reply, [], effective_bank or bank_name)
            return jsonify({**base, 'response': reply, 'follow_ups': suggestions}), 200

        # 3) A bank-specific question with no bank anywhere: ask which bank
        if intent == BANK_SPECIFIC and not effective_bank and bank_name != GENERAL_BANK:
            return jsonify({
                **base,
                'response': intent_router.ask_bank_text(language, routed.get('ask_bank')),
                'pending_question': query,
                'needs_bank': True,
                'banks': [GENERAL_BANK] + banking_service.get_banks_list()
            }), 200

        session = _get_or_create_session(user_id, session_id, effective_bank or bank_name or None)
        if session is None:
            return jsonify({'error': 'Chat not found'}), 404

        # 4) "ATM / branch near me": real nearby places (any bank if none chosen)
        if intent == LOCATION:
            result = answer_location_query(
                location_service,
                query,
                bank_name=effective_bank,
                coords=data.get('location'),
            )
            # Only save real answers, not the "share your location" prompt
            if not result['needs_location']:
                _save_exchange(session, query, result['answer'], [], effective_bank)
            return jsonify({
                **base,
                'response': result['answer'],
                'needs_location': result['needs_location'],
            }), 200

        # 5) Banking question: answer for the bank, or generally for any bank
        response = ai_agent.process_query(
            user_id=user_id,
            session_id=session_id,
            query=query,
            bank_name=effective_bank,
            language=language,
            history=history,
            user_name=name,
        )
        _save_exchange(session, query, response['answer'], response['sources'], effective_bank)

        return jsonify({
            **base,
            'response': response['answer'],
            'sources': response['sources'],
            'language': response['language'],
            'follow_ups': response.get('follow_ups', []),
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/chat/new-session', methods=['POST'])
@jwt_required()
def new_session():
    """Create a new chat session"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        bank_name = data.get('bank_name')
        
        session = ChatSession(
            user_id=user_id,
            bank_name=bank_name
        )
        
        db.session.add(session)
        db.session.commit()
        
        return jsonify({
            'session': session.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/chat/sessions', methods=['GET'])
@jwt_required()
def get_sessions():
    """List the user's chats that have messages, newest activity first."""
    try:
        user_id = get_jwt_identity()
        limit = min(max(int(request.args.get('limit', 50)), 1), 100)

        stats = db.session.query(
            ChatMessage.session_id,
            func.count(ChatMessage.id).label('count'),
            func.max(ChatMessage.created_at).label('updated_at'),
            func.min(ChatMessage.id).label('first_id'),
        ).group_by(ChatMessage.session_id).subquery()

        rows = db.session.query(ChatSession, stats.c.count, stats.c.updated_at, ChatMessage.content)\
            .join(stats, stats.c.session_id == ChatSession.session_id)\
            .join(ChatMessage, ChatMessage.id == stats.c.first_id)\
            .filter(ChatSession.user_id == user_id)\
            .order_by(stats.c.updated_at.desc())\
            .limit(limit).all()

        sessions = []
        for session, count, updated_at, first_message in rows:
            if intent_router.quick_intent(first_message):
                better = ChatMessage.query.filter_by(session_id=session.session_id, role='user')\
                    .order_by(ChatMessage.id.asc()).limit(6).all()
                first_message = next((m.content for m in better if not intent_router.quick_intent(m.content)),
                                     first_message)
            title = ' '.join(first_message.split())
            sessions.append({
                'session_id': session.session_id,
                'title': title[:60] + ('…' if len(title) > 60 else ''),
                'bank_name': session.bank_name,
                'message_count': count,
                'created_at': session.created_at.isoformat() + 'Z',
                'updated_at': updated_at.isoformat() + 'Z',
            })
        return jsonify({'sessions': sessions}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/chat/sessions/<session_id>/messages', methods=['GET'])
@jwt_required()
def get_session_messages(session_id):
    """All messages of one of the user's chats, oldest first."""
    session = _owned_session(get_jwt_identity(), session_id)
    if not session:
        return jsonify({'error': 'Chat not found'}), 404
    messages = ChatMessage.query.filter_by(session_id=session_id)\
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc()).all()
    return jsonify({
        'session_id': session.session_id,
        'bank_name': session.bank_name,
        'messages': [m.to_dict() for m in messages],
    }), 200

@chat_bp.route('/chat/sessions/<session_id>', methods=['DELETE'])
@jwt_required()
def delete_session(session_id):
    """Delete one of the user's chats and its messages."""
    session = _owned_session(get_jwt_identity(), session_id)
    if not session:
        return jsonify({'error': 'Chat not found'}), 404
    try:
        ChatMessage.query.filter_by(session_id=session_id).delete()
        db.session.delete(session)
        db.session.commit()
        return jsonify({'deleted': session_id}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/chat/sessions', methods=['DELETE'])
@jwt_required()
def delete_all_sessions():
    """Clear the user's whole chat history."""
    user_id = get_jwt_identity()
    try:
        ids = [s.session_id for s in ChatSession.query.filter_by(user_id=user_id).all()]
        if ids:
            ChatMessage.query.filter(ChatMessage.session_id.in_(ids)).delete(synchronize_session=False)
            ChatSession.query.filter_by(user_id=user_id).delete()
        db.session.commit()
        return jsonify({'deleted': len(ids)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/banks', methods=['GET'])
@jwt_required()
def get_banks():
    """Get list of supported banks"""
    try:
        banks = banking_service.get_banks_list()
        return jsonify({'banks': banks}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@chat_bp.route('/search-locations', methods=['POST'])
@jwt_required()
@rate_limit('locations', [(30, 60), (500, 86400)])
def search_locations():
    """Search for bank branches and ATMs"""
    try:
        data = request.get_json()
        query = data.get('query')
        bank_name = data.get('bank_name')
        
        if not query:
            return jsonify({'error': 'Query is required'}), 400
        
        results = banking_service.search_bank_locations(query, bank_name)
        
        return jsonify({'locations': results}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
