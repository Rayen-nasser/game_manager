import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from api.config import get_settings


def get_connection():
    settings = get_settings()
    return psycopg2.connect(settings.postgres_dsn, cursor_factory=RealDictCursor)


@contextmanager
def get_cursor():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
