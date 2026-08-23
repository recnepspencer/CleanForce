from __future__ import annotations

from collections.abc import Iterable

from backend_platform.attachments.artifacts.contracts import (
    AttachmentArtifactOwnerApp,
    AttachmentArtifactOwnerEntity,
    AttachmentArtifactOwnerRef,
)
from backend_platform.attachments.conversion.contracts import (
    AttachmentArtifactOwnerInventoryReader,
    AttachmentArtifactSourceDescriptorReader,
    AttachmentArtifactSourceReader,
    AttachmentSourceDescriptor,
    AttachmentSourceMaterial,
)

_source_readers: dict[
    tuple[AttachmentArtifactOwnerApp, AttachmentArtifactOwnerEntity],
    AttachmentArtifactSourceReader,
] = {}
_source_descriptor_readers: dict[
    tuple[AttachmentArtifactOwnerApp, AttachmentArtifactOwnerEntity],
    AttachmentArtifactSourceDescriptorReader,
] = {}
_owner_inventory_readers: dict[
    tuple[AttachmentArtifactOwnerApp, AttachmentArtifactOwnerEntity],
    AttachmentArtifactOwnerInventoryReader,
] = {}


def register_source_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactSourceReader,
) -> None:
    _source_readers[(owner_app, owner_entity)] = reader


def register_source_descriptor_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactSourceDescriptorReader,
) -> None:
    _source_descriptor_readers[(owner_app, owner_entity)] = reader


def register_owner_inventory_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactOwnerInventoryReader,
) -> None:
    _owner_inventory_readers[(owner_app, owner_entity)] = reader


def clear_source_readers() -> None:
    _source_readers.clear()
    _source_descriptor_readers.clear()
    _owner_inventory_readers.clear()


def read_attachment_source_descriptor(
    owner: AttachmentArtifactOwnerRef,
) -> AttachmentSourceDescriptor:
    reader = _source_descriptor_readers.get((owner.owner_app, owner.owner_entity))
    if reader is None:
        raise RuntimeError(
            f"No attachment source descriptor reader registered for {(owner.owner_app.value, owner.owner_entity.value)!r}"
        )
    return reader(owner)


def read_attachment_source(owner: AttachmentArtifactOwnerRef) -> AttachmentSourceMaterial:
    reader = _source_readers.get((owner.owner_app, owner.owner_entity))
    if reader is None:
        raise RuntimeError(
            f"No attachment source reader registered for {(owner.owner_app.value, owner.owner_entity.value)!r}"
        )
    return reader(owner)


def list_attachment_source_owners(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
) -> Iterable[AttachmentArtifactOwnerRef]:
    reader = _owner_inventory_readers.get((owner_app, owner_entity))
    if reader is None:
        raise RuntimeError(
            f"No owner inventory reader registered for {(owner_app.value, owner_entity.value)!r}"
        )
    return reader()
