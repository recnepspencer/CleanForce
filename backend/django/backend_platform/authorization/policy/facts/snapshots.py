from __future__ import annotations

from pydantic import Field

from backend_platform.authorization.policy.actors import AccessActorContext
from backend_platform.authorization.policy.facts.application import AccessApplicationFact
from backend_platform.authorization.policy.facts.authority import AuthorityFacts
from backend_platform.authorization.policy.facts.history import HistoryFacts
from backend_platform.authorization.policy.facts.relationships import RelationshipFacts
from backend_platform.authorization.policy.resources import AccessResourceEnvelope
from backend_platform.authorization.policy.scope import CollectionScope
from backend_platform.contracts import StrictContract


class AccessFactSnapshot(StrictContract):
    actor: AccessActorContext
    resource: AccessResourceEnvelope
    authority: AuthorityFacts = Field(default_factory=AuthorityFacts)
    relationships: RelationshipFacts = Field(default_factory=RelationshipFacts)
    history: HistoryFacts = Field(default_factory=HistoryFacts)
    application_facts: tuple[AccessApplicationFact, ...] = ()
    collection_scope: CollectionScope = Field(default_factory=CollectionScope.none)

    def application_fact(self, key: str) -> AccessApplicationFact | None:
        return next((fact for fact in self.application_facts if fact.key == key), None)


__all__ = ["AccessFactSnapshot"]
