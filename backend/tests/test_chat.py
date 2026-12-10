import uuid

from routes.chat import GENERAL_BANK


def _send(client, headers, message, **extra):
    payload = {'message': message, 'session_id': extra.pop('session_id', str(uuid.uuid4())), **extra}
    return client.post('/api/chat', json=payload, headers=headers)


def test_chat_requires_token(client):
    assert client.post('/api/chat', json={'message': 'hi'}).status_code == 401


def test_empty_message_rejected(client, guest):
    _, headers = guest
    assert _send(client, headers, '   ').status_code == 400


def test_greeting_is_answered_without_the_ai(client, guest, agent):
    _, headers = guest
    res = _send(client, headers, 'hi')
    assert res.status_code == 200
    body = res.get_json()
    assert body['response']
    assert body['follow_ups']
    assert agent.calls == []


def test_personal_question_without_bank_asks_for_bank(client, guest, agent):
    _, headers = guest
    body = _send(client, headers, 'I lost my atm card').get_json()
    assert body['needs_bank'] is True
    assert body['pending_question'] == 'I lost my atm card'
    assert GENERAL_BANK in body['banks']
    assert agent.calls == []


def test_typed_bank_answers_the_pending_question(client, guest, agent):
    _, headers = guest
    body = _send(client, headers, 'SBI', pending_question='I lost my atm card').get_json()
    assert agent.calls[-1]['query'] == 'I lost my atm card'
    assert agent.calls[-1]['bank_name'] == 'State Bank of India (SBI)'
    assert body['detected_bank'] == 'State Bank of India (SBI)'


def test_bank_named_in_message_is_used(client, guest, agent):
    _, headers = guest
    _send(client, headers, 'I lost my HDFC debit card')
    assert agent.calls[-1]['bank_name'] == 'HDFC Bank'


def test_general_selection_answers_for_all_banks(client, guest, agent):
    _, headers = guest
    body = _send(client, headers, 'I lost my atm card', bank_name=GENERAL_BANK).get_json()
    assert 'needs_bank' not in body
    assert agent.calls[-1]['bank_name'] is None


def test_history_is_saved_and_private(client, guest, agent):
    _, headers = guest
    sid = str(uuid.uuid4())
    _send(client, headers, 'What is a fixed deposit?', session_id=sid)

    messages = client.get(f'/api/chat/sessions/{sid}/messages', headers=headers).get_json()['messages']
    assert [m['role'] for m in messages] == ['user', 'bot']

    other = {'Authorization': f"Bearer {client.post('/api/auth/guest').get_json()['access_token']}"}
    assert client.get(f'/api/chat/sessions/{sid}/messages', headers=other).status_code == 404
    assert client.delete(f'/api/chat/sessions/{sid}', headers=other).status_code == 404
    # Another user can't post into someone else's chat either
    assert _send(client, other, 'What is a loan?', session_id=sid).status_code == 404

    assert client.delete(f'/api/chat/sessions/{sid}', headers=headers).status_code == 200
    assert client.get(f'/api/chat/sessions/{sid}/messages', headers=headers).status_code == 404


def test_chat_is_rate_limited(client, guest, agent):
    _, headers = guest
    codes = [_send(client, headers, 'hi').status_code for _ in range(21)]
    assert codes[:20] == [200] * 20
    assert codes[20] == 429
    res = _send(client, headers, 'hi')
    assert res.status_code == 429
    assert int(res.headers['Retry-After']) > 0


def test_rate_limit_is_per_user(client, guest, agent):
    _, headers = guest
    for _ in range(20):
        _send(client, headers, 'hi')
    other = {'Authorization': f"Bearer {client.post('/api/auth/guest').get_json()['access_token']}"}
    assert _send(client, other, 'hi').status_code == 200


def test_guest_creation_is_rate_limited_per_ip(client):
    codes = [client.post('/api/auth/guest', headers={'X-Forwarded-For': '203.0.113.9'}).status_code
             for _ in range(31)]
    assert codes[:30] == [201] * 30
    assert codes[30] == 429
    # A different visitor is not affected
    assert client.post('/api/auth/guest', headers={'X-Forwarded-For': '203.0.113.10'}).status_code == 201


def test_health_checks_database(client):
    res = client.get('/api/health')
    assert res.status_code == 200
    assert res.get_json()['database'] == 'ok'
