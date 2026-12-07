from groq import Groq
from app.rag_clients import GROQ_MODEL


INTENT_SYSTEM_PROMPT = """You are a query intent classifier for a financial RAG system.

Given a conversation history and a new user message, classify the intent as exactly one of:
- "needs_retrieval" — the user is asking for facts, data, numbers, or analysis that requires looking up documents
- "conversational" — the user wants clarification, rephrasing, simplification, or is making small talk that can be answered from the conversation history alone

Reply with ONLY one word: needs_retrieval or conversational"""


def classify_intent(
    groq_client: Groq,
    new_message: str,
    recent_messages: list[dict],
) -> str:
    """
    Returns 'needs_retrieval' or 'conversational'.
    Falls back to 'needs_retrieval' on any error — safe default.
    """
    # build conversation history string
    history = ""
    for msg in recent_messages[-4:]:   # last 4 messages for context
        role    = "User" if msg["role"] == "user" else "Assistant"
        history += f"{role}: {msg['content']}\n"

    prompt = f"""Conversation history:
{history if history else "No previous messages."}

New user message: {new_message}

Classification:"""

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.0,
            max_completion_tokens=5,   # we only need one word
        )
        result = response.choices[0].message.content.strip().lower()
        if result in {"needs_retrieval", "conversational"}:
            return result
        return "needs_retrieval"   # safe fallback
    except Exception as e:
        print(f"  [intent] classification failed: {e} — defaulting to needs_retrieval")
        return "needs_retrieval"