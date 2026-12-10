"""Official contact details for the supported banks.

Numbers were checked against each bank's own website (December 2026). The AI is
told to use these exactly instead of numbers from web search or memory, which are
often outdated (for example, Indian Bank moved to 1800 1700 in September 2025).
Re-check them from time to time on the pages listed in `source`.
"""
import re

CYBER_FRAUD_HELPLINE = '1930'  # National Cyber Crime helpline (cybercrime.gov.in)

BANK_DIRECTORY = {
    'State Bank of India (SBI)': {
        'helplines': ['1800 1234', '1800 2100', '1800 11 2211', '1800 425 3800'],
        'fraud': ['1800 11 1109'],
        'website': 'sbi.bank.in',
        'source': 'https://sbi.bank.in/web/customer-care/contact-centre',
    },
    'HDFC Bank': {
        'helplines': ['1800 1600', '1800 2600'],
        'complaints': ['1800 258 3838'],
        'website': 'hdfc.bank.in',
        'source': 'https://www.hdfc.bank.in/contact-us/customer-care',
    },
    'ICICI Bank': {
        'helplines': ['1800 1080'],
        'overseas': ['+91 22 3366 7777'],
        'website': 'icici.bank.in',
        'source': 'https://www.icici.bank.in/customer-care',
    },
    'Axis Bank': {
        'helplines': ['1800 209 5577', '1800 103 5577'],
        'chargeable': ['1860 419 5555', '1860 500 5555'],
        'website': 'axis.bank.in',
        'source': 'https://www.axis.bank.in/contact-us',
    },
    'Punjab National Bank (PNB)': {
        'helplines': ['1800 1800', '1800 2021'],
        'chargeable': ['0120 249 0000'],
        'credit_cards': ['1800 180 2345'],
        'website': 'pnb.bank.in',
        'source': 'https://www.pnb.bank.in/contact-centre.html',
    },
    'Bank of Baroda': {
        'helplines': ['1800 5700', '1800 5000'],
        'overseas': ['+91 79 6629 6009'],
        'website': 'bankofbaroda.bank.in',
        'source': 'https://www.bankofbaroda.bank.in/contact-us',
    },
    'Canara Bank': {
        'helplines': ['1800 1030'],
        'pensioners': ['1800 1032'],
        'website': 'canarabank.bank.in',
        'source': 'https://canarabank.bank.in/pages/contactus',
    },
    'Union Bank of India': {
        'helplines': ['1800 2333', '1800 8333', '1800 8331', '1800 8332'],
        'fraud': ['1800 2222 43', '1800 2222 44'],
        'website': 'unionbankofindia.bank.in',
        'source': 'https://www.unionbankofindia.bank.in/en/common/contact-us',
    },
    'Bank of India': {
        'helplines': ['1800 103 1906', '1800 220 229'],
        'chargeable': ['022 4091 9191'],
        'credit_cards': ['1800 220 088'],
        'debit_card_block': ['1800 425 1112'],
        'website': 'bankofindia.bank.in',
        'source': 'https://bankofindia.bank.in/customer-care',
    },
    'IndusInd Bank': {
        'helplines': ['1800 266 0447'],
        'website': 'indusind.bank.in',
        'source': 'https://www.indusind.bank.in/in/en/personal/reach-us.html',
    },
    'Kotak Mahindra Bank': {
        'helplines': ['1860 266 2666'],
        'website': 'kotak.bank.in',
        'source': 'https://www.kotak.com/en/customer-service/contact-us/phone-banking.html',
        'note': '1860 numbers are not toll-free; normal call charges apply',
    },
    'Yes Bank': {
        'helplines': ['1800 1200'],
        'credit_cards': ['1800 103 1212'],
        'website': 'yes.bank.in',
        'source': 'https://yesorigins.yes.bank.in/ords/r/yesorigins/complaint-form/main',
    },
    'IDBI Bank': {
        'helplines': ['1800 209 4324', '1800 22 1070'],
        'chargeable': ['022 6771 9100'],
        'debit_card_block': ['1800 22 6999'],
        'website': 'idbi.bank.in',
        'source': 'https://www.idbi.bank.in/contact-us.aspx',
    },
    'Central Bank of India': {
        'helplines': ['1800 3030'],
        'pensioners': ['1800 203 1911'],
        'website': 'centralbank.bank.in',
        'source': 'https://centralbank.bank.in/en/customer_care',
    },
    'Indian Bank': {
        'helplines': ['1800 1700'],
        'overseas': ['+91 22 4444 2888'],
        'website': 'indianbank.bank.in',
        'source': 'https://indianbank.bank.in/en/quick-contact',
    },
}

_LABELS = {
    'helplines': 'Customer care',
    'fraud': 'Fraud / unauthorised transactions',
    'complaints': 'Complaints',
    'chargeable': 'Chargeable line',
    'overseas': 'From abroad',
    'credit_cards': 'Credit cards',
    'debit_card_block': 'Block debit card',
    'pensioners': 'Pensioners',
}

CONTACT_RE = re.compile(
    r"\b(helpline|help line|customer care|customer service|contact|call|phone|number|toll|"
    r"block|lost|stolen|fraud|scam|complain|complaint|unauthori[sz]ed|hack)", re.I)


def contact_facts(bank_name):
    """Plain-text lines with the official contacts of one bank, or '' if unknown."""
    info = BANK_DIRECTORY.get(bank_name or '')
    if not info:
        return ''
    lines = [f"Official contacts for {bank_name} (verified from the bank's website):"]
    for key, label in _LABELS.items():
        if info.get(key):
            lines.append(f"- {label}: {', '.join(info[key])}")
    lines.append(f"- Official website: {info['website']}")
    if info.get('note'):
        lines.append(f"- Note: {info['note']}")
    return '\n'.join(lines)


def facts_for_query(query, bank_name=None):
    """The contact facts worth adding to the prompt for this question.

    A chosen bank always gets its contacts (the answer often needs them). A question
    about contacting a bank gets every bank's contacts, since it may name several.
    """
    if CONTACT_RE.search(query or ''):
        names = sorted(BANK_DIRECTORY, key=lambda n: n != bank_name)  # chosen bank first
    elif bank_name in BANK_DIRECTORY:
        names = [bank_name]
    else:
        return ''
    facts = '\n\n'.join(contact_facts(name) for name in names)
    return f"{facts}\n- National cyber fraud helpline (any bank): {CYBER_FRAUD_HELPLINE}"
