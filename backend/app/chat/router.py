from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import asc
from uuid import UUID
from app.ltm.injector import get_ltm_context
from app.ltm.updater import update_ltm

from app.database import get_db, SessionLocal
from app.models import Session, Message, User
from app.dependencies import get_current_user
from app.chat.schemas import MessageCreateRequest, MessageResponse
import app.rag_clients as rag_clients
from app.rag.intent import classify_intent
from app.rag.stm import (
    get_recent_messages,
    append_to_stm,
    build_contextualized_query,
    is_standalone_query,
)
from app.rag.conversational import answer_conversationally

router = APIRouter(prefix="/chat", tags=["chat"])


def _verify_session_ownership(
    db: DBSession,
    session_id: UUID,
    user_id: UUID,
) -> Session:
    session = (
        db.query(Session)
        .filter(Session.id == session_id, Session.user_id == user_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def _generate_title_from_message(content: str, max_words: int = 6) -> str:
    words = content.strip().split()
    title = " ".join(words[:max_words])
    if len(words) > max_words:
        title += "..."
    return title or "New Chat"


@router.get("/{session_id}/messages", response_model=list[MessageResponse])
def get_messages(
    session_id: UUID,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all messages for a session — also repopulates Redis cache."""
    _verify_session_ownership(db, session_id, current_user.id)

    messages = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(asc(Message.created_at))
        .all()
    )
    return messages


@router.post("/{session_id}/messages", response_model=MessageResponse, status_code=201)
def send_message(
    session_id: UUID,
    payload: MessageCreateRequest,
    background_tasks: BackgroundTasks,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = _verify_session_ownership(db, session_id, current_user.id)

    # ── auto-title from first message ─────────────────────────────────────────
    existing_count = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .count()
    )
    if existing_count == 0:
        session.title = _generate_title_from_message(payload.content)
        db.add(session)

    # ── save user message to Postgres ─────────────────────────────────────────
    user_message = Message(
        session_id = session_id,
        role       = "user",
        content    = payload.content,
    )
    db.add(user_message)
    db.commit()

    # ── fetch STM from Redis (falls back to Postgres on miss) ─────────────────
    recent_messages = get_recent_messages(str(session_id), db)
    # exclude the message we just saved
    recent_messages = [m for m in recent_messages if m["content"] != payload.content]

    # ── fetch LTM for personalization ─────────────────────────────────────────
    ltm_context = get_ltm_context(str(current_user.id), db)
    if ltm_context:
        print(f"  [ltm] injecting user profile into context")

    # ── intent classification ─────────────────────────────────────────────────
    intent = classify_intent(
        rag_clients.groq_client,
        payload.content,
        recent_messages,
    )
    print(f"  [intent] → {intent}")

    # ── route based on intent ─────────────────────────────────────────────────
    if intent == "conversational":
        answer = answer_conversationally(
            rag_clients.groq_client,
            payload.content,
            recent_messages,
            ltm_context,
        )
        assistant_message = Message(
            session_id = session_id,
            role       = "assistant",
            content    = answer,
            query_type = "conversational",
        )

    else:
        # ── standalone check ──────────────────────────────────────────────────
        standalone = is_standalone_query(
            rag_clients.groq_client,
            payload.content,
            recent_messages,
        )

        if standalone:
            query_for_rag = payload.content
            print("  [stm] standalone query — using raw message only")
        else:
            query_for_rag = build_contextualized_query(
                payload.content,
                recent_messages,
            )
            print("  [stm] follow-up query — injecting STM context")

        # release the DB connection while the long RAG pipeline runs;
        # Neon drops idle connections, and pool_pre_ping gives us a fresh one when saving
        db.commit()

        # ── invoke RAG pipeline ───────────────────────────────────────────────
        result = rag_clients.rag_graph.invoke({
            "query":            query_for_rag,
            "ltm_context":      ltm_context,
            "query_type":       "",
            "years_needed":     [],
            "hyde_query":       "",
            "retrieved_chunks": [],
            "reranked_chunks":  [],
            "pdf_link":         "",
            "answer":           "",
            # "sources":          [],
        })

        assistant_message = Message(
            session_id       = session_id,
            role             = "assistant",
            content          = result["answer"],
            pdf_link         = result.get("pdf_link"),
            # sources          = result.get("sources"),
            retrieved_chunks = result.get("retrieved_chunks"),
            reranked_chunks  = result.get("reranked_chunks"),
            query_type       = result.get("query_type"),
            years_needed     = result.get("years_needed"),
            hyde_query       = result.get("hyde_query"),
        )

    # ── save assistant message to Postgres ────────────────────────────────────
    db.add(assistant_message)
    db.flush()                    # ← add this — assigns id before commit
    db.commit()
    db.refresh(assistant_message) # ← now id and created_at are populated

    # ── update Redis STM with new exchange ────────────────────────────────────
    append_to_stm(
        str(session_id),
        payload.content,
        assistant_message.content,
    )

    # ── trigger LTM update in background every 10th message ──────────────────
    total_messages = existing_count + 2
    if total_messages % 10 == 0:
        print(f"  [ltm] triggering background LTM update at message {total_messages}")
        def ltm_task():
            bg_db = SessionLocal()
            try:
                update_ltm(str(current_user.id), bg_db)
            finally:
                bg_db.close()
        background_tasks.add_task(ltm_task)

    return assistant_message