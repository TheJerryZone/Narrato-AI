import psycopg

from tests.conftest import DATABASE_SYNC_URL


def test_database_connectivity_and_vector_extension() -> None:
    with psycopg.connect(DATABASE_SYNC_URL) as connection:
        assert connection.execute("SELECT 1").fetchone() == (1,)
        extensions = connection.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()

    assert extensions == ("vector",)
