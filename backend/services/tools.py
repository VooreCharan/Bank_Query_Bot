"""Banking calculators and tool detection for chat.

The AI is bad at arithmetic, so when a question has the numbers (amount, rate,
tenure) we compute the EMI / maturity here and give the result to the AI as a
verified figure. The same formulas are used by the calculators in the frontend.
"""
import math
import re

# --- number parsing -------------------------------------------------------------

_UNITS = {
    'crore': 1e7, 'crores': 1e7, 'cr': 1e7,
    'lakh': 1e5, 'lakhs': 1e5, 'lac': 1e5, 'lacs': 1e5, 'l': 1e5,
    'thousand': 1e3, 'k': 1e3,
}
_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l|thousand|k)?\b(?!\s*%)", re.I)
_RATE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)", re.I)
_TENURE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(years?|yrs?|y|months?|mos?|m)\b", re.I)


def parse_numbers(text):
    """Pull amount (₹), annual rate (%) and tenure (months) out of free text."""
    text = text or ''
    rate = None
    m = _RATE_RE.search(text)
    if m:
        rate = float(m.group(1))

    months = None
    m = _TENURE_RE.search(text)
    if m:
        value = float(m.group(1))
        months = round(value * 12) if m.group(2).lower().startswith('y') else round(value)

    amount = None
    spans_used = [x.span() for x in (_RATE_RE.search(text), _TENURE_RE.search(text)) if x]
    for m in _AMOUNT_RE.finditer(text):
        if any(a <= m.start(1) < b for a, b in spans_used):
            continue
        value = float(m.group(1).replace(',', ''))
        unit = (m.group(2) or '').lower()
        if unit:
            value *= _UNITS[unit]
        elif value < 1000:
            continue  # bare small numbers are not money
        amount = max(amount or 0, value)
    return {'amount': amount, 'rate': rate, 'months': months}


# --- formulas (same as frontend/src/utils/finance.js) ----------------------------

def emi(principal, annual_rate, months):
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / months
    f = (1 + r) ** months
    return principal * r * f / (f - 1)


def fd_maturity(principal, annual_rate, months, compounding_per_year=4):
    """Fixed deposit with quarterly compounding (how most Indian banks compute it)."""
    return principal * (1 + annual_rate / 100 / compounding_per_year) ** (compounding_per_year * months / 12)


def rd_maturity(monthly, annual_rate, months):
    """Recurring deposit: each instalment compounds quarterly for the months it stays in."""
    q = annual_rate / 400
    return sum(monthly * (1 + q) ** ((months - i) / 3) for i in range(months))


def max_loan(monthly_income, annual_rate, months, existing_emi=0, foir=0.5):
    """Largest loan whose EMI keeps total EMIs within FOIR (share of income) banks allow."""
    allowed = max(monthly_income * foir - existing_emi, 0)
    r = annual_rate / 12 / 100
    if r == 0:
        return allowed * months, allowed
    f = (1 + r) ** months
    return allowed * (f - 1) / (r * f), allowed


def inr(value):
    """Indian grouping: 1234567 -> ₹12,34,567."""
    value = int(round(value))
    s = str(abs(value))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = ','.join([head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'-' if value < 0 else ''}₹{s}"


# --- tool detection -------------------------------------------------------------

_EMI_RE = re.compile(r"\bemi\b|monthly\s+(instal+ment|payment)|loan\s+(repayment|calculator)", re.I)
_FD_RE = re.compile(r"\b(fd|fixed\s+deposit|term\s+deposit)\b", re.I)
_RD_RE = re.compile(r"\b(rd|recurring\s+deposit)\b", re.I)
_ELIGIBLE_RE = re.compile(r"\b(eligib\w*|how\s+much\s+(home\s+|personal\s+|car\s+)?loan\s+can\s+i\s+get|max(imum)?\s+loan)\b", re.I)
_CALC_RE = re.compile(r"\b(calculat\w*|maturity|interest\s+(will|would)|how\s+much\s+(will|would)|return)", re.I)
_COMPARE_RE = re.compile(r"\b(compare|comparison|vs\.?|versus|better|best\s+bank|which\s+bank)\b", re.I)
_SCAM_RE = re.compile(
    r"\b(scam|fraud|fake|phishing|genuine|legit|real\s+or|is\s+this\s+(sms|message|call|link|email)|"
    r"suspicious|spam)\b", re.I)


def detect_tool(text):
    """Which tool page would help with this question, if any.

    Returns {'name': emi|fd|rd|eligibility|compare|scam, 'params': {...}} or None.
    """
    text = text or ''
    nums = parse_numbers(text)
    params = {k: v for k, v in (('amount', nums['amount']), ('rate', nums['rate']),
                                ('months', nums['months'])) if v}
    if _SCAM_RE.search(text):
        return {'name': 'scam', 'params': {}}
    if _ELIGIBLE_RE.search(text) and re.search(r"loan", text, re.I):
        return {'name': 'eligibility', 'params': params}
    if _EMI_RE.search(text):
        return {'name': 'emi', 'params': params}
    if _RD_RE.search(text) and (_CALC_RE.search(text) or nums['amount']):
        return {'name': 'rd', 'params': params}
    if _FD_RE.search(text) and (_CALC_RE.search(text) or nums['amount']):
        return {'name': 'fd', 'params': params}
    if _COMPARE_RE.search(text):
        return {'name': 'compare', 'params': {}}
    return None


def calculation_facts(text):
    """A verified calculation for the prompt when the question has all the numbers."""
    tool = detect_tool(text)
    if not tool:
        return ''
    p = tool['params']
    amount, rate, months = p.get('amount'), p.get('rate'), p.get('months')
    if not (amount and rate is not None and months) or not (0 < rate < 50) or not (0 < months <= 600):
        return ''
    years = f"{months / 12:g} years" if months % 12 == 0 else f"{months} months"
    if tool['name'] == 'emi':
        monthly = emi(amount, rate, months)
        total = monthly * months
        return (f"VERIFIED CALCULATION (use these exact figures): loan {inr(amount)} at {rate:g}% for {years}: "
                f"EMI {inr(monthly)} per month, total interest {inr(total - amount)}, "
                f"total payment {inr(total)}.")
    if tool['name'] == 'fd':
        value = fd_maturity(amount, rate, months)
        return (f"VERIFIED CALCULATION (use these exact figures): FD of {inr(amount)} at {rate:g}% for {years}, "
                f"compounded quarterly: maturity {inr(value)}, interest earned {inr(value - amount)}.")
    if tool['name'] == 'rd':
        value = rd_maturity(amount, rate, months)
        paid = amount * months
        return (f"VERIFIED CALCULATION (use these exact figures): RD of {inr(amount)} per month at {rate:g}% for "
                f"{years}: total deposited {inr(paid)}, maturity {inr(value)}, interest earned {inr(value - paid)}.")
    return ''
