import pytest

from app import config, db
from app.ledger.models import Base
from app.tms import client
from tests.fake_tms import FakeTms


@pytest.fixture
def env(tmp_path, monkeypatch):
    """A clean database and known settings for each test."""
    values = {
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        "TMS_BASE_URL": "http://tms.test",
        "TMS_API_KEY": "pilot-key",
        "EVAL_HOOKS_ENABLED": "true",
        "CONSOLE_PASSWORD": "test-password",
        "SESSION_SECRET": "test-session-secret",
        "CRON_SECRET": "test-cron-secret",
        "WEBHOOK_SECRET": "test-webhook-secret",
        "SECURE_COOKIES": "false",
        "CF_ACCOUNT_ID": "",
        "CF_API_TOKEN": "",
        "STOP_SEND_CONFIRMATION": "true",
        "SCHEDULER_ENABLED": "",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    config.get_settings.cache_clear()
    db.get_engine.cache_clear()
    Base.metadata.create_all(db.get_engine())
    yield monkeypatch
    db.get_engine().dispose()
    config.get_settings.cache_clear()
    db.get_engine.cache_clear()


@pytest.fixture
def tms(env):
    """The fake TMS, plugged in, with waiting made instant."""
    fake = FakeTms()
    env.setattr(client, "TRANSPORT", fake.transport())
    env.setattr(client, "SLEEP", lambda s: None)
    env.setenv("TMS_RATE_PER_MIN", "29")
    config.get_settings.cache_clear()
    # Most tests are not about the rate limit; test_tms.py turns the real one back on.
    from app.tms import limiter

    env.setattr(limiter, "_real_acquire", limiter.acquire, raising=False)
    env.setattr(limiter, "acquire", lambda *a, **k: None)
    return fake
