from groq import Groq
from services.search_service import SearchService
from services.bank_directory import facts_for_query
from services.tools import calculation_facts
from config import Config
import re

class BankingAIAgent:
    def __init__(self):
        try:
            self.client = Groq(api_key=Config.GROQ_API_KEY)
            self.model_name = "openai/gpt-oss-120b"

            print("✓ Groq client initialized")
        except Exception as e:
            print(f"✗ Groq initialization failed: {e}")
            self.client = None
            self.model_name = None

        try:
            self.search_service = SearchService()
            print("✓ Search service initialized")
        except Exception as e:
            print(f"Warning: Search service initialization failed: {e}")
            self.search_service = None

    def clean_response(self, text):
        if not text:
            return text
        # No raw HTML in answers: <br> inside a table row becomes "; ", elsewhere a newline
        text = "\n".join(
            re.sub(r"<br\s*/?>", "; " if line.lstrip().startswith("|") else "\n", line, flags=re.I)
            for line in text.split("\n")
        )
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = "\n".join(line.rstrip() for line in text.split("\n"))
        return text.strip()

    def _generate(self, prompt: str) -> str:
        """Call Groq chat completion API with a simple helper."""
        if not self.client or not self.model_name:
            return (
                "The AI service is currently unavailable because the Groq API key "
                "is missing or invalid."
            )

        chat = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": "You are BankMitra, a helpful, accurate banking assistant for Indian banks."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        return chat.choices[0].message.content

    @staticmethod
    def _split_follow_ups(text):
        """Pull the 'FOLLOW_UPS: a | b | c' line off the end of an answer."""
        match = re.search(r"\n?\s*\**FOLLOW[_ -]?UPS\**\s*:\s*(.+?)\s*$", text or "", re.I | re.S)
        if not match:
            return text, []
        items = [re.sub(r"^[\s\-*\d.)]+", "", q).strip().strip('"') for q in re.split(r"\||\n", match.group(1))]
        return text[:match.start()].rstrip(), [q for q in items if 3 < len(q) <= 90][:3]

    def build_prompt(self, query, bank_name=None, language="en", history=None, user_name=None, document=None):
        """Search the web and build the answer prompt. Returns (prompt, search_results).

        document: {'filename', 'excerpts'} of a file the user uploaded, answered from first.
        """
        search_results = []
        if self.search_service and not document:
            try:
                search_results = self.search_service.search_banking_info(query, bank_name)
                print(f"[DEBUG] Found {len(search_results)} search results")
            except Exception as e:
                print(f"[WARNING] Search failed: {e}")

        context = ""
        if search_results:
            context += "\nRelevant information from the web:"
            for idx, result in enumerate(search_results[:3], 1):
                context += f"\n{idx}. {result.get('title', '')}"
                context += f"\n   {result.get('snippet', '')}"

        # With a document, contacts only for a chosen bank (not every bank's list)
        verified = facts_for_query(query, bank_name) if (bank_name or not document) else ''
        if verified:
            context = f"\nVERIFIED CONTACTS (from the banks' official websites):\n{verified}\n" + context

        calculation = calculation_facts(query)
        if calculation:
            context = f"\n{calculation}\n" + context

        if document:
            context = (f"\nDOCUMENT the user uploaded (\"{document['filename']}\"), relevant parts:\n"
                       f"<<<\n{document['excerpts']}\n>>>\n"
                       "Answer from this document first and say when something isn't in it. Explain terms, "
                       "charges and dates in simple words. Never repeat full account, card, PAN or Aadhaar "
                       "numbers from it: show only the last 4 digits.\n" + context)

        recent = "\n".join(
            f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content'][:600]}"
            for m in (history or [])[-6:]
        )
        lang = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil",
                "bn": "Bengali", "mr": "Marathi"}.get(language, "English")

        prompt = f"""You are BankMitra, an expert, friendly AI banking assistant for Indian banks.

Who you're talking to: {f"{user_name} (address them by name only occasionally)" if user_name else "a guest user"}
Bank: {bank_name or ("the bank in the user's document; answer about this document only, do not compare with other banks" if document else "no specific bank: give an answer that applies across Indian banks, and mention where it differs between major banks")}

{f"Conversation so far:{chr(10)}{recent}{chr(10)}" if recent else ""}{context}

User's latest message: {query}

How to answer:
- First understand what the user actually wants (use the conversation for follow-ups like "what about..." or "and for seniors?") and answer exactly that.
- Be accurate and practical: steps, eligibility, documents, charges or limits where relevant. If figures change often (rates, charges), give the typical range and say to confirm on the bank's official site or app.
- Format for a chat bubble on a phone, easy to scan:
  * Start with ONE short sentence that directly answers the question (no heading before it).
  * Then 2-4 short sections, each with a "### " heading (e.g. "### Steps", "### Helpline", "### Charges").
  * Use numbered lists for steps and "-" bullets for options; one idea per line, max ~15 words per line.
  * Bold only key facts (phone numbers, amounts, app/menu names).
  * Use a table ONLY to compare 2-4 short items, with at most 3 columns and a few words per cell. Never put steps or long text in tables.
  * Never use HTML tags (no <br>), never use "---" separators.
  * End with one "> 💡 **Tip:** ..." line when there is a useful safety or money tip.
  * Keep the whole answer under about 180 words unless the user asks for detail.
- If the question is ambiguous, give the most likely answer and ask one short clarifying question at the end.
- Phone numbers: give ONLY numbers listed under VERIFIED CONTACTS, copied exactly. Never take phone numbers from web results or memory, and never invent one. If the user needs a line that isn't listed (e.g. NRI or a specific product), give the bank's main listed helpline and official website instead. Don't state call hours or charges unless they're listed. When you mention a bank's website, use the official website from VERIFIED CONTACTS (banks moved to .bank.in addresses), not older addresses from web results.
- Never ask for or accept passwords, OTPs, PINs, CVV or full card numbers; warn the user if they share them.
- Reply in {lang}.

After the answer, on a new last line, write exactly:
FOLLOW_UPS: <question 1> | <question 2> | <question 3>
with three short, specific follow-up questions the user is likely to ask next (in {lang}, max 8 words each)."""
        return prompt, search_results

    UNAVAILABLE = ("The AI service is currently unavailable because the Groq API "
                   "key or model configuration is not valid.")

    def stream_query(self, query, bank_name=None, language="en", history=None, user_name=None, document=None):
        """Answer like process_query, but yield the text as it is written.

        Yields ('delta', text) pieces, then one ('done', result) with the cleaned
        answer, sources and follow-ups (the same dict process_query returns).
        """
        result = {"sources": [], "language": language, "needs_location": False, "follow_ups": []}
        if not self.client or not self.model_name:
            yield "delta", self.UNAVAILABLE
            yield "done", {**result, "answer": self.UNAVAILABLE}
            return
        raw = ""
        try:
            prompt, search_results = self.build_prompt(query, bank_name, language, history, user_name, document)
            result["sources"] = search_results[:3]
            stream = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "You are BankMitra, a helpful, accurate banking assistant for Indian banks."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                stream=True,
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                piece = chunk.choices[0].delta.content or ""
                if piece:
                    raw += piece
                    yield "delta", piece
        except Exception as e:
            print(f"[ERROR] stream_query failed: {e}")
            if not raw:
                raw = "I encountered an internal error while processing your request. Please try again later."
                yield "delta", raw
        answer, follow_ups = self._split_follow_ups(self.clean_response(raw))
        yield "done", {**result, "answer": answer, "follow_ups": follow_ups}

    def process_query(self, user_id, session_id, query, bank_name=None, language="en",
                      history=None, user_name=None, document=None):
        """Answer a banking question.

        history: earlier messages of this chat [{role, content}], so follow-ups make sense.
        bank_name None means a general answer that applies to any bank.
        """
        try:
            print(f"[DEBUG] Processing: {query}")

            if not self.client or not self.model_name:
                return {
                    "answer": (
                        "The AI service is currently unavailable because the Groq API "
                        "key or model configuration is not valid."
                    ),
                    "sources": [],
                    "language": "en",
                    "needs_location": False,
                    "follow_ups": [],
                }

            prompt, search_results = self.build_prompt(query, bank_name, language, history, user_name, document)

            print("[DEBUG] Generating response with Groq...")
            raw_answer = self._generate(prompt)
            answer, follow_ups = self._split_follow_ups(self.clean_response(raw_answer))
            print(f"[DEBUG] Response generated: {len(answer)} characters")

            return {
                "answer": answer,
                "sources": search_results[:3],
                "language": language,
                "needs_location": False,
                "follow_ups": follow_ups,
            }

        except Exception as e:
            print(f"[ERROR] process_query failed: {e}")
            import traceback
            traceback.print_exc()
            return {
                "answer": (
                    "I encountered an internal error while processing your request. "
                    "Please try again later."
                ),
                "sources": [],
                "language": language,
                "needs_location": False,
                "follow_ups": [],
            }

    def get_banking_faq_answer(self, question, bank_name=None):
        try:
            if not self.client or not self.model_name:
                return (
                    "The AI FAQ service is currently unavailable because the Groq API "
                    "configuration is not valid."
                )

            prompt = f"""Answer this banking question concisely and clearly:

Question: {question}
Bank: {bank_name if bank_name else 'General Banking'}

Provide a clear, well-formatted answer with bullet points or steps if needed."""
            raw = self._generate(prompt)
            return self.clean_response(raw)
        except Exception as e:
            print(f"FAQ error: {e}")
            return "Unable to answer this question right now due to an internal error."

    def format_location_response(self, location_data):
        if not location_data or not location_data.get("results"):
            return "No banks or ATMs found in this area."

        results = location_data["results"][:5]
        response = (
            f"Found {len(results)} banking facilities near "
            f"{location_data.get('location', 'your location')}:\n\n"
        )

        for idx, bank in enumerate(results, 1):
            response += f"{idx}. **{bank['name']}** ({bank['type']})\n"
            response += f"   📍 {bank['address']}\n"
            response += f"   📏 {bank['distance_km']} km away\n"
            if bank.get("phone"):
                response += f"   📞 {bank['phone']}\n"
            if bank.get("opening_hours"):
                response += f"   ⏰ {bank['opening_hours']}\n"
            response += "\n"

        return self.clean_response(response)
