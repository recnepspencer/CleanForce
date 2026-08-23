from __future__ import annotations

from backend_platform.authorization.policy.actors import (
    AccessActorContext,
    normalize_access_proof_keys,
)
from backend_platform.authorization.policy.facts.application import AccessApplicationFact
from backend_platform.authorization.policy.facts.authority import AuthorityFacts
from backend_platform.authorization.policy.facts.evidence import AccessEvidenceRecord
from backend_platform.authorization.policy.facts.history import HistoryFacts
from backend_platform.authorization.policy.facts.kinds import AccessFactKind
from backend_platform.authorization.policy.facts.relationships import RelationshipFacts
from backend_platform.authorization.policy.facts.snapshots import AccessFactSnapshot
from backend_platform.authorization.policy.resources import AccessResourceEnvelope
from backend_platform.authorization.policy.scope import CollectionScope


class AccessFactSet:
    resource_type: type[object] | None = None
    supported_fact_kinds: tuple[AccessFactKind, ...] = ()

    def build_resource_envelope(self, resource: object) -> AccessResourceEnvelope:
        raise NotImplementedError

    def authority(self, actor: AccessActorContext, resource: object) -> AuthorityFacts:
        proof_keys = normalize_access_proof_keys(tuple(getattr(actor, "proof_keys", ())))
        return AuthorityFacts(
            authenticated=True,
            proof_keys=proof_keys,
            evidence=tuple(AccessEvidenceRecord(kind="proof_key", value=key) for key in proof_keys),
        )

    def relationships(self, actor: AccessActorContext, resource: object) -> RelationshipFacts:
        return RelationshipFacts()

    def history(self, actor: AccessActorContext, resource: object) -> HistoryFacts:
        return HistoryFacts()

    def application_facts(
        self,
        actor: AccessActorContext,
        resource: object,
    ) -> tuple[AccessApplicationFact, ...]:
        return ()

    def collection_scope(
        self,
        actor: AccessActorContext,
        resource: object | None = None,
    ) -> CollectionScope:
        return CollectionScope.none()

    def snapshot(self, actor: AccessActorContext, resource: object) -> AccessFactSnapshot:
        if isinstance(actor, AccessActorContext):
            normalized_actor = actor
        else:
            normalized_actor = AccessActorContext.model_validate(
                {
                    "principal_id": actor.principal_id,
                    "actor_id": actor.actor_id,
                    "effective_subject_id": actor.effective_subject_id,
                    "authority_identity_id": actor.authority_identity_id,
                    "authority_scope_id": actor.authority_scope_id,
                    "proof_keys": tuple(getattr(actor, "proof_keys", ())),
                    "acting_mode": getattr(
                        getattr(actor, "acting_mode", None),
                        "value",
                        getattr(actor, "acting_mode", None),
                    ),
                    "is_impersonating": getattr(actor, "is_impersonating", False),
                    "auth_strength": getattr(actor, "auth_strength", None),
                    "purpose_of_use": getattr(actor, "purpose_of_use", None),
                    "delegation_chain": tuple(getattr(actor, "delegation_chain", ())),
                    "impersonation_chain": tuple(getattr(actor, "impersonation_chain", ())),
                }
            )
        envelope = self.build_resource_envelope(resource)
        return AccessFactSnapshot(
            actor=normalized_actor,
            resource=envelope,
            authority=self.authority(normalized_actor, resource),
            relationships=self.relationships(normalized_actor, resource),
            history=self.history(normalized_actor, resource),
            application_facts=self.application_facts(normalized_actor, resource),
            collection_scope=self.collection_scope(normalized_actor, resource),
        )


__all__ = ["AccessFactSet"]
