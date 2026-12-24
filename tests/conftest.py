import pytest

from database import db


@pytest.fixture
def app(tmp_path, monkeypatch):
    """The Flask app, backed by a throwaway database."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))

    # Imported only after DB_PATH is patched: importing app.py creates tables.
    from app import app as flask_app

    # The import-time setup runs once per session, so repeat it for each test.
    db.init_db()
    db.seed_db()
    flask_app.config.update(TESTING=True)
    return flask_app
