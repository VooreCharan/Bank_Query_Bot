"""Test setup: a throwaway SQLite database and no calls to Groq, Serper or maps."""
import os
import sys
import tempfile

import pytest

_DB_DIR = tempfile.mkdtemp(prefix='bankmitra-tests-')

# Set before the app is imported. Empty values stop python-dotenv from loading
# real keys from backend/.env, so tests never reach paid APIs.
os.environ['DATABASE_URL'] = f"sqlite:///{os.path.join(_DB_DIR, 'test.db')}"
os.environ['JWT_SECRET_KEY'] = 'test-jwt-secret-key-that-is-long-enough-1234'
os.environ['SECRET_KEY'] = 'test-secret'
for key in ('GROQ_API_KEY', 'SERPER_API_KEY', 'JINA_API_KEY', 'MAPPLS_API_KEY',
            'SUPABASE_URL', 'SUPABASE_KEY'):
    os.environ[key] = ''

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app as flask_app  # noqa: E402
from routes import auth as auth_routes  # noqa: E402
from routes import chat as chat_routes  # noqa: E402
from utils import rate_limit  # noqa: E402


class FakeAgent:
    """Stands in for the Groq-backed agent and records what it was asked."""

    def __init__(self):
        self.calls = []
        self.client = None

    def process_query(self, **kwargs):
        self.calls.append(kwargs)
        return {
            'answer': f"Answer about {kwargs.get('bank_name') or 'all banks'}",
            'sources': [],
            'language': kwargs.get('language', 'en'),
            'needs_location': False,
            'follow_ups': ['What next?'],
        }

    def stream_query(self, query, bank_name=None, language='en', history=None, user_name=None, document=None):
        self.calls.append({'query': query, 'bank_name': bank_name, 'stream': True, 'document': document})
        for piece in ('Answer ', 'about ', bank_name or 'all banks'):
            yield 'delta', piece
        yield 'done', {'answer': f"Answer about {bank_name or 'all banks'}", 'sources': [],
                       'language': language, 'needs_location': False, 'follow_ups': ['What next?']}


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    rate_limit.reset()
    auth_routes._FAILED.clear()
    monkeypatch.setattr(chat_routes.intent_router, 'client', None)
    yield


@pytest.fixture
def agent(monkeypatch):
    fake = FakeAgent()
    monkeypatch.setattr(chat_routes, 'ai_agent', fake)
    return fake


@pytest.fixture
def client():
    flask_app.config['TESTING'] = True
    return flask_app.test_client()


@pytest.fixture
def guest(client):
    """(token, headers) for a fresh guest."""
    res = client.post('/api/auth/guest')
    assert res.status_code == 201
    token = res.get_json()['access_token']
    return token, {'Authorization': f'Bearer {token}'}
