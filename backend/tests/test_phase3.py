import io
import uuid

import pytest

from services import tools
from services.documents import DocumentError, extract_text, relevant_excerpts
from services.scam_check import check_message, rule_check


# --- calculators ----------------------------------------------------------------

def test_formulas_match_bank_calculators():
    assert round(tools.emi(2_500_000, 8.5, 240)) == 21696
    assert round(tools.emi(120_000, 0, 12)) == 10000
    assert round(tools.fd_maturity(100_000, 7, 36)) == 123144
    assert round(tools.rd_maturity(5000, 6.5, 24)) == 128425
    loan, allowed = tools.max_loan(100_000, 9, 240, existing_emi=10_000)
    assert allowed == 40_000 and round(loan) == 4_445_798
    assert round(tools.emi(loan, 9, 240)) == 40_000  # round trip


@pytest.mark.parametrize('text, expected', [
    ('EMI for 25 lakh at 8.5% for 20 years', {'amount': 2_500_000, 'rate': 8.5, 'months': 240}),
    ('₹50k loan 12 percent 18 months', {'amount': 50_000, 'rate': 12, 'months': 18}),
    ('FD of Rs 1,00,000 at 7% for 3 yrs', {'amount': 100_000, 'rate': 7, 'months': 36}),
    ('2 crore home loan', {'amount': 20_000_000, 'rate': None, 'months': None}),
])
def test_parse_numbers(text, expected):
    assert tools.parse_numbers(text) == expected


def test_inr_grouping():
    assert tools.inr(1234567) == '₹12,34,567'
    assert tools.inr(999) == '₹999'
    assert tools.inr(100000) == '₹1,00,000'


@pytest.mark.parametrize('text, name', [
    ('calculate EMI on 10 lakh', 'emi'),
    ('FD maturity for 2 lakh at 7%', 'fd'),
    ('RD of 3000 monthly for 2 years', 'rd'),
    ('how much home loan can I get on 60k salary', 'eligibility'),
    ('compare SBI and HDFC savings accounts', 'compare'),
    ('Is this message a scam? KYC expired', 'scam'),
    ('what is a fixed deposit', None),
])
def test_detect_tool(text, name):
    tool = tools.detect_tool(text)
    assert (tool or {}).get('name') == name


def test_calculation_facts():
    facts = tools.calculation_facts('EMI for 25 lakh home loan at 8.5% for 20 years')
    assert '₹21,696' in facts
    assert tools.calculation_facts('EMI for 25 lakh') == ''  # missing rate and tenure


def test_chat_returns_tool_hint(client, guest, agent):
    _, headers = guest
    body = client.post('/api/chat', json={'message': 'EMI for 10 lakh at 9% for 5 years',
                                          'session_id': str(uuid.uuid4())}, headers=headers).get_json()
    assert body['tool']['name'] == 'emi'
    assert body['tool']['params'] == {'amount': 1_000_000, 'rate': 9, 'months': 60}


# --- scam check -----------------------------------------------------------------

@pytest.mark.parametrize('text', [
    'Dear SBI customer, your YONO account will be blocked today. Update KYC at http://sbi-kyc-update.xyz',
    'This is bank officer. Please share the OTP you received to stop the debit.',
    'Install AnyDesk so I can help you get your refund.',
    'You won Rs 25 lakh in KBC lucky draw! Call 9876543210',
    'Enter your UPI PIN to receive Rs 5000 cashback',
])
def test_scams_are_high_or_medium(text):
    result = check_message(text, client=None)
    assert result['risk'] in ('high', 'medium')
    assert result['reasons']
    assert result['helpline'] == '1930'


def test_genuine_message_is_low():
    result = check_message('Rs 500 credited to your a/c XX1234 on 10-12-26. Avl bal Rs 10,000.', client=None)
    assert result['risk'] == 'low'


def test_official_link_not_flagged():
    score, reasons = rule_check('Visit https://sbi.bank.in for details of the new SBI FD rates.')
    assert score == 0 and not reasons


def test_scam_check_endpoint(client, guest):
    _, headers = guest
    res = client.post('/api/scam-check', json={'text': 'Share your OTP to unblock your HDFC card'}, headers=headers)
    assert res.status_code == 200
    assert res.get_json()['risk'] == 'high'
    assert client.post('/api/scam-check', json={'text': 'hi'}, headers=headers).status_code == 400


# --- compare --------------------------------------------------------------------

