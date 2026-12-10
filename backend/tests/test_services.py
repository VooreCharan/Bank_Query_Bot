import re

import pytest

from config import normalize_database_url
from services import banking_data_service
from services.bank_directory import BANK_DIRECTORY, contact_facts, facts_for_query
from services.banking_data_service import BankingDataService
from services.intent_router import BANK_SPECIFIC, GENERAL, IntentRouter


# --- database URL -------------------------------------------------------------

@pytest.mark.parametrize('raw, expected', [
    ('', 'sqlite:///banking_chatbot.db'),
    (None, 'sqlite:///banking_chatbot.db'),
    ('sqlite:///x.db', 'sqlite:///x.db'),
    ('postgres://u:pw@h:5432/db', 'postgresql://u:pw@h:5432/db'),
    ('postgresql://u:p@ss#1@h:5432/db', 'postgresql://u:p%40ss%231@h:5432/db'),
    ('postgresql://u:p%40ss@h:5432/db', 'postgresql://u:p%40ss@h:5432/db'),  # not double-encoded
    ('"postgresql://u:pw@h/db"', 'postgresql://u:pw@h/db'),
    ('postgresql://h:5432/db', 'postgresql://h:5432/db'),
])
def test_normalize_database_url(raw, expected):
    assert normalize_database_url(raw) == expected


# --- intent routing without the AI -------------------------------------------

@pytest.fixture
def router():
    return IntentRouter(None, BankingDataService().get_banks_list())


@pytest.mark.parametrize('text', ['hi', 'Hello!', 'good morning', 'thanks', 'bye'])
def test_quick_intents(router, text):
    assert router.quick_intent(text)


@pytest.mark.parametrize('text, bank', [
    ('sbi minimum balance', 'State Bank of India (SBI)'),
    ('my hdfc card is blocked', 'HDFC Bank'),
    ('Kotak FD rates', 'Kotak Mahindra Bank'),
    ('what is a fixed deposit', None),
])
def test_detect_bank(router, text, bank):
    assert router.detect_bank(text) == bank


def test_personal_questions_need_a_bank(router):
    assert router.classify('I lost my atm card', [])['intent'] == BANK_SPECIFIC
    assert router.classify('what is a fixed deposit', [])['intent'] == GENERAL


# --- verified bank contacts ---------------------------------------------------

def test_directory_covers_every_supported_bank():
    assert set(BANK_DIRECTORY) == set(BankingDataService().get_banks_list())
    for name, info in BANK_DIRECTORY.items():
        assert info['helplines'], name
        assert info['source'].startswith('https://'), name
        for number in info['helplines']:
            assert re.fullmatch(r'[\d +]+', number), (name, number)


def test_contact_facts_for_one_bank():
    text = contact_facts('Indian Bank')
    assert '1800 1700' in text
    assert contact_facts('Unknown Bank') == ''


def test_facts_for_query():
    assert '1800 1234' in facts_for_query('anything', 'State Bank of India (SBI)')
    general = facts_for_query('customer care number to block my card')
    assert '1800 1234' in general and '1800 1700' in general and '1930' in general
    assert facts_for_query('what is a fixed deposit') == ''
    # A contact question lists every bank, the chosen one first
    both = facts_for_query('helpline numbers for SBI and Kotak', 'Kotak Mahindra Bank')
    assert both.index('Kotak Mahindra Bank') < both.index('State Bank of India')


# --- latest updates cache -----------------------------------------------------

def test_updates_are_cached(monkeypatch):
    banking_data_service._updates_cache.clear()
    service = BankingDataService()
    calls = []

    def fake_search(category):
        calls.append(category)
        return [{'title': f'{category} news', 'snippet': 's', 'link': 'https://example.com'}]

    monkeypatch.setattr(service.search_service, 'get_latest_banking_updates', fake_search)
    first = service.fetch_latest_updates('rbi')
    second = service.fetch_latest_updates('rbi')
    assert first == second and len(first) == 1
    assert calls == ['rbi']

    # Expired cache + failed search: keep showing the older news
    banking_data_service._updates_cache['rbi'] = (0, first)
    monkeypatch.setattr(service.search_service, 'get_latest_banking_updates', lambda c: [])
    assert service.fetch_latest_updates('rbi') == first
