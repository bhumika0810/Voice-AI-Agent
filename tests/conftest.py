"""Tests use the offline fake model and their own databases, so they never touch demo data or spend API calls."""
import os

os.environ.update(LLM_PROVIDER="fake", EMBEDDINGS="fake", LANGSMITH_TRACING="false", FAULT_LLM_TIMEOUT="false", APP_PASSWORD="",
                  PG_DSN="postgresql://repair:repair@localhost:5433/repair_test", MONGO_DB="repair_test")

import pytest

from app import seed


@pytest.fixture
def day():
    """A freshly seeded day."""
    seed.reset()
