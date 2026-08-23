from __future__ import annotations

from typing import Generic, Protocol, TypeVar

ModelT = TypeVar("ModelT", contravariant=True)
ResultT = TypeVar("ResultT", covariant=True)


class ModelDeleterContract(Protocol, Generic[ModelT, ResultT]):
    def delete(self, model: ModelT) -> ResultT: ...
