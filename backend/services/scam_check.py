"""Check an SMS, email, call script or link for signs of banking fraud.

Fixed rules catch the well-known tricks (OTP requests, fake KYC, shortened links,
remote-access apps...). The AI then judges the whole message. The rules set a
floor: a message with a serious red flag is never called safe.
"""
import json
import re
from urllib.parse import urlparse

from services.bank_directory import BANK_DIRECTORY, CYBER_FRAUD_HELPLINE

OFFICIAL_DOMAINS = {info['website'] for info in BANK_DIRECTORY.values()} | {
    'sbi.co.in', 'onlinesbi.sbi', 'hdfcbank.com', 'icicibank.com', 'axisbank.com', 'pnbindia.in',
    'bankofbaroda.in', 'canarabank.com', 'unionbankofindia.co.in', 'bankofindia.co.in',
    'indusind.com', 'kotak.com', 'yesbank.in', 'idbibank.in', 'centralbankofindia.co.in',
    'indianbank.in', 'rbi.org.in', 'npci.org.in', 'incometax.gov.in', 'cybercrime.gov.in',
}
OFFICIAL_NUMBERS = {re.sub(r'\D', '', n) for info in BANK_DIRECTORY.values()
                    for key in ('helplines', 'fraud', 'complaints', 'credit_cards', 'debit_card_block')
                    for n in info.get(key, [])}

# (pattern, severity, reason). Severity 3 = almost always fraud.
RULES = [
    (r"\b(share|send|tell|provide|enter|give)\b[^.]{0,40}\b(otp|one[\s-]time\s+password|pin|cvv|password|mpin)\b"
     r"|\b(otp|cvv|mpin|pin)\b[^.]{0,30}\b(share|send|tell|provide)\b",
     3, "Asks for an OTP, PIN, CVV or password. No bank ever asks for these."),
    (r"\b(anydesk|teamviewer|quick\s*support|rustdesk|airdroid|screen\s*shar\w*)\b",
     3, "Asks you to install a screen-sharing or remote-access app. Fraudsters use these to take over your phone."),
    (r"\.apk\b|download\s+(this|the)\s+app\s+from\s+(this\s+)?link",
     3, "Asks you to install an app from a link (APK). Real bank apps come only from the Play Store or App Store."),
    (r"\b(enter|type)\s+(your\s+)?(upi\s+)?pin\s+to\s+(receive|get|claim)|\bscan\b[^.]{0,30}\bto\s+(receive|get)\b",
     3, "Says you must enter your UPI PIN or scan a QR code to receive money. You never need a PIN to receive money."),
    (r"\b(kyc|pan|aadhaar)\b[^.]{0,40}\b(expir\w*|updat\w*|pending|suspend\w*|block\w*|verify|link)\b",
     2, "Claims your KYC/PAN/Aadhaar needs urgent updating, a common way to make you click a link."),
    (r"\b(account|card|net\s*banking|yono|wallet)\b[^.]{0,30}\b(block\w*|suspend\w*|deactivat\w*|frozen|freez\w*|"
     r"locked|closed)\b",
     2, "Threatens that your account or card will be blocked, to rush you."),
    (r"\b(within|in)\s+\d+\s*(hours?|hrs?|minutes?|mins?)\b|\b(immediately|urgent\w*|today\s+itself|last\s+chance)\b",
     1, "Creates urgency so you act without checking."),
    (r"\b(lottery|lucky\s+draw|you\s+(have\s+)?won|prize|reward\s+points?\s+(expir\w*|redeem)|cashback\s+of|"
     r"gift\s+voucher|kbc)\b",
     2, "Promises a prize, lottery or reward you didn't enter for."),
    (r"\b(refund|electricity|power)\b[^.]{0,40}\b(click|call|contact|update|disconnect\w*)\b",
     1, "Mentions a refund or a bill disconnection with a link or number to contact."),
    (r"\b(work\s+from\s+home|part[\s-]time\s+job|like\s+(youtube\s+)?videos|daily\s+income|earn\s+\d+)",
     2, "Offers easy money or a task-based job, a common trap that ends in deposits you lose."),
    (r"\b(digital\s+arrest|cbi|customs|narcotics|police|ed\s+officer)\b[^.]{0,60}\b(case|arrest|parcel|warrant)\b",
     3, "Claims police/CBI/customs action and 'digital arrest'. Real officers never do this over a call."),
]

SHORTENERS = re.compile(r"\b(bit\.ly|tinyurl\.com|t\.co|goo\.gl|cutt\.ly|is\.gd|rb\.gy|shorturl\.at|"
                        r"tiny\.cc|ow\.ly|rebrand\.ly)/", re.I)
