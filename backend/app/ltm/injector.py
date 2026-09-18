from sqlalchemy.orm import Session as DBSession
from app.models import LongTermMemory


def get_ltm_context(user_id: str, db: DBSession) -> str:
    """
    Fetch user's LTM from Postgres and format for prompt injection.
    Returns empty string if no LTM exists yet.
    """
    try:
        ltm = (
            db.query(LongTermMemory)
            .filter(LongTermMemory.user_id == user_id)
            .first()
        )

        if not ltm or not ltm.memory_text:
            return ""

        return f"""[User Research Profile - use this to personalize your response]
{ltm.memory_text}
[End of User Profile]"""

    except Exception as e:
        print(f"  [ltm] fetch failed: {e}")
        return ""