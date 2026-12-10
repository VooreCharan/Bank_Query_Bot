from flask import Blueprint, Response, request, jsonify, stream_with_context
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.ai_agent import BankingAIAgent
from services.banking_data_service import BankingDataService
from services.location_service import LocationService
from services.nearby_answer import is_location_query, answer_location_query
from services.intent_router import IntentRouter, CONVERSATIONAL, BANK_SPECIFIC, LOCATION, GOODBYE, THANKS, GREETING
from models.user import db, User, ChatSession, ChatMessage, ChatDocument
from services.documents import relevant_excerpts
from services.tools import detect_tool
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


def _save_exchange(session_id, question, answer, sources, bank_name):
    """Persist one question and its reply; returns the reply's id. History must never break the chat."""
    try:
        db.session.add(ChatMessage(session_id=session_id, role='user',
                                   content=question, bank_name=bank_name))
        reply = ChatMessage(session_id=session_id, role='bot',
                            content=answer, sources=json.dumps(sources or []),
                            bank_name=bank_name)
        db.session.add(reply)
        db.session.commit()
        return reply.id
    except Exception as e:
        db.session.rollback()
        print(f"Could not save chat history: {e}")
        return None


def _owned_session(user_id, session_id):
    return ChatSession.query.filter_by(session_id=session_id, user_id=user_id).first()

def _route_chat(user_id, data):
    """Understand a chat message and answer it unless it needs the AI.

    Returns ('reply', payload, status) when the answer is ready (greeting, which-bank
    question, nearby places, errors), or ('ai', job) with what the AI needs to answer.
    """
    query = data.get('message')
    session_id = data.get('session_id') or str(uuid.uuid4())
    bank_name = data.get('bank_name')
    language = data.get('language', 'en')

    if not query or not str(query).strip():
        return 'reply', {'error': 'Message is required'}, 400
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

    # A document the user attached: questions are answered from it
    document = None
    if data.get('document_id'):
        doc = ChatDocument.query.filter_by(public_id=str(data['document_id']), user_id=user_id).first()
        if not doc:
            return 'reply', {'error': 'That document is no longer available. Please upload it again.'}, 404
        document = {'filename': doc.filename, 'excerpts': relevant_excerpts(doc.text, query)}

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

    # With a document attached, everything but hello/thanks/bye is a question about it
    if document and intent not in (GREETING, THANKS, GOODBYE):
        intent = 'document'

    # 2) Greetings, thanks, small talk, off-topic: reply right away, no bank needed
    if intent in CONVERSATIONAL:
        session = _get_or_create_session(user_id, session_id, effective_bank or bank_name or None)
        if session is None:
            return 'reply', {'error': 'Chat not found'}, 404
        reply = intent_router.conversational_reply(query, intent, language, name, effective_bank, history)
        suggestions = [] if intent in (GOODBYE,) else intent_router.starter_suggestions(effective_bank)
        if intent == THANKS:
            suggestions = suggestions[:2]
        message_id = _save_exchange(session.session_id, query, reply, [], effective_bank or bank_name)
        return 'reply', {**base, 'response': reply, 'follow_ups': suggestions, 'message_id': message_id}, 200

    # 3) A bank-specific question with no bank anywhere: ask which bank
    if intent == BANK_SPECIFIC and not effective_bank and bank_name != GENERAL_BANK:
        return 'reply', {
            **base,
            'response': intent_router.ask_bank_text(language, routed.get('ask_bank')),
            'pending_question': query,
            'needs_bank': True,
            'banks': [GENERAL_BANK] + banking_service.get_banks_list()
        }, 200

    session = _get_or_create_session(user_id, session_id, effective_bank or bank_name or None)
    if session is None:
        return 'reply', {'error': 'Chat not found'}, 404

    # 4) "ATM / branch near me": real nearby places (any bank if none chosen)
    if intent == LOCATION:
        result = answer_location_query(
            location_service,
            query,
            bank_name=effective_bank,
            coords=data.get('location'),
        )
        message_id = None
        # Only save real answers, not the "share your location" prompt
        if not result['needs_location']:
            message_id = _save_exchange(session.session_id, query, result['answer'], [], effective_bank)
        return 'reply', {
            **base,
            'response': result['answer'],
            'needs_location': result['needs_location'],
            'message_id': message_id,
        }, 200

    # 5) Banking question: the AI answers for the bank, or generally for any bank
    return 'ai', {
        'base': base, 'session_id': session.session_id, 'query': query, 'bank': effective_bank,
        'language': language, 'history': history, 'name': name,
        'document': document,
        # A calculator / comparison / scam-check page that helps with this question
        'tool': None if document else detect_tool(query),
    }


def _ai_payload(job, response, message_id):
    return {
        **job['base'],
        'response': response['answer'],
        'sources': response['sources'],
        'language': response['language'],
        'follow_ups': response.get('follow_ups', []),
        'message_id': message_id,
        'tool': job.get('tool'),
    }


