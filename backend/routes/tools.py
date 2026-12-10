"""Tools: bank comparison, scam check and document upload."""
import threading
import time

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from models.user import ChatDocument, db
from services.bank_directory import contact_facts
from services.documents import DocumentError, extract_text
from services.scam_check import check_message
from utils.rate_limit import rate_limit

tools_bp = Blueprint('tools', __name__)

COMPARE_TOPICS = [
    'Home loan', 'Personal loan', 'Car loan', 'Education loan', 'Savings account',
    'Fixed deposit rates', 'Credit cards', 'Senior citizen benefits',
]
_compare_cache = {}
_cache_lock = threading.Lock()
COMPARE_CACHE_SECONDS = 6 * 3600


def _agent():
    # Shared with the chat routes so there is one Groq client and search service
    from routes.chat import ai_agent
    return ai_agent


def _banks():
    from routes.chat import banking_service
    return banking_service.get_banks_list()


@tools_bp.route('/compare/options', methods=['GET'])
@jwt_required()
def compare_options():
    return jsonify({'banks': _banks(), 'topics': COMPARE_TOPICS}), 200


@tools_bp.route('/compare', methods=['POST'])
@jwt_required()
@rate_limit('compare', [(8, 60), (60, 86400)])
def compare():
    """Compare 2-3 banks on one topic: a short verdict and a table."""
    data = request.get_json(silent=True) or {}
    banks = [b for b in dict.fromkeys(data.get('banks') or []) if b in _banks()]
    topic = ' '.join(str(data.get('topic') or '').split())[:80]
    language = data.get('language', 'en')
    if not 2 <= len(banks) <= 3:
        return jsonify({'error': 'Choose 2 or 3 banks to compare.'}), 400
    if len(topic) < 3:
        return jsonify({'error': 'Choose what to compare.'}), 400

    key = (tuple(sorted(banks)), topic.lower(), language)
    with _cache_lock:
        cached = _compare_cache.get(key)
    if cached and time.time() - cached[0] < COMPARE_CACHE_SECONDS:
        return jsonify(cached[1]), 200

    agent = _agent()
    if not agent.client:
        return jsonify({'error': 'Comparison is unavailable right now.'}), 503

    evidence, sources = [], []
    for bank in banks:
        results = []
        if agent.search_service:
            try:
                results = agent.search_service.search_banking_info(f'{topic} interest rate charges features 2026', bank)[:3]
            except Exception as e:
                print(f'[WARNING] Compare search failed for {bank}: {e}')
        sources.extend(results[:2])
        snippets = '\n'.join(f"- {r.get('title', '')}: {r.get('snippet', '')}" for r in results) or '- (no web results)'
        evidence.append(f'{bank}:\n{snippets}\n{contact_facts(bank)}')

    lang = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil",
            "bn": "Bengali", "mr": "Marathi"}.get(language, "English")
    prompt = f"""Compare these Indian banks for: {topic}

Banks: {', '.join(banks)}

Information found (web results can be outdated; contacts are verified):
{chr(10).join(evidence)}

Write in {lang}, in markdown:
1. One sentence saying which bank suits whom (no heading).
2. "### Comparison": a table with one column per bank and 5-7 rows of the features that matter most for {topic}
   (e.g. interest rate range, fees, tenure, minimum balance, special benefits). Short cells (max ~6 words).
   Use typical ranges; write "Check bank" if unknown. Never invent exact figures.
3. "### Good to know": 2-3 bullets on differences that affect the choice.
4. One line: "> 💡 **Tip:** Rates change often. Confirm on each bank's official website before applying."
No other text. Under 220 words."""
    try:
        answer = agent.clean_response(agent._generate(prompt))
    except Exception as e:
        print(f'[ERROR] Compare failed: {e}')
        return jsonify({'error': 'Could not compare right now. Please try again.'}), 502

    result = {'banks': banks, 'topic': topic, 'answer': answer, 'sources': sources[:6]}
    with _cache_lock:
        _compare_cache[key] = (time.time(), result)
    return jsonify(result), 200


@tools_bp.route('/scam-check', methods=['POST'])
@jwt_required()
@rate_limit('scam', [(10, 60), (100, 86400)])
def scam_check():
    data = request.get_json(silent=True) or {}
    text = str(data.get('text') or '').strip()
    if len(text) < 8:
        return jsonify({'error': 'Paste the message, link or call details you want to check.'}), 400
    agent = _agent()
    return jsonify(check_message(text, agent.client, language=data.get('language', 'en'))), 200


@tools_bp.route('/documents', methods=['POST'])
@jwt_required()
@rate_limit('documents', [(5, 60), (30, 86400)])
def upload_document():
    """Upload a PDF or text file to ask questions about in chat."""
    upload = request.files.get('file')
    if not upload:
        return jsonify({'error': 'Please choose a file to upload.'}), 400
    try:
        text, pages = extract_text(upload.read(), upload.filename)
    except DocumentError as e:
        return jsonify({'error': str(e)}), 400

    user_id = get_jwt_identity()
    # Keep only the 10 newest documents per user
    old = ChatDocument.query.filter_by(user_id=user_id).order_by(ChatDocument.id.desc()).offset(9).all()
    for doc in old:
        db.session.delete(doc)
    doc = ChatDocument(user_id=user_id, filename=(upload.filename or 'document')[-120:], text=text, pages=pages)
    db.session.add(doc)
    db.session.commit()
    return jsonify(doc.to_dict()), 201


@tools_bp.route('/documents/<doc_id>', methods=['DELETE'])
@jwt_required()
def delete_document(doc_id):
    doc = ChatDocument.query.filter_by(public_id=doc_id, user_id=get_jwt_identity()).first()
    if not doc:
        return jsonify({'error': 'Document not found'}), 404
    db.session.delete(doc)
    db.session.commit()
    return jsonify({'deleted': doc_id}), 200
