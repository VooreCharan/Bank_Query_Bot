"""Work out what the user wants before answering.

Greetings and small talk are answered at once (no bank needed), general banking
questions are answered without forcing a bank choice, a bank named in the message
is picked up automatically, and only bank-specific questions with no bank at all
ask the user to choose one.
"""
import json
import re
from typing import Dict, List, Optional

from services.location_service import BANK_ALIASES

# Intents
GREETING = 'greeting'          # hi, hello, good morning
SMALL_TALK = 'small_talk'      # how are you, who are you, what can you do
THANKS = 'thanks'
GOODBYE = 'goodbye'
GENERAL = 'general_banking'    # concept or how-to that applies to any bank
BANK_SPECIFIC = 'bank_specific'  # needs a particular bank's data
LOCATION = 'location'          # branch / ATM near somewhere
OFF_TOPIC = 'off_topic'

CONVERSATIONAL = {GREETING, SMALL_TALK, THANKS, GOODBYE, OFF_TOPIC}

LANGUAGE_NAMES = {
    'en': 'English', 'hi': 'Hindi', 'te': 'Telugu', 'ta': 'Tamil',
    'bn': 'Bengali', 'mr': 'Marathi',
}

_GREETING_RE = re.compile(
    r"^(hi+|hii+|hey+|hello+|helo|hola|namaste|namaskar(am)?|vanakkam|good\s+(morning|afternoon|evening|day)|"
    r"yo|sup|what'?s\s+up|greetings)\b[\s!.,]*(there|bot|bankmitra|mitra|buddy|friend|team)?[\s!.,🙏👋😊]*$",
    re.I,
)
_THANKS_RE = re.compile(r"^(thanks?( you)?|thank u|thx|ty|dhanyavad|dhanyavaad|shukriya|great,? thanks?|ok(ay)?,? thanks?)\b[\s!.,🙏😊]*(a lot|so much)?[\s!.,🙏😊]*$", re.I)
_BYE_RE = re.compile(r"^(bye+|goodbye|good\s*bye|see\s+you|see\s+ya|ttyl|good\s+night|tata)\b[\s!.,👋]*$", re.I)

# Fixed replies, so plain greetings answer instantly in the user's language.
_TEMPLATES = {
    GREETING: {
        'en': ("Hi{name}! 👋 I'm **BankMitra**, your banking assistant. How can I help you today?"),
        'hi': ("नमस्ते{name}! 👋 मैं **BankMitra** हूँ, आपका बैंकिंग सहायक। आज मैं आपकी क्या मदद कर सकता हूँ?"),
        'te': ("నమస్తే{name}! 👋 నేను **BankMitra**, మీ బ్యాంకింగ్ సహాయకుడిని. ఈరోజు మీకు ఎలా సహాయం చేయగలను?"),
        'ta': ("வணக்கம்{name}! 👋 நான் **BankMitra**, உங்கள் வங்கி உதவியாளர். இன்று நான் உங்களுக்கு எப்படி உதவலாம்?"),
        'bn': ("নমস্কার{name}! 👋 আমি **BankMitra**, আপনার ব্যাংকিং সহকারী। আজ আমি কীভাবে সাহায্য করতে পারি?"),
        'mr': ("नमस्कार{name}! 👋 मी **BankMitra**, तुमचा बँकिंग सहाय्यक. आज मी तुम्हाला कशी मदत करू?"),
    },
    THANKS: {
        'en': "You're welcome{name}! 😊 Anything else I can help you with?",
        'hi': "आपका स्वागत है{name}! 😊 क्या मैं और किसी चीज़ में मदद कर सकता हूँ?",
        'te': "మీకు స్వాగతం{name}! 😊 ఇంకేమైనా సహాయం కావాలా?",
        'ta': "மகிழ்ச்சி{name}! 😊 வேறு ஏதாவது உதவி வேண்டுமா?",
        'bn': "আপনাকে স্বাগতম{name}! 😊 আর কিছু সাহায্য লাগবে?",
        'mr': "आपले स्वागत आहे{name}! 😊 आणखी काही मदत हवी आहे का?",
    },
    GOODBYE: {
        'en': "Goodbye{name}! 👋 Come back anytime you have a banking question.",
        'hi': "अलविदा{name}! 👋 जब भी बैंकिंग से जुड़ा सवाल हो, ज़रूर पूछिए।",
        'te': "వీడ్కోలు{name}! 👋 బ్యాంకింగ్ ప్రశ్న ఉన్నప్పుడల్లా మళ్ళీ రండి.",
        'ta': "சென்று வாருங்கள்{name}! 👋 வங்கி கேள்வி இருந்தால் எப்போது வேண்டுமானாலும் வாருங்கள்.",
        'bn': "বিদায়{name}! 👋 ব্যাংকিং প্রশ্ন থাকলে যেকোনো সময় আসবেন।",
        'mr': "निरोप{name}! 👋 बँकिंगबद्दल प्रश्न असल्यास कधीही या.",
    },
}

