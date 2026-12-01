from app.core.database import normalize_database_url


def test_normalize_render_postgres_scheme():
    assert normalize_database_url("postgres://user:pass@host/db") == \
        "postgresql+psycopg://user:pass@host/db"


def test_normalize_postgresql_scheme():
    assert normalize_database_url("postgresql://user:pass@host/db") == \
        "postgresql+psycopg://user:pass@host/db"


def test_preserve_sqlite_url():
    assert normalize_database_url("sqlite:///./jandrishti.db") == \
        "sqlite:///./jandrishti.db"