def test_compare_validates(client, guest):
    _, headers = guest
    one = client.post('/api/compare', json={'banks': ['HDFC Bank'], 'topic': 'Home loan'}, headers=headers)
    assert one.status_code == 400
    unknown = client.post('/api/compare', json={'banks': ['HDFC Bank', 'Fake Bank'], 'topic': 'Home loan'},
                          headers=headers)
    assert unknown.status_code == 400
    options = client.get('/api/compare/options', headers=headers).get_json()
    assert 'Home loan' in options['topics'] and len(options['banks']) == 15


def test_compare_uses_ai_and_caches(client, guest, monkeypatch):
    from routes import chat as chat_routes

    class Agent:
        client = object()
        search_service = None
        prompts = []

        def _generate(self, prompt):
            self.prompts.append(prompt)
            return 'HDFC suits salaried buyers.\n\n### Comparison\n| | SBI | HDFC |'

        def clean_response(self, text):
            return text

    fake = Agent()
    monkeypatch.setattr(chat_routes, 'ai_agent', fake)
    _, headers = guest
    payload = {'banks': ['State Bank of India (SBI)', 'HDFC Bank'], 'topic': 'Home loan'}
    first = client.post('/api/compare', json=payload, headers=headers).get_json()
    second = client.post('/api/compare', json={**payload, 'banks': payload['banks'][::-1]}, headers=headers).get_json()
    assert first['answer'].startswith('HDFC suits')
    assert first == second
    assert len(fake.prompts) == 1  # second answer came from the cache
    assert '1800 1234' in fake.prompts[0]  # verified contacts included


# --- documents ------------------------------------------------------------------

def _pdf_bytes(text):
    """A tiny one-page PDF with the given text."""
    content = f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()


def test_extract_pdf_text():
    text, pages = extract_text(_pdf_bytes('Loan sanction letter: processing fee Rs 5000 and interest 9.1 percent'),
                               'sanction.pdf')
    assert 'processing fee' in text and pages == 1


def test_extract_rejects_bad_files():
    with pytest.raises(DocumentError):
        extract_text(b'MZ...', 'virus.exe')
    with pytest.raises(DocumentError):
        extract_text(b'%PDF-1.4 garbage', 'broken.pdf')
    with pytest.raises(DocumentError):
        extract_text(b'   ', 'empty.txt')


def test_relevant_excerpts_picks_matching_part():
    filler = '\n\n'.join(f'Section {i}: general terms and conditions apply to the account holder.' * 5
                         for i in range(60))
    text = 'LOAN AGREEMENT\n\n' + filler + '\n\nForeclosure charges: 2 percent of the outstanding principal.\n\n' + filler
    excerpt = relevant_excerpts(text, 'What are the foreclosure charges?', budget=3000)
    assert 'Foreclosure charges: 2 percent' in excerpt
    assert excerpt.startswith('LOAN AGREEMENT')
    assert len(excerpt) <= 3200


def test_document_upload_and_chat(client, guest, agent):
    _, headers = guest
    data = {'file': (io.BytesIO(b'Account statement. Monthly maintenance charge: Rs 250 debited on 5 Dec.'),
                     'statement.txt')}
    res = client.post('/api/documents', data=data, headers=headers, content_type='multipart/form-data')
    assert res.status_code == 201
    doc_id = res.get_json()['id']

    # A bank-specific sounding question doesn't ask "which bank?" when a document is attached
    res = client.post('/api/chat/stream', json={'message': 'Why was I charged 250?', 'document_id': doc_id,
                                                'session_id': str(uuid.uuid4())}, headers=headers)
    assert res.status_code == 200
    call = agent.calls[-1]
    assert call['document']['filename'] == 'statement.txt'
    assert 'maintenance charge' in call['document']['excerpts']

    # Other users can't use or delete it
    other = {'Authorization': f"Bearer {client.post('/api/auth/guest').get_json()['access_token']}"}
    res = client.post('/api/chat', json={'message': 'summarise', 'document_id': doc_id}, headers=other)
    assert res.status_code == 404
    assert client.delete(f'/api/documents/{doc_id}', headers=other).status_code == 404
    assert client.delete(f'/api/documents/{doc_id}', headers=headers).status_code == 200


def test_document_upload_rejects_wrong_type(client, guest):
    _, headers = guest
    data = {'file': (io.BytesIO(b'hello'), 'photo.jpg')}
    res = client.post('/api/documents', data=data, headers=headers, content_type='multipart/form-data')
    assert res.status_code == 400
