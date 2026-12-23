"""Vector search in PostgreSQL, for a shared index that outlives one process."""

from __future__ import annotations

import re

import psycopg
from pgvector.psycopg import register_vector
from psycopg import sql

from .embed import Matrix


class PgVectorStore:
    """Each index gets its own table, named after its embedder, because dimensions differ."""

    def __init__(self, dsn: str, index: str) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", index):
            raise ValueError("index must be lowercase letters, digits and underscores")
        self.table = sql.Identifier(f"control_vectors_{index}")
        self.connection = psycopg.connect(dsn, autocommit=True)
        self.connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(self.connection)

    def add(self, vectors: Matrix) -> None:
        """Replace the index in one transaction, so readers never see half of it."""
        size = sql.Literal(int(vectors.shape[1]))
        with self.connection.transaction(), self.connection.cursor() as cursor:
            cursor.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(self.table))
            cursor.execute(
                sql.SQL("CREATE TABLE {} (id integer PRIMARY KEY, v vector({}))").format(
                    self.table, size
                )
            )
            cursor.executemany(
                sql.SQL("INSERT INTO {} VALUES (%s, %s)").format(self.table),
                list(enumerate(vectors)),
            )

    def search(self, vector: Matrix, k: int) -> list[tuple[int, float]]:
        rows = self.connection.execute(
            sql.SQL("SELECT id, 1 - (v <=> %s) FROM {} ORDER BY v <=> %s, id LIMIT %s").format(
                self.table
            ),
            (vector, vector, k),
        ).fetchall()
        return [(int(i), float(s)) for i, s in rows]
