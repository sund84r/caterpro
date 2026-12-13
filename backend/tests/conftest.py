from datetime import datetime

import app.main as main_module
import pytest
from app.main import create_app as _create_app
from fastapi.testclient import TestClient

FROZEN = datetime(2026, 12, 13, 9, 0)


def _testing_app(*args, **kwargs):
    kwargs.setdefault("testing", True)
    return _create_app(*args, **kwargs)


main_module.create_app = _testing_app


@pytest.fixture
def client(tmp_path):
    url = "sqlite:///" + (tmp_path / "caterpro.db").as_posix()
    application = main_module.create_app(database_url=url)
    application.state.clock.freeze(FROZEN)
    with TestClient(application) as test_client:
        yield test_client
