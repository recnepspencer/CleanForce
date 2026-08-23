from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import asdict, is_dataclass
from typing import cast
from uuid import UUID

from django import db
from django.db import transaction
from django.db.backends.utils import CursorWrapper
from pydantic import BaseModel

from backend_platform.application.semantics import semantic_configuration_digest
from backend_platform.persistence.contracts import (
    ConcurrencyClaim,
    ConcurrencyConflict,
    ConcurrencyRevisionSource,
    IdempotencyClaim,
    IdempotencyKeyConflict,
    IdempotencyLookup,
)
from backend_platform.persistence.decoding import decode_stored_contract


class DjangoTransactionManager:
    """Production transaction mechanism for compiled Django deployments."""

    def run(self, action: Callable[[], object]) -> object:
        with transaction.atomic():
            return action()


class ConcurrencyInitializationConflict(RuntimeError):
    pass


class DjangoConcurrencyManager:
    """Cross-process optimistic and serialized guards backed by PostgreSQL."""

    def __init__(
        self,
        table: str = "backend_platform_concurrency",
        revision_source: ConcurrencyRevisionSource | None = None,
    ) -> None:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) is None:
            raise ValueError("concurrency table must be an unqualified SQL identifier")
        self._table = table
        self._revision_source = revision_source

    def initialize(self, authority_scope_id: str, coordinate_id: str, key: object) -> int:
        """Seed/backfill from authority truth, never from a caller token."""

        if self._revision_source is None:
            raise ConcurrencyInitializationConflict(
                "concurrency initialization requires an authority revision source"
            )
        revision = self._revision_source.current_revision(authority_scope_id, coordinate_id, key)
        if revision is None:
            raise ConcurrencyInitializationConflict(
                "the authority has no revision for this concurrency coordinate"
            )
        canonical_key = _canonical_key(key)
        key_digest = _key_digest(canonical_key)
        table = db.connection.ops.quote_name(self._table)
        with db.connection.cursor() as cursor:
            cursor.execute(
                f"insert into {table}(authority_scope_id, operation_id, resource_key, "
                "resource_key_digest, current_revision) values (%s, %s, %s, %s, %s) "
                "on conflict(authority_scope_id, operation_id, resource_key_digest) do nothing",
                [authority_scope_id, coordinate_id, canonical_key, key_digest, revision],
            )
            cursor.execute(
                f"select resource_key, current_revision from {table} "
                "where authority_scope_id = %s and operation_id = %s and resource_key_digest = %s",
                [authority_scope_id, coordinate_id, key_digest],
            )
            row = cursor.fetchone()
        if row is None or row[0] != canonical_key or row[1] != revision:
            raise ConcurrencyInitializationConflict(
                "sidecar revision disagrees with authority revision truth"
            )
        return revision

    def run(
        self,
        claim: ConcurrencyClaim,
        action: Callable[[], object],
    ) -> object:
        canonical_key = _canonical_key(claim.key)
        key_digest = _key_digest(canonical_key)
        if claim.posture == "serialized":
            with db.connection.cursor() as cursor:
                cursor.execute(
                    "select pg_advisory_xact_lock(hashtextextended(%s, 0))",
                    [f"{claim.authority_scope_id}:{claim.coordinate_id}:{key_digest}"],
                )
            return action()
        if claim.posture != "optimistic" or not isinstance(claim.token, int):
            raise ConcurrencyConflict("optimistic concurrency requires an integer revision")
        table = db.connection.ops.quote_name(self._table)
        with db.connection.cursor() as cursor:
            advanced = _advance_revision(
                cursor,
                table,
                claim,
                key_digest,
            )
        if (
            advanced is None
            and self._revision_source is not None
            and not _revision_exists(
                table,
                claim.authority_scope_id,
                claim.coordinate_id,
                key_digest,
            )
        ):
            self.initialize(claim.authority_scope_id, claim.coordinate_id, claim.key)
            with db.connection.cursor() as cursor:
                advanced = _advance_revision(
                    cursor,
                    table,
                    claim,
                    key_digest,
                )
        if advanced is None:
            raise ConcurrencyConflict("stale concurrency token")
        return action()

    def semantic_configuration(self) -> tuple[tuple[str, object], ...]:
        source = self._revision_source
        if source is None:
            return (("table", self._table), ("revision_source", None))
        source_type = f"{type(source).__module__}.{type(source).__qualname__}"
        source_configuration = semantic_configuration_digest(source.semantic_configuration())
        return (
            ("table", self._table),
            ("revision_source", (source_type, source_configuration)),
        )