# The user's own card / account / money problem: the answer depends on their bank
# (helpline, app steps, charges), so ask which bank before answering.
_PERSONAL_RE = re.compile(
    r"\b(i|i've|i'm|my|me|mine|our)\b.*\b(lost|stolen|misplaced|block|blocked|freeze|frozen|stuck|failed|"
    r"deducted|debited|refund|not\s+received|didn'?t\s+receive|wrong(ly)?\s+(sent|transfer)|fraud|scam|hacked|"
    r"complain\w*|locked|forgot|forgotten|reset|change|update|activate|close|open|apply|balance|statement|"
    r"limit|charges?|fees?|interest|emi|loan|kyc|cheque|card|account|pin|password|net\s*banking|mobile\s*banking)\b"
    r"|\b(lost|stolen|block|freeze)\s+(my|the|a)?\s*(atm|debit|credit)?\s*card\b"
    r"|\b(customer\s*care|helpline|toll[-\s]?free|ifsc|branch\s+timings?)\b",
    re.I,
)

# Comparisons / "which bank is best" are answered across banks, never "which bank?"
_COMPARE_RE = re.compile(r"\b(compare|comparison|vs\.?|versus|best\s+bank|which\s+bank|across\s+banks|all\s+banks|top\s+banks)\b", re.I)

_ASK_BANK = {
    'en': "Sure, I can help with that. Which bank is it for? Pick one below and I'll answer right away.",
    'hi': "ज़रूर, मैं मदद करूँगा। यह किस बैंक के लिए है? नीचे से चुनें, मैं तुरंत जवाब दूँगा।",
    'te': "తప్పకుండా సహాయం చేస్తాను. ఇది ఏ బ్యాంక్ కోసం? క్రింద ఎంచుకోండి, వెంటనే సమాధానం ఇస్తాను.",
    'ta': "நிச்சயம் உதவுகிறேன். இது எந்த வங்கிக்கானது? கீழே தேர்ந்தெடுங்கள், உடனே பதில் தருகிறேன்.",
    'bn': "অবশ্যই সাহায্য করব। এটি কোন ব্যাংকের জন্য? নিচ থেকে বেছে নিন, এখনই উত্তর দেব।",
    'mr': "नक्कीच मदत करेन. हे कोणत्या बँकेसाठी आहे? खाली निवडा, मी लगेच उत्तर देतो.",
}

# Suggested next questions shown as chips under a reply
_STARTER_SUGGESTIONS = [
    'How do I open a savings account?',
    'Compare home loan interest rates',
    'How to block a lost debit card?',
]


# Informal names people type, on top of the location aliases
_EXTRA_ALIASES = {
    'Axis Bank': ['Axis'],
    'Bank of Baroda': ['Baroda', 'BoB'],
    'Kotak Mahindra Bank': ['Kotak Mahindra'],
    'Union Bank of India': ['Union Bank'],
}


def _bank_patterns(banks: List[str]):
    patterns = []
    for bank in banks:
        aliases, excludes = BANK_ALIASES.get(bank, ([bank], []))
        for alias in list(aliases) + _EXTRA_ALIASES.get(bank, []):
            patterns.append((re.compile(r"\b" + re.escape(alias) + r"\b", re.I), bank, excludes))
    # Longest alias first: "Bank of India" must not win over "Central Bank of India"
    patterns.sort(key=lambda p: -len(p[0].pattern))
    return patterns


