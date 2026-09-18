from sqlalchemy.orm import Session as DBSession
from sqlalchemy import desc
from app.models import Session, Message, LongTermMemory, User
from groq import Groq
import app.rag_clients as rag_clients


SESSIONS_TO_SUMMARIZE = 5   # look at last 5 sessions for context


LTM_SYSTEM_PROMPT = """You are analyzing a user's conversation history with a 
financial RAG system about NVIDIA annual reports.

Extract and summarize in bullet points:
- What topics/segments does this user frequently research?
- What years or fiscal periods interest them most?
- Do they prefer detailed technical answers or simple summaries?
- What types of questions do they ask (comparisons, specific metrics, trends)?
- Any other notable research patterns or preferences?

Be concise — max 8 bullet points. Start each with a dash (-)."""


def update_ltm(user_id: str, db: DBSession):
    """
    Background task — summarizes user's recent sessions into LTM.
    Called after every 10th message in a session.
    """
    try:
        print(f"  [ltm] updating LTM for user {user_id}...")

        # fetch last N sessions for this user
        recent_sessions = (
            db.query(Session)
            .filter(Session.user_id == user_id)
            .order_by(desc(Session.updated_at))
            .limit(SESSIONS_TO_SUMMARIZE)
            .all()
        )

        if not recent_sessions:
            print(f"  [ltm] no sessions found for user {user_id}")
            return

        # collect messages from those sessions
        conversation_history = ""
        for session in recent_sessions:
            messages = (
                db.query(Message)
                .filter(Message.session_id == session.id)
                .order_by(Message.created_at)
                .all()
            )
            if not messages:
                continue

            conversation_history += f"\n--- Session: {session.title} ---\n"
            for msg in messages:
                role     = "User" if msg.role == "user" else "Assistant"
                # truncate long assistant responses to save tokens
                content  = msg.content[:300] if msg.role == "assistant" else msg.content
                conversation_history += f"{role}: {content}\n"

        if not conversation_history.strip():
            print(f"  [ltm] no message content found")
            return

        # call LLM to summarize
        prompt = f"""Here are the user's recent conversations with a 
NVIDIA financial RAG system:

{conversation_history}

Summarize this user's research patterns and preferences:"""

        response = rag_clients.groq_client.chat.completions.create(
            model="meta-llama/llama-4-maverick-17b-128e-instruct",
            messages=[
                {"role": "system", "content": LTM_SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.3,
            max_completion_tokens=512,
        )

        memory_text = response.choices[0].message.content.strip()
        print(f"  [ltm] generated summary: {memory_text[:100]}...")

        # upsert into long_term_memory table
        existing_ltm = (
            db.query(LongTermMemory)
            .filter(LongTermMemory.user_id == user_id)
            .first()
        )

        if existing_ltm:
            existing_ltm.memory_text = memory_text
            db.add(existing_ltm)
        else:
            new_ltm = LongTermMemory(
                user_id     = user_id,
                memory_text = memory_text,
            )
            db.add(new_ltm)

        db.commit()
        print(f"  [ltm] LTM updated successfully for user {user_id}")

    except Exception as e:
        print(f"  [ltm] update failed: {e}")
        db.rollback()