class DjangoIdempotencyManager:
    """Durable replay records written inside the mutation transaction.

    This adapter never creates its table. Schema authority remains in a normal
    incremental migration; tests may bind it to a temporary table with the same
    contract.
    """

    def __init__(self, table: str = "backend_platform_idempotency") -> None:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) is None:
            raise ValueError("idempotency table must be an unqualified SQL identifier")
        self._table = table

    def run(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        action: Callable[[], object],
    ) -> object:
        """Serialize one authority-scoped key for the whole mutation transaction."""

        lock_identity = ":".join(
            (
                operation_id,
                claim.authority_scope_id,
                claim.subject_id,
                claim.authority_fingerprint,
                _key_digest(_canonical_key(key)),
            )
        )
        with db.connection.cursor() as cursor:
            cursor.execute(
                "select pg_advisory_xact_lock(hashtextextended(%s, 0))",
                [lock_identity],
            )
        return action()

    def lookup(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        replay_contract: type[object],
    ) -> IdempotencyLookup:
        canonical_key = _canonical_key(key)
        key_digest = _key_digest(canonical_key)
        with db.connection.cursor() as cursor:
            cursor.execute(
                f"select request_key, authority_scope_id, subject_id, authority_fingerprint, "
                "request_fingerprint, response "
                f"from {db.connection.ops.quote_name(self._table)} "
                "where operation_id = %s and authority_scope_id = %s and subject_id = %s "
                "and authority_fingerprint = %s and request_key_digest = %s",
                [
                    operation_id,
                    claim.authority_scope_id,
                    claim.subject_id,
                    claim.authority_fingerprint,
                    key_digest,
                ],
            )
            row = cursor.fetchone()
        if row is None:
            return IdempotencyLookup()
        if row[0] != canonical_key or row[4] != claim.request_fingerprint:
            raise IdempotencyKeyConflict(
                f"{operation_id}:{canonical_key} belongs to another request claim"
            )
        return IdempotencyLookup(_restore(replay_contract, row[5]), True)

    def record(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        value: object,
    ) -> None:
        canonical_key = _canonical_key(key)
        key_digest = _key_digest(canonical_key)
        with db.connection.cursor() as cursor:
            cursor.execute(
                f"insert into {db.connection.ops.quote_name(self._table)}"
                "(operation_id, request_key, request_key_digest, authority_scope_id, subject_id, "
                "authority_fingerprint, "
                "request_fingerprint, response, created_at) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP) "
                "on conflict(operation_id, authority_scope_id, subject_id, authority_fingerprint, "
                "request_key_digest) "
                "do nothing returning operation_id",
                [
                    operation_id,
                    canonical_key,
                    key_digest,
                    claim.authority_scope_id,
                    claim.subject_id,
                    claim.authority_fingerprint,
                    claim.request_fingerprint,
                    json.dumps(_plain(value)),
                ],
            )
            inserted = cursor.fetchone()
        if inserted is None:
            raise IdempotencyKeyConflict(f"{operation_id}:{canonical_key}")

    def semantic_configuration(self) -> tuple[tuple[str, object], ...]:
        return (("table", self._table),)


def _canonical_key(value: object) -> str:
    try:
        return json.dumps(_plain(value), sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as error:
        raise TypeError("idempotency keys must be JSON values") from error


def _key_digest(canonical_key: str) -> str:
    return hashlib.sha256(canonical_key.encode()).hexdigest()


def _advance_revision(
    cursor: CursorWrapper,
    table: str,
    claim: ConcurrencyClaim,
    key_digest: str,
) -> tuple[object, ...] | None:
    cursor.execute(
        f"update {table} set current_revision = current_revision + 1 "
        "where authority_scope_id = %s and operation_id = %s and resource_key_digest = %s "
        "and current_revision = %s "
        "returning current_revision",
        [claim.authority_scope_id, claim.coordinate_id, key_digest, cast(int, claim.token)],
    )
    return cursor.fetchone()


def _revision_exists(
    table: str, authority_scope_id: str, coordinate_id: str, key_digest: str
) -> bool:
    with db.connection.cursor() as cursor:
        cursor.execute(
            f"select 1 from {table} "
            "where authority_scope_id = %s and operation_id = %s and resource_key_digest = %s",
            [authority_scope_id, coordinate_id, key_digest],
        )
        return cursor.fetchone() is not None


def _plain(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return _plain(dump(mode="json"))
    if is_dataclass(value) and not isinstance(value, type):
        return _plain(asdict(value))
    if isinstance(value, Mapping):
        mapping = cast(Mapping[object, object], value)
        return {str(key): _plain(item) for key, item in mapping.items()}
    if isinstance(value, (list, tuple)):
        sequence = cast(list[object] | tuple[object, ...], value)
        return [_plain(item) for item in sequence]
    json.dumps(value)
    return value


def _restore(contract: type[object], value: object) -> object:
    if isinstance(value, str):
        value = json.loads(value)
    json_validator = getattr(contract, "model_validate_json", None)
    if callable(json_validator):
        return decode_stored_contract(cast(type[BaseModel], contract), value)
    if is_dataclass(contract) and isinstance(value, dict):
        return contract(**cast(dict[str, object], value))
    if isinstance(value, contract):
        return value
    return cast(Callable[[object], object], contract)(value)


__all__ = [
    "ConcurrencyConflict",
    "ConcurrencyInitializationConflict",
    "DjangoConcurrencyManager",
    "DjangoIdempotencyManager",
    "DjangoTransactionManager",
]
