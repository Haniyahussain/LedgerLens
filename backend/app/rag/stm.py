import json
import os
import redis
from app.rag_clients import GROQ_MODEL
from sqlalchemy.orm import Session as DBSession
from app.models import Message
from sqlalchemy import asc

STM_WINDOW = 6        # last 6 messages (3 exchanges)
STM_TTL    = 60 * 60 * 2   # 2 hours in seconds

# ── Redis client ──────────────────────────────────────────────────────────────

redis_client = redis.from_url(
    os.environ.get("REDIS_URL", "redis://localhost:6379"),
    decode_responses=True,   # return strings not bytes
)


def _stm_key(session_id: str) -> str:
    """Redis key for a session's STM."""
    return f"stm:{session_id}"


# ── read STM ──────────────────────────────────────────────────────────────────

def get_recent_messages(
    session_id: str,
    db: DBSession,
) -> list[dict]:
    """
    Fetch recent messages for STM context.
    1. Try Redis first (fast)
    2. Fall back to Postgres if Redis empty/expired
    3. Repopulate Redis from Postgres on cache miss
    """
    key = _stm_key(session_id)

    # ── try Redis first ───────────────────────────────────────────────────────
    try:
        cached = redis_client.get(key)
        if cached:
            messages = json.loads(cached)
            print(f"  [stm] cache hit — {len(messages)} messages from Redis")
            return messages
    except Exception as e:
        print(f"  [stm] Redis read failed: {e} — falling back to Postgres")

    # ── cache miss — fetch from Postgres ─────────────────────────────────────
    print(f"  [stm] cache miss — fetching from Postgres")
    messages = _fetch_from_postgres(session_id, db)

    # repopulate Redis
    _write_to_redis(key, messages)

    return messages


def _fetch_from_postgres(session_id: str, db: DBSession) -> list[dict]:
    """Fetch last STM_WINDOW messages from Postgres."""
    rows = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(asc(Message.created_at))
        .all()
    )
    # take last STM_WINDOW messages
    rows = rows[-STM_WINDOW:]
    return [{"role": m.role, "content": m.content} for m in rows]


def _write_to_redis(key: str, messages: list[dict]):
    """Write messages to Redis with TTL."""
    try:
        redis_client.setex(
            key,
            STM_TTL,
            json.dumps(messages),
        )
        print(f"  [stm] wrote {len(messages)} messages to Redis")
    except Exception as e:
        print(f"  [stm] Redis write failed: {e}")


# ── update STM after new messages ─────────────────────────────────────────────

def append_to_stm(
    session_id: str,
    user_message: str,
    assistant_message: str,
):
    """
    Append new user + assistant message pair to Redis STM.
    Keeps only last STM_WINDOW messages.
    Called after every successful RAG or conversational response.
    """
    key = _stm_key(session_id)

    try:
        cached = redis_client.get(key)
        messages = json.loads(cached) if cached else []
    except Exception:
        messages = []

    # append new pair
    messages.append({"role": "user",      "content": user_message})
    messages.append({"role": "assistant", "content": assistant_message})

    # keep only last STM_WINDOW messages
    messages = messages[-STM_WINDOW:]

    _write_to_redis(key, messages)


# ── delete STM on session delete ──────────────────────────────────────────────

def delete_stm(session_id: str):
    """Delete Redis STM when session is deleted."""
    try:
        redis_client.delete(_stm_key(session_id))
        print(f"  [stm] deleted Redis key for session {session_id}")
    except Exception as e:
        print(f"  [stm] Redis delete failed: {e}")


# ── query building ────────────────────────────────────────────────────────────

def is_standalone_query(
    groq_client,
    new_message: str,
    recent_messages: list[dict],
) -> bool:
    """
    Use LLM to decide if query references previous conversation
    or is completely self-contained.
    """
    if not recent_messages:
        return True

    history = ""
    for msg in recent_messages[-4:]:
        role     = "User" if msg["role"] == "user" else "Assistant"
        history += f"{role}: {msg['content']}\n"

    prompt = f"""You are a query analyzer. Given a conversation history and a new question, decide if the new question is STANDALONE or FOLLOWUP.

STANDALONE: the question is completely self-contained and does not reference or depend on anything from the previous conversation. It could be asked without any prior context.

FOLLOWUP: the question references, depends on, or continues from something in the previous conversation (uses pronouns like "that/it/this", asks to clarify/simplify a previous answer, or builds on previous context).

Conversation history:
{history}

New question: {new_message}

Reply with ONLY one word: STANDALONE or FOLLOWUP"""

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_completion_tokens=5,
        )
        result = response.choices[0].message.content.strip().upper()
        is_standalone = result == "STANDALONE"
        print(f"  [stm] query type: {result}")
        return is_standalone
    except Exception as e:
        print(f"  [stm] standalone check failed: {e} — defaulting to standalone")
        return True


def build_stm_context(recent_messages: list[dict]) -> str:
    """Build conversation history string from recent messages."""
    if not recent_messages:
        return ""
    lines = []
    for msg in recent_messages:
        role = "User" if msg["role"] == "user" else "Assistant"
        lines.append(f"{role}: {msg['content']}")
    return "\n".join(lines)


def build_contextualized_query(
    new_message: str,
    recent_messages: list[dict],
) -> str:
    """Combine STM history with new message into enriched query."""
    history = build_stm_context(recent_messages)
    if not history:
        return new_message
    return f"""Previous conversation:
{history}

Current question: {new_message}"""