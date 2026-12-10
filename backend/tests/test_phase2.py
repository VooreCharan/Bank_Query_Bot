import json
import uuid


def _sse_events(res):
    events = []
    for block in res.get_data(as_text=True).strip().split('\n\n'):
        lines = dict(line.split(': ', 1) for line in block.split('\n'))
        events.append((lines['event'], json.loads(lines['data'])))
    return events


def _chat(client, headers, message, sid=None, **extra):
    return client.post('/api/chat', json={'message': message, 'session_id': sid or str(uuid.uuid4()), **extra},
                       headers=headers)


# --- streaming ----------------------------------------------------------------

def test_stream_sends_pieces_then_done(client, guest, agent):
    _, headers = guest
    sid = str(uuid.uuid4())
    res = client.post('/api/chat/stream', json={'message': 'What is a fixed deposit?', 'session_id': sid},
                      headers=headers)
    assert res.status_code == 200
    assert res.mimetype == 'text/event-stream'
    events = _sse_events(res)
    deltas = ''.join(e[1]['text'] for e in events if e[0] == 'delta')
    kind, done = events[-1]
    assert kind == 'done'
    assert deltas == done['response'] == 'Answer about all banks'
    assert done['follow_ups'] == ['What next?']
    assert done['message_id']
    # Saved to history like /chat
    messages = client.get(f'/api/chat/sessions/{sid}/messages', headers=headers).get_json()['messages']
    assert [m['role'] for m in messages] == ['user', 'bot']


def test_stream_greeting_is_single_done_event(client, guest, agent):
    _, headers = guest
    res = client.post('/api/chat/stream', json={'message': 'hi', 'session_id': str(uuid.uuid4())},
                      headers=headers)
    events = _sse_events(res)
    assert [e[0] for e in events] == ['done']
    assert events[0][1]['response']
    assert agent.calls == []


def test_stream_asks_for_bank(client, guest, agent):
    _, headers = guest
    res = client.post('/api/chat/stream', json={'message': 'I lost my atm card', 'session_id': str(uuid.uuid4())},
                      headers=headers)
    done = _sse_events(res)[-1][1]
    assert done['needs_bank'] is True


def test_stream_errors_are_plain_json(client, guest):
    _, headers = guest
    res = client.post('/api/chat/stream', json={'message': ' '}, headers=headers)
    assert res.status_code == 400
    assert res.get_json()['error']


def test_stream_shares_chat_rate_limit(client, guest, agent):
    _, headers = guest
    for _ in range(20):
        _chat(client, headers, 'hi')
    res = client.post('/api/chat/stream', json={'message': 'hi'}, headers=headers)
    assert res.status_code == 429


# --- rename / pin -------------------------------------------------------------

def test_rename_and_pin(client, guest, agent):
    _, headers = guest
    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    _chat(client, headers, 'What is a fixed deposit?', first)
    _chat(client, headers, 'What is UPI?', second)

    sessions = client.get('/api/chat/sessions', headers=headers).get_json()['sessions']
    assert sessions[0]['session_id'] == second  # newest first

    res = client.patch(f'/api/chat/sessions/{first}', json={'title': '  My   FD notes ', 'pinned': True},
                       headers=headers)
    assert res.status_code == 200
    sessions = client.get('/api/chat/sessions', headers=headers).get_json()['sessions']
    assert sessions[0]['session_id'] == first  # pinned goes on top
    assert sessions[0]['title'] == 'My FD notes'
    assert sessions[0]['pinned'] is True

    # Empty name: back to the automatic title
    client.patch(f'/api/chat/sessions/{first}', json={'title': ''}, headers=headers)
    sessions = client.get('/api/chat/sessions', headers=headers).get_json()['sessions']
    assert sessions[0]['title'] == 'What is a fixed deposit?'

    assert client.patch(f'/api/chat/sessions/{first}', json={'title': 'x' * 81},
                        headers=headers).status_code == 400


def test_cannot_rename_someone_elses_chat(client, guest, agent):
    _, headers = guest
    sid = str(uuid.uuid4())
    _chat(client, headers, 'What is UPI?', sid)
    other = {'Authorization': f"Bearer {client.post('/api/auth/guest').get_json()['access_token']}"}
    assert client.patch(f'/api/chat/sessions/{sid}', json={'pinned': True}, headers=other).status_code == 404


# --- feedback -----------------------------------------------------------------

def test_feedback(client, guest, agent):
    _, headers = guest
    sid = str(uuid.uuid4())
    message_id = _chat(client, headers, 'What is UPI?', sid).get_json()['message_id']
    assert message_id

    url = f'/api/chat/messages/{message_id}/feedback'
    assert client.post(url, json={'value': 1}, headers=headers).get_json()['feedback'] == 1
    messages = client.get(f'/api/chat/sessions/{sid}/messages', headers=headers).get_json()['messages']
    assert messages[-1]['feedback'] == 1

    assert client.post(url, json={'value': 0}, headers=headers).get_json()['feedback'] is None
    assert client.post(url, json={'value': 5}, headers=headers).status_code == 400

    other = {'Authorization': f"Bearer {client.post('/api/auth/guest').get_json()['access_token']}"}
    assert client.post(url, json={'value': -1}, headers=other).status_code == 404
    # Only bot replies take feedback
    user_message_id = messages[0]['id']
    assert client.post(f'/api/chat/messages/{user_message_id}/feedback', json={'value': 1},
                       headers=headers).status_code == 404
