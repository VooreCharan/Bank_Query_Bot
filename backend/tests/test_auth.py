import uuid


def _new_account():
    tag = uuid.uuid4().hex[:8]
    return {'username': f'Tester {tag}', 'email': f'tester-{tag}@example.com', 'password': 'secret123'}


def test_guest_gets_token(client):
    res = client.post('/api/auth/guest')
    assert res.status_code == 201
    body = res.get_json()
    assert body['access_token']
    assert body['user']['is_guest'] is True


def test_register_validates_input(client):
    bad = [
        {'username': 'ab', 'email': 'a@b.com', 'password': 'secret123'},
        {'username': 'Valid Name', 'email': 'not-an-email', 'password': 'secret123'},
        {'username': 'Valid Name', 'email': 'x@guest.local', 'password': 'secret123'},
        {'username': 'Valid Name', 'email': 'a@b.com', 'password': 'short1'},
        {'username': 'Valid Name', 'email': 'a@b.com', 'password': 'onlyletters'},
    ]
    for payload in bad:
        assert client.post('/api/auth/register', json=payload).status_code == 400, payload


def test_register_then_login(client):
    account = _new_account()
    res = client.post('/api/auth/register', json=account)
    assert res.status_code == 201
    assert res.get_json()['user']['is_guest'] is False

    assert client.post('/api/auth/register', json=account).status_code == 409

    res = client.post('/api/auth/login', json={'email': account['email'].upper(), 'password': 'secret123'})
    assert res.status_code == 200

    res = client.post('/api/auth/login', json={'email': account['email'], 'password': 'wrong-pass1'})
    assert res.status_code == 401


def test_register_upgrades_guest_and_keeps_chats(client, guest, agent):
    token, headers = guest
    sid = str(uuid.uuid4())
    client.post('/api/chat', json={'message': 'hi', 'session_id': sid}, headers=headers)

    res = client.post('/api/auth/register', json=_new_account(), headers=headers)
    assert res.status_code == 200  # upgraded in place, not created
    new_headers = {'Authorization': f"Bearer {res.get_json()['access_token']}"}
    sessions = client.get('/api/chat/sessions', headers=new_headers).get_json()['sessions']
    assert sid in [s['session_id'] for s in sessions]


def test_login_moves_guest_chats_to_account(client, guest, agent):
    account = _new_account()
    client.post('/api/auth/register', json=account)

    _, guest_headers = guest
    sid = str(uuid.uuid4())
    client.post('/api/chat', json={'message': 'hello', 'session_id': sid}, headers=guest_headers)

    res = client.post('/api/auth/login', json={'email': account['email'], 'password': 'secret123'},
                      headers=guest_headers)
    assert res.status_code == 200
    headers = {'Authorization': f"Bearer {res.get_json()['access_token']}"}
    sessions = client.get('/api/chat/sessions', headers=headers).get_json()['sessions']
    assert sid in [s['session_id'] for s in sessions]


def test_failed_logins_are_throttled(client):
    account = _new_account()
    client.post('/api/auth/register', json=account)
    wrong = {'email': account['email'], 'password': 'wrong-pass1'}
    codes = [client.post('/api/auth/login', json=wrong).status_code for _ in range(9)]
    assert codes[:8] == [401] * 8
    assert codes[8] == 429
    # Even the right password waits until the window passes
    good = {'email': account['email'], 'password': 'secret123'}
    assert client.post('/api/auth/login', json=good).status_code == 429


def test_profile_requires_token(client, guest):
    assert client.get('/api/auth/profile').status_code == 401
    _, headers = guest
    assert client.get('/api/auth/profile', headers=headers).status_code == 200