@chat_bp.route('/chat', methods=['POST'])
@jwt_required()
@rate_limit('chat', [(20, 60), (300, 86400)])
def chat():
    """Answer a chat message (whole reply at once)."""
    user_id = get_jwt_identity()
    try:
        routed = _route_chat(user_id, request.get_json(silent=True) or {})
        if routed[0] == 'reply':
            return jsonify(routed[1]), routed[2]
        job = routed[1]
        response = ai_agent.process_query(
            user_id=user_id,
            session_id=job['session_id'],
            query=job['query'],
            bank_name=job['bank'],
            language=job['language'],
            history=job['history'],
            user_name=job['name'],
            document=job['document'],
        )
        message_id = _save_exchange(job['session_id'], job['query'], response['answer'],
                                    response['sources'], job['bank'])
        return jsonify(_ai_payload(job, response, message_id)), 200
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] chat failed: {e}")
        return jsonify({'error': 'Something went wrong. Please try again.'}), 500


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@chat_bp.route('/chat/stream', methods=['POST'])
@jwt_required()
@rate_limit('chat', [(20, 60), (300, 86400)])
def chat_stream():
    """Answer a chat message as Server-Sent Events, so the reply appears as it's written.

    Events: 'delta' {text} pieces of the answer, then 'done' with the same payload
    /chat returns. Errors before streaming starts are normal JSON responses.
    """
    user_id = get_jwt_identity()
    try:
        routed = _route_chat(user_id, request.get_json(silent=True) or {})
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] chat stream failed: {e}")
        return jsonify({'error': 'Something went wrong. Please try again.'}), 500

    if routed[0] == 'reply':
        payload, status = routed[1], routed[2]
        if status != 200:
            return jsonify(payload), status

        def single():
            yield _sse('done', payload)
        generator = single
    else:
        job = routed[1]

        def generator():
            response = None
            for kind, value in ai_agent.stream_query(job['query'], job['bank'], job['language'],
                                                     job['history'], job['name'], job['document']):
                if kind == 'delta':
                    yield _sse('delta', {'text': value})
                else:
                    response = value
            message_id = _save_exchange(job['session_id'], job['query'], response['answer'],
                                        response['sources'], job['bank'])
            yield _sse('done', _ai_payload(job, response, message_id))

    return Response(stream_with_context(generator()), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',  # don't let proxies hold the stream back
    })


@chat_bp.route('/chat/sessions/<session_id>', methods=['PATCH'])
@jwt_required()
def update_session(session_id):
    """Rename or pin/unpin one of the user's chats."""
    session = _owned_session(get_jwt_identity(), session_id)
    if not session:
        return jsonify({'error': 'Chat not found'}), 404
    data = request.get_json(silent=True) or {}
    if 'title' in data:
        title = ' '.join(str(data.get('title') or '').split())
        if len(title) > 80:
            return jsonify({'error': 'Chat names can be at most 80 characters.'}), 400
        session.title = title or None  # empty name: back to the automatic one
    if 'pinned' in data:
        session.pinned = bool(data['pinned'])
    db.session.commit()
    return jsonify({'session_id': session.session_id, 'title': session.title,
                    'pinned': bool(session.pinned)}), 200


@chat_bp.route('/chat/messages/<int:message_id>/feedback', methods=['POST'])
@jwt_required()
@rate_limit('feedback', [(60, 60)])
def message_feedback(message_id):
    """Mark a bot reply helpful (1), not helpful (-1), or clear it (0)."""
    value = (request.get_json(silent=True) or {}).get('value')
    if value not in (1, -1, 0):
        return jsonify({'error': 'value must be 1, -1 or 0'}), 400
    message = db.session.query(ChatMessage).join(
        ChatSession, ChatSession.session_id == ChatMessage.session_id
    ).filter(ChatMessage.id == message_id, ChatMessage.role == 'bot',
             ChatSession.user_id == get_jwt_identity()).first()
    if not message:
        return jsonify({'error': 'Message not found'}), 404
    message.feedback = value or None
    db.session.commit()
    return jsonify({'id': message.id, 'feedback': message.feedback}), 200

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
            .order_by(func.coalesce(ChatSession.pinned, False).desc(), stats.c.updated_at.desc())\
            .limit(limit).all()

        sessions = []
        for session, count, updated_at, first_message in rows:
            if session.title:
                first_message = session.title
            elif intent_router.quick_intent(first_message):
                better = ChatMessage.query.filter_by(session_id=session.session_id, role='user')\
                    .order_by(ChatMessage.id.asc()).limit(6).all()
                first_message = next((m.content for m in better if not intent_router.quick_intent(m.content)),
                                     first_message)
            title = ' '.join(first_message.split())
            sessions.append({
                'session_id': session.session_id,
                'title': title if session.title else title[:60] + ('…' if len(title) > 60 else ''),
                'bank_name': session.bank_name,
                'pinned': bool(session.pinned),
                'custom_title': bool(session.title),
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
        ChatDocument.query.filter_by(user_id=user_id).delete()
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
