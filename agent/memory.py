"""Session history persistence in Postgres."""
import uuid
import json
import psycopg2

from config.settings import settings


def create_session(title: str | None = None) -> str:
    conn = psycopg2.connect(settings.app_dsn)
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO sessions (id, title) VALUES (%s, %s) RETURNING id",
            (str(uuid.uuid4()), title),
        )
        session_id = cur.fetchone()[0]
    conn.commit()
    conn.close()
    return str(session_id)


def save_message(session_id: str, role: str, content: str, sources=None, blocked_by=None):
    conn = psycopg2.connect(settings.app_dsn)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO messages (session_id, role, content, sources, blocked_by)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session_id, role, content, json.dumps(sources) if sources else None, blocked_by),
        )
    conn.commit()
    conn.close()


def load_messages(session_id: str) -> list[dict]:
    conn = psycopg2.connect(settings.app_dsn)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT role, content, sources, blocked_by, created_at FROM messages WHERE session_id = %s ORDER BY created_at",
            (session_id,),
        )
        rows = cur.fetchall()
    conn.close()
    return [
        {"role": r[0], "content": r[1], "sources": r[2], "blocked_by": r[3], "created_at": r[4]}
        for r in rows
    ]