URL_RE = re.compile(r"\b((?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s]*)?)", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?([6-9]\d{4}[\s-]?\d{5}|1800[\s-]?\d{2,4}[\s-]?\d{2,4})(?!\d)")
BANK_WORDS = re.compile(r"\b(sbi|hdfc|icici|axis|pnb|kotak|yes\s*bank|idbi|canara|baroda|bob|union\s+bank|"
                        r"indusind|bank|rbi|npci)\b", re.I)


def _domain(url):
    if '://' not in url:
        url = 'http://' + url
    host = (urlparse(url).hostname or '').lower()
    return host[4:] if host.startswith('www.') else host


def _is_official(host):
    return any(host == d or host.endswith('.' + d) for d in OFFICIAL_DOMAINS)


def rule_check(text):
    """Return (score, reasons) from the fixed rules."""
    reasons, score = [], 0
    for pattern, severity, reason in RULES:
        if re.search(pattern, text, re.I):
            reasons.append(reason)
            score = max(score, severity)

    if SHORTENERS.search(text):
        reasons.append("Uses a shortened link that hides where it really goes.")
        score = max(score, 2)

    mentions_bank = bool(BANK_WORDS.search(text))
    for url in URL_RE.findall(text):
        host = _domain(url)
        if not host or '.' not in host or re.fullmatch(r"[\d.]+", host):
            continue
        if _is_official(host):
            continue
        if mentions_bank and re.search(r"(sbi|hdfc|icici|axis|pnb|kotak|yono|bank|rbi|kyc)", host):
            reasons.append(f"The link goes to '{host}', which looks like a bank's site but is not its official address.")
            score = max(score, 3)
        elif mentions_bank and not SHORTENERS.search(url):
            reasons.append(f"Mentions a bank but links to '{host}', which is not an official bank website.")
            score = max(score, 2)

    if mentions_bank:
        for number in PHONE_RE.findall(text):
            digits = re.sub(r'\D', '', number)
            if digits.startswith(('6', '7', '8', '9')) and len(digits) == 10:
                reasons.append(f"Asks you to contact a personal mobile number ({number.strip()}). "
                               "Banks use official toll-free numbers.")
                score = max(score, 2)
            elif digits.startswith('1800') and digits not in OFFICIAL_NUMBERS:
                reasons.append(f"The number {number.strip()} is not on the bank's official list of helplines.")
                score = max(score, 1)
    return score, list(dict.fromkeys(reasons))


SAFE_STEPS = [
    "Don't click links, call numbers or install apps from this message.",
    "Never share OTP, PIN, CVV or passwords, not even with 'bank staff'.",
    "Check directly in your bank's official app, or call the number on the back of your card.",
    f"If you lost money, call **{CYBER_FRAUD_HELPLINE}** at once and report at **cybercrime.gov.in**, then tell your bank.",
]


def check_message(text, client=None, model='openai/gpt-oss-120b', language='en'):
    """Return {risk: high|medium|low, verdict, reasons[], steps[]}."""
    text = (text or '').strip()[:4000]
    score, reasons = rule_check(text)
    rule_risk = 'high' if score >= 3 else 'medium' if score >= 1 else 'low'

    ai = None
    if client:
        lang = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil",
                "bn": "Bengali", "mr": "Marathi"}.get(language, "English")
        prompt = f"""You are a banking fraud analyst in India. Judge whether this message is a scam.

Message:
\"\"\"{text}\"\"\"

Red flags already found by rules: {json.dumps(reasons) if reasons else "none"}

Official bank websites end in .bank.in (or the bank's known domain). Banks never ask for OTP/PIN/CVV,
never ask you to install screen-sharing apps, and never send KYC links by SMS.

Reply with JSON only: {{"risk": "high"|"medium"|"low", "verdict": "<one short sentence>",
"reasons": ["<short reason>", ...up to 4], "steps": ["<what the user should do>", ...up to 3]}}.
Write verdict, reasons and steps in {lang}. "low" only if it looks like a normal, genuine message."""
        try:
            chat = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                response_format={"type": "json_object"},
            )
            ai = json.loads(chat.choices[0].message.content)
        except Exception as e:
            print(f"[WARNING] Scam check AI failed: {e}")

    order = {'low': 0, 'medium': 1, 'high': 2}
    risk = rule_risk
    verdict = None
    ai_reasons, ai_steps = [], []
    if isinstance(ai, dict):
        ai_risk = ai.get('risk') if ai.get('risk') in order else None
        if ai_risk and order[ai_risk] > order[risk]:
            risk = ai_risk
        if ai_risk == risk:
            verdict = str(ai.get('verdict') or '')[:300] or None
        ai_reasons = [str(r)[:200] for r in (ai.get('reasons') or []) if r][:4]
        ai_steps = [str(s)[:200] for s in (ai.get('steps') or []) if s][:3]

    if not verdict:
        verdict = {
            'high': "This looks like a scam. Don't respond to it.",
            'medium': "This message has warning signs. Treat it as suspicious until you verify it.",
            'low': "No clear scam signs found, but stay careful and verify through official channels.",
        }[risk]

    # The AI often restates the rule findings: add only up to 2 of its own, and only if rules found little
    extra = [r for r in ai_reasons if r not in reasons][:max(0, 2 - len(reasons) // 2)]
    all_reasons = list(dict.fromkeys(reasons + extra))[:5]
    steps = ai_steps + [s for s in SAFE_STEPS if risk != 'low' or 'OTP' in s]
    return {
        'risk': risk,
        'verdict': verdict,
        'reasons': all_reasons,
        'steps': list(dict.fromkeys(steps))[:5],
        'helpline': CYBER_FRAUD_HELPLINE,
    }