class IntentRouter:
    def __init__(self, groq_client, banks: List[str], model: str = 'openai/gpt-oss-20b'):
        self.client = groq_client
        self.model = model
        self.banks = banks
        self._patterns = _bank_patterns(banks)

    # ---------- bank detection ----------
    def detect_bank(self, text: str) -> Optional[str]:
        """The bank named in the text, e.g. 'SBI min balance' -> 'State Bank of India (SBI)'."""
        lowered = text.lower()
        for pattern, bank, excludes in self._patterns:
            if pattern.search(text) and not any(ex in lowered for ex in excludes):
                return bank
        return None

    # ---------- intent ----------
    def quick_intent(self, text: str) -> Optional[str]:
        t = text.strip()
        if _GREETING_RE.match(t):
            return GREETING
        if _THANKS_RE.match(t):
            return THANKS
        if _BYE_RE.match(t):
            return GOODBYE
        return None

    def classify(self, text: str, history: List[Dict], language: str = 'en') -> Dict:
        """Return {'intent', 'bank' (named in the text or None), 'ask_bank' (text or None)}."""
        lang = LANGUAGE_NAMES.get(language, 'English')
        quick = self.quick_intent(text)
        if quick:
            return {'intent': quick, 'bank': None, 'ask_bank': None}

        bank = self.detect_bank(text)
        if not self.client:
            return {'intent': BANK_SPECIFIC if _PERSONAL_RE.search(text) else GENERAL,
                    'bank': bank, 'ask_bank': None}

        recent = '\n'.join(f"{m['role']}: {m['content'][:200]}" for m in history[-4:]) or '(none)'
        prompt = f"""Classify the user's latest message to an Indian banking assistant.

Recent conversation:
{recent}

Latest message: "{text}"

Intents:
- greeting: hello / hi with nothing else
- small_talk: chit-chat or questions about the assistant itself (how are you, who are you, what can you do, who made you)
- thanks: thanking
- goodbye: ending the chat
- general_banking: ONLY a pure knowledge question whose answer is identical for every bank: definitions and concepts ("what is a fixed deposit", "how does UPI work", "difference between NEFT and RTGS", "what is a CIBIL score"), RBI rules, general money tips, comparisons across banks
- bank_specific: anything about the user's OWN card, account, loan, money or transaction (lost/stolen/blocked card, failed or wrong transaction, money deducted, refund, fraud, forgot PIN/password, check balance, open/close/apply, complaints), or anything that needs one bank's own details (its rates, charges, minimum balance, customer care number, app steps, eligibility, products). When unsure between general_banking and bank_specific, choose bank_specific.
- location: wants a branch or ATM near a place or near them
- off_topic: not about banking, money or finance

A follow-up like "what about for senior citizens?" takes the intent of the conversation it continues.
Reply with JSON only: {{"intent": "<one intent>", "ask_bank": "<only if bank_specific: one short, caring sentence in {lang} that acknowledges the user's situation and asks which bank it is for, e.g. 'Sorry to hear you lost your card! Which bank issued it? I'll give you the exact steps and helpline to block it right away.'>"}}"""
        try:
            chat = self.client.chat.completions.create(
                model=self.model,
                messages=[{'role': 'user', 'content': prompt}],
                response_format={'type': 'json_object'},
                temperature=0,
                max_completion_tokens=300,
                reasoning_effort='low',
            )
            parsed = json.loads(chat.choices[0].message.content)
            intent, ask_bank = parsed.get('intent', GENERAL), parsed.get('ask_bank')
        except Exception as e:
            print(f"[INTENT] classification failed, using keyword rules: {e}")
            intent, ask_bank = GENERAL, None
        valid = {GREETING, SMALL_TALK, THANKS, GOODBYE, GENERAL, BANK_SPECIFIC, LOCATION, OFF_TOPIC}
        if intent not in valid:
            intent = GENERAL
        # Safety net: the user's own card/account problem always goes to their bank
        if intent == GENERAL and _PERSONAL_RE.search(text) and not _COMPARE_RE.search(text):
            intent = BANK_SPECIFIC
        if intent == BANK_SPECIFIC and not bank and _COMPARE_RE.search(text):
            intent = GENERAL
        if not isinstance(ask_bank, str) or not 10 < len(ask_bank) < 300:
            ask_bank = None
        return {'intent': intent, 'bank': bank, 'ask_bank': ask_bank}

    def ask_bank_text(self, language: str, suggested: Optional[str] = None) -> str:
        return suggested or _ASK_BANK.get(language, _ASK_BANK['en'])

    # ---------- conversational replies ----------
    def template_reply(self, intent: str, language: str, name: Optional[str]) -> Optional[str]:
        options = _TEMPLATES.get(intent)
        if not options:
            return None
        text = options.get(language, options['en'])
        sep = ' ' if intent == GREETING else ', '
        return text.format(name=f"{sep}{name}" if name else '')

    def conversational_reply(self, text: str, intent: str, language: str, name: Optional[str],
                             bank: Optional[str], history: List[Dict]) -> str:
        """Small talk / off-topic: a short, friendly reply that steers back to banking."""
        template = self.template_reply(intent, language, name)
        if template:
            return template
        if not self.client:
            return self.template_reply(GREETING, language, name)
        lang = LANGUAGE_NAMES.get(language, 'English')
        recent = '\n'.join(f"{m['role']}: {m['content'][:200]}" for m in history[-4:]) or '(none)'
        prompt = f"""You are BankMitra, a warm, friendly AI banking assistant for Indian banks.
You help with accounts, loans, cards, UPI and digital banking, latest banking news, and finding nearby branches and ATMs, in English, Hindi, Telugu, Tamil, Bengali and Marathi.
{f"The user's name is {name}; use it naturally (not in every sentence)." if name else "The user is a guest; don't invent a name."}
{f"They have selected {bank}." if bank else ""}

Recent conversation:
{recent}

User: {text}

Reply in {lang}, in 1-3 short sentences. {"This request is outside banking. Do NOT do it (no poems, code, stories, trivia or other answers). Kindly say you can only help with banking and money matters, then suggest one related banking topic." if intent == OFF_TOPIC else "Answer naturally and briefly, then offer help with something banking-related. Don't make up facts about who built you; just say you're BankMitra, an AI banking assistant."}"""
        try:
            chat = self.client.chat.completions.create(
                model=self.model,
                messages=[{'role': 'user', 'content': prompt}],
                temperature=0.6,
                max_completion_tokens=400,
                reasoning_effort='low',
            )
            return chat.choices[0].message.content.strip()
        except Exception as e:
            print(f"[INTENT] small talk reply failed: {e}")
            return self.template_reply(GREETING, language, name)

    def starter_suggestions(self, bank: Optional[str]) -> List[str]:
        if bank:
            short = BANK_ALIASES.get(bank, ([bank], []))[0][-1]
            return [f'{short} savings account minimum balance', f'{short} ATM near me',
                    f'How to contact {short} customer care?']
        return list(_STARTER_SUGGESTIONS)
