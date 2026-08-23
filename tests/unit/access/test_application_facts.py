from __future__ import annotations

from backend_platform.authorization.policy import (
    AccessActorContext,
    AccessApplicationFact,
    AccessFactKind,
    AccessFactSet,
    AccessResourceEnvelope,
    CollectionScope,
    predicate,
)
from backend_platform.authorization.policy.facts.evidence import AccessEvidenceRecord
from backend_platform.authorization.policy.facts.history import HistoryFacts
from backend_platform.authorization.policy.facts.relationships import RelationshipFacts
from backend_platform.authorization.runtime import AuthorizationResourceEnvelope
from backend_platform.contracts import StrictContract


class _Resource(StrictContract):
    key: str


class _ApplicationFacts(AccessFactSet):
    resource_type = _Resource
    supported_fact_kinds = (
        AccessFactKind.AUTHORITY,
        AccessFactKind.RELATIONSHIPS,
        AccessFactKind.HISTORY,
        AccessFactKind.COLLECTION_SCOPE,
        AccessFactKind.APPLICATION,
    )

    def build_resource_envelope(self, resource: object) -> AccessResourceEnvelope:
        assert isinstance(resource, _Resource)
        return AccessResourceEnvelope(
            app_slug="consumer",
            resource_type="example",
            resource_id=resource.key,
            scope_kind="consumer.review_queue",
            scope_id="scope-1",
        )

    def application_facts(
        self,
        _actor: AccessActorContext,
        _resource: object,
    ) -> tuple[AccessApplicationFact, ...]:
        return (
            AccessApplicationFact(
                key="consumer.access_level",
                value="reviewer",
                evidence=(AccessEvidenceRecord(kind="consumer", value="policy-1"),),
            ),
        )

    def relationships(
        self,
        _actor: AccessActorContext,
        _resource: object,
    ) -> RelationshipFacts:
        return RelationshipFacts(
            truth_keys=("consumer_member",),
            evidence=(AccessEvidenceRecord(kind="consumer", value="membership-1"),),
        )

    def history(self, _actor: AccessActorContext, _resource: object) -> HistoryFacts:
        return HistoryFacts(
            truth_keys=("resource_current",),
            evidence=(AccessEvidenceRecord(kind="consumer", value="revision-1"),),
        )

    def collection_scope(
        self,
        _actor: AccessActorContext,
        _resource: object | None = None,
    ) -> CollectionScope:
        return CollectionScope.owned("user-1")


def _actor() -> AccessActorContext:
    return AccessActorContext(
        principal_id="user-1",
        actor_id="user-1",
        effective_subject_id="user-1",
        authority_identity_id="identity-1",
        authority_scope_id="scope-1",
    )


def test_consumer_fact_keeps_evidence_authority_and_evaluates() -> None:
    snapshot = _ApplicationFacts().snapshot(_actor(), _Resource(key="resource-1"))
    fact = snapshot.application_fact("consumer.access_level")

    assert fact is not None
    assert fact.value == "reviewer"
    assert fact.evidence[0].value == "policy-1"
    assert snapshot.authority.authenticated is True
    assert snapshot.relationships.has("consumer_member")
    assert snapshot.relationships.evidence[0].value == "membership-1"
    assert snapshot.history.has("resource_current")
    assert snapshot.history.evidence[0].value == "revision-1"
    assert snapshot.collection_scope == CollectionScope.owned("user-1")

    condition = predicate(
        key="consumer_reviewer",
        evaluator=lambda facts: facts.application_fact("consumer.access_level") is not None,
        required_fact_kinds=(AccessFactKind.APPLICATION,),
    )

    assert condition.evaluate(snapshot).matched is True


def test_scope_kind_is_open_and_consumer_owned() -> None:
    scope_kind = "consumer.review_queue"
    access_envelope = AccessResourceEnvelope(
        app_slug="consumer",
        resource_type="example",
        resource_id="resource-1",
        scope_kind=scope_kind,
        scope_id="queue-1",
    )
    authorization_envelope = AuthorizationResourceEnvelope(
        app_slug="consumer",
        resource_type="example",
        resource_id="resource-1",
        scope_kind=scope_kind,
        scope_id="queue-1",
    )

    assert access_envelope.scope_kind == scope_kind
    assert authorization_envelope.scope_kind == scope_kind
