from __future__ import annotations

from collections.abc import Iterable
from typing import ClassVar, Generic, Self, TypeVar, cast

from pydantic import PrivateAttr

from backend_platform.contracts import ProjectionContract
from backend_platform.declaration_errors import PlatformDeclarationError
from backend_platform.vocabulary import ResourceKey

SourceT = TypeVar("SourceT")


class ResourceContract(ProjectionContract, Generic[SourceT]):
    resource_key: ClassVar[str | ResourceKey | None] = None
    _source: SourceT | None = PrivateAttr(default=None)

    @classmethod
    def from_source(cls, source: SourceT) -> Self:
        raise PlatformDeclarationError(
            f"{cls.__name__}.from_source() must be implemented.",
            code="resource_from_source_not_implemented",
        )

    @classmethod
    def build(cls, source: SourceT, /, **data: object) -> Self:
        resource = cls(**data)
        resource._source = source
        return resource

    @property
    def source(self) -> SourceT:
        if self._source is None:
            raise PlatformDeclarationError(
                f"{type(self).__name__}.source is only available for source-backed resources.",
                code="resource_source_not_bound",
            )
        return self._source

    @classmethod
    def declared_resource_key(cls) -> str | ResourceKey:
        resource_key = getattr(cls, "resource_key", None)
        if resource_key is None or (isinstance(resource_key, str) and not resource_key):
            raise PlatformDeclarationError(
                f"{cls.__name__}.resource_key must be declared.",
                code="resource_key_not_declared",
                detail={
                    "resource_type": f"{cls.__module__}.{cls.__name__}",
                },
            )
        return resource_key

    @classmethod
    def make(cls, source: SourceT | Self) -> Self:
        if isinstance(source, cls):
            return cast(Self, source)
        resolved_source = cast(SourceT, source)
        resource = cls.from_source(resolved_source)
        if resource._source is None:
            resource._source = resolved_source
        return resource

    @classmethod
    def collection(cls, sources: Iterable[SourceT | Self]) -> tuple[Self, ...]:
        return tuple(cls.make(source) for source in sources)


__all__ = [
    "ResourceContract",
    "SourceT",
]
