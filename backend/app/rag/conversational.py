from groq import Groq
from app.rag_clients import GROQ_MODEL

def answer_conversationally(
    groq_client: Groq,
    new_message: str,
    recent_messages: list[dict],
    ltm_context: str = "",        # ← add this
) -> str:
    history = ""
    for msg in recent_messages:
        role     = "User" if msg["role"] == "user" else "Assistant"
        history += f"{role}: {msg['content']}\n"

    # inject LTM if available
    user_profile = f"\n{ltm_context}\n" if ltm_context else ""

    prompt = f"""You are a helpful financial assistant.{user_profile}
Answer using only the conversation history — do not make up new facts.
If you cannot answer from history alone, say so clearly.

Conversation history:
{history}

User: {new_message}
Assistant:"""

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_completion_tokens=512,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"I encountered an error: {e}"