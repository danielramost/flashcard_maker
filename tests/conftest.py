import pytest

from flashcard_maker import store as store_lib


@pytest.fixture
def store():
    db = store_lib.Store(":memory:")
    db.migrate()
    yield db
    db.close()
