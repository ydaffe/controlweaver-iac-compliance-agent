"""Needs a PostgreSQL with pgvector: set COPILOT_TEST_DSN. CI provides one."""

import os

import pytest

from compliance_copilot.catalog import load_catalog
from compliance_copilot.retrieval.retriever import Mode, Retriever

DSN = os.environ.get("COPILOT_TEST_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="COPILOT_TEST_DSN is not set")


def test_postgres_and_memory_agree():
    from compliance_copilot.retrieval.pgvector import PgVectorStore

    memory = Retriever(load_catalog(), mode=Mode.VECTOR)
    postgres = Retriever(
        load_catalog(),
        mode=Mode.VECTOR,
        embedder=memory.embedder,
        store=PgVectorStore(DSN, "test"),
    )
    for query in ("encrypt stored data", "review audit logs"):
        expected = {i for i, _ in memory.rank(query)[:5]}
        assert {i for i, _ in postgres.rank(query)[:5]} == expected


def test_index_names_are_validated():
    from compliance_copilot.retrieval.pgvector import PgVectorStore

    with pytest.raises(ValueError, match="index"):
        PgVectorStore(DSN, 'x"; DROP TABLE users; --')
