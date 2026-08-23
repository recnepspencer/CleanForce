from __future__ import annotations

from backend_platform.authorization.runtime.projections import AuthorizationRelationshipProjection

AUTHORIZATION_SUBJECT_AUTHORITY_IDENTITY = "authority_identity"
AUTHORIZATION_OBJECT_AUTHORITY_SCOPE = "authority_scope"


def build_relationship_projection(
    *,
    subject_type: str,
    subject_id: str,
    relation: str,
    object_type: str,
    object_id: str,
    authority_scope_id: str | None = None,
    origin_assignment_id: str | None = None,
    origin_kind: str | None = None,
    metadata: dict[str, object] | None = None,
) -> AuthorizationRelationshipProjection:
    return AuthorizationRelationshipProjection(
        subject_type=subject_type,
        subject_id=subject_id,
        relation=relation,
        object_type=object_type,
        object_id=object_id,
        authority_scope_id=authority_scope_id,
        origin_assignment_id=origin_assignment_id,
        origin_kind=origin_kind,
        metadata=metadata or {},
    )


def build_resource_membership_relationship(
    *,
    subject_id: str,
    object_type: str,
    object_id: str,
    authority_scope_id: str,
    role: str | None = None,
    origin_assignment_id: str | None = None,
    origin_kind: str | None = None,
    metadata: dict[str, object] | None = None,
) -> AuthorizationRelationshipProjection:
    relationship_metadata = dict(metadata or {})
    if role is not None:
        relationship_metadata["role"] = role
    return build_relationship_projection(
        subject_type=AUTHORIZATION_SUBJECT_AUTHORITY_IDENTITY,
        subject_id=subject_id,
        relation="member",
        object_type=object_type,
        object_id=object_id,
        authority_scope_id=authority_scope_id,
        origin_assignment_id=origin_assignment_id,
        origin_kind=origin_kind,
        metadata=relationship_metadata,
    )


def build_resource_owner_relationship(
    *,
    subject_id: str,
    object_type: str,
    object_id: str,
    authority_scope_id: str,
    origin_assignment_id: str | None = None,
    origin_kind: str | None = None,
    metadata: dict[str, object] | None = None,
) -> AuthorizationRelationshipProjection:
    return build_relationship_projection(
        subject_type=AUTHORIZATION_SUBJECT_AUTHORITY_IDENTITY,
        subject_id=subject_id,
        relation="owner",
        object_type=object_type,
        object_id=object_id,
        authority_scope_id=authority_scope_id,
        origin_assignment_id=origin_assignment_id,
        origin_kind=origin_kind,
        metadata=metadata,
    )


def build_resource_link_relationship(
    *,
    subject_type: str,
    subject_id: str,
    relation: str,
    object_type: str,
    object_id: str,
    authority_scope_id: str,
    origin_assignment_id: str | None = None,
    origin_kind: str | None = None,
    metadata: dict[str, object] | None = None,
) -> AuthorizationRelationshipProjection:
    return build_relationship_projection(
        subject_type=subject_type,
        subject_id=subject_id,
        relation=relation,
        object_type=object_type,
        object_id=object_id,
        authority_scope_id=authority_scope_id,
        origin_assignment_id=origin_assignment_id,
        origin_kind=origin_kind,
        metadata=metadata,
    )
