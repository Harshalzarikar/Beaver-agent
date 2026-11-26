import sqlite3
from contextlib import contextmanager
from typing import Optional
from src.config import settings
from src.utils.logger import get_logger

logger = get_logger(__name__)

try:
    import psycopg2
    from psycopg2.extras import DictCursor

    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False


class Database:
    def __init__(self):
        self.database_url = getattr(settings, "database_url", None)
        self.is_postgres = bool(
            self.database_url and self.database_url.startswith("postgres")
        )

        if self.is_postgres and not HAS_PSYCOPG2:
            logger.error("PostgreSQL URL provided but psycopg2 is not installed!")

        self.db_name = settings.db_name

    @contextmanager
    def _connect_pg(self):
        conn = psycopg2.connect(self.database_url)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def _connect_sqlite(self):
        """Open a SQLite connection and always close it."""
        is_uri = str(self.db_name).startswith("file:")
        conn = sqlite3.connect(self.db_name, check_same_thread=False, uri=is_uri)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _connect(self):
        """Connection context manager for the configured backend."""
        if self.is_postgres:
            return self._connect_pg()
        return self._connect_sqlite()

    def init_db(self):
        """Initialize all tables. Safe to call multiple times (idempotent)."""
        if self.is_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS processed_emails (
                            id SERIAL PRIMARY KEY,
                            thread_id TEXT,
                            user_id TEXT,
                            category TEXT,
                            company TEXT,
                            draft TEXT,
                            time_ms INTEGER DEFAULT 0,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                    """)
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS inbox_items (
                            id SERIAL PRIMARY KEY,
                            message_id TEXT UNIQUE,
                            sender TEXT,
                            subject TEXT,
                            body TEXT,
                            processed INTEGER DEFAULT 0,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                    """)
                    cur.execute("""
                        CREATE INDEX IF NOT EXISTS idx_processed_emails_user_id
                        ON processed_emails (user_id, created_at DESC)
                    """)
            logger.info("PostgreSQL Database initialized.")
        else:
            with self._connect_sqlite() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS processed_emails (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        thread_id TEXT,
                        user_id TEXT,
                        category TEXT,
                        company TEXT,
                        draft TEXT,
                        time_ms INTEGER DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                try:
                    conn.execute("ALTER TABLE processed_emails ADD COLUMN user_id TEXT")
                except Exception:
                    pass
                try:
                    conn.execute(
                        "ALTER TABLE processed_emails ADD COLUMN time_ms INTEGER DEFAULT 0"
                    )
                except Exception:
                    pass

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS inbox_items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        message_id TEXT UNIQUE,
                        sender TEXT,
                        subject TEXT,
                        body TEXT,
                        processed INTEGER DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_processed_emails_user_id
                    ON processed_emails (user_id, created_at DESC)
                """)
            logger.info("SQLite Database initialized.")

    def save_record(
        self,
        category: str,
        company: str,
        draft: str,
        thread_id: str = "default",
        user_id: Optional[str] = None,
        time_ms: int = 0,
    ):
        """Save a processed email record, optionally associated with a user."""
        if self.is_postgres:
            with self._connect_pg() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO processed_emails
                           (thread_id, user_id, category, company, draft, time_ms)
                           VALUES (%s, %s, %s, %s, %s, %s)""",
                        (thread_id, user_id, category, company, draft, time_ms),
                    )
        else:
            with self._connect_sqlite() as conn:
                conn.execute(
                    """INSERT INTO processed_emails
                       (thread_id, user_id, category, company, draft, time_ms)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (thread_id, user_id, category, company, draft, time_ms),
                )

    def save_inbox_item(self, message_id: str, sender: str, subject: str, body: str):
        """Persist a raw inbound message. Ignores duplicates."""
        try:
            if self.is_postgres:
                with self._connect_pg() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """INSERT INTO inbox_items (message_id, sender, subject, body)
                               VALUES (%s, %s, %s, %s)
                               ON CONFLICT (message_id) DO NOTHING""",
                            (message_id, sender, subject, body),
                        )
            else:
                with self._connect_sqlite() as conn:
                    conn.execute(
                        """INSERT OR IGNORE INTO inbox_items (message_id, sender, subject, body)
                           VALUES (?, ?, ?, ?)""",
                        (message_id, sender, subject, body),
                    )
        except Exception as e:
            logger.error(f"Failed to save inbox item {message_id}: {e}")

    def get_recent_records(
        self,
        limit: int = 20,
        user_id: Optional[str] = None,
    ) -> list[dict]:
        """Retrieve the most recent processed email records."""
        if self.is_postgres:
            with self._connect_pg() as conn:
                with conn.cursor(cursor_factory=DictCursor) as cur:
                    columns = "thread_id, user_id, category, company, draft, time_ms, created_at"
                    if user_id:
                        cur.execute(
                            f"""SELECT {columns}
                               FROM processed_emails
                               WHERE user_id = %s
                               ORDER BY created_at DESC
                               LIMIT %s""",
                            (user_id, limit),
                        )
                    else:
                        cur.execute(
                            f"""SELECT {columns}
                               FROM processed_emails
                               ORDER BY created_at DESC
                               LIMIT %s""",
                            (limit,),
                        )
                    return [dict(row) for row in cur.fetchall()]
        else:
            with self._connect_sqlite() as conn:
                conn.row_factory = sqlite3.Row
                columns = (
                    "thread_id, user_id, category, company, draft, time_ms, created_at"
                )
                if user_id:
                    cursor = conn.execute(
                        f"""SELECT {columns}
                           FROM processed_emails
                           WHERE user_id = ?
                           ORDER BY created_at DESC
                           LIMIT ?""",
                        (user_id, limit),
                    )
                else:
                    cursor = conn.execute(
                        f"""SELECT {columns}
                           FROM processed_emails
                           ORDER BY created_at DESC
                           LIMIT ?""",
                        (limit,),
                    )
                return [dict(row) for row in cursor.fetchall()]

    def get_usage_stats(self, user_id: Optional[str] = None) -> dict:
        """Returns usage stats for the current calendar month."""
        if self.is_postgres:
            with self._connect_pg() as conn:
                with conn.cursor(cursor_factory=DictCursor) as cur:
                    base_where = (
                        "WHERE TO_CHAR(created_at, 'YYYY-MM') "
                        "= TO_CHAR(CURRENT_DATE, 'YYYY-MM')"
                    )
                    pg_params: tuple[str, ...] = ()
                    if user_id:
                        base_where += " AND user_id = %s"
                        pg_params = (user_id,)

                    cur.execute(
                        f"""SELECT
                            COUNT(*) as total,
                            SUM(CASE WHEN category = 'Lead' THEN 1 ELSE 0 END) as leads,
                            SUM(CASE WHEN category = 'Complaint' THEN 1 ELSE 0 END) as complaints,
                            SUM(CASE WHEN category = 'Spam' THEN 1 ELSE 0 END) as spam,
                            AVG(time_ms) as avg_time_ms
                        FROM processed_emails {base_where}""",
                        pg_params,
                    )
                    row = cur.fetchone()
                    return {
                        "this_month": {
                            "total": row["total"] or 0,
                            "leads": row["leads"] or 0,
                            "complaints": row["complaints"] or 0,
                            "spam": row["spam"] or 0,
                            "avg_time_ms": int(row["avg_time_ms"] or 0),
                        }
                    }
        else:
            with self._connect_sqlite() as conn:
                conn.row_factory = sqlite3.Row
                base_where = (
                    "WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')"
                )
                sqlite_params: tuple[str, ...] = ()
                if user_id:
                    base_where += " AND user_id = ?"
                    sqlite_params = (user_id,)

                cursor = conn.execute(
                    f"""SELECT
                        COUNT(*) as total,
                        SUM(CASE WHEN category = 'Lead' THEN 1 ELSE 0 END) as leads,
                        SUM(CASE WHEN category = 'Complaint' THEN 1 ELSE 0 END) as complaints,
                        SUM(CASE WHEN category = 'Spam' THEN 1 ELSE 0 END) as spam,
                        AVG(time_ms) as avg_time_ms
                    FROM processed_emails {base_where}""",
                    sqlite_params,
                )
                row = cursor.fetchone()
                return {
                    "this_month": {
                        "total": row["total"] or 0,
                        "leads": row["leads"] or 0,
                        "complaints": row["complaints"] or 0,
                        "spam": row["spam"] or 0,
                        "avg_time_ms": int(row["avg_time_ms"] or 0),
                    }
                }


db = Database()
