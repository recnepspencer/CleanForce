from __future__ import annotations

from typing import Generic, TypeVar

from backend_platform.contracts import RequestQueryContract
from backend_platform.requests.contracts import IdentityQueryRequest
from backend_platform.requests.preparation import RequestPreparation
from backend_platform.requests.rules import field_rules, maximum, minimum, optional

IdentityT = TypeVar("IdentityT")


class PagedAdminListQuery(RequestQueryContract):
    page: int = 1
    limit: int = 50


class PagedAdminListRequest(
    IdentityQueryRequest[IdentityT, PagedAdminListQuery, PagedAdminListQuery],
    Generic[IdentityT],
):
    query_contract = PagedAdminListQuery

    def validated_query(self) -> PagedAdminListQuery:
        return self.require_normalized()

    def prepare_for_validation(self) -> RequestPreparation:
        query = dict(self.query_input())
        query.setdefault("page", 1)
        query.setdefault("limit", 50)
        return RequestPreparation(query=query, replace_query=True)

    def rules(self):
        return (
            field_rules("query.page", optional(), minimum(1)),
            field_rules("query.limit", optional(), minimum(1), maximum(200)),
        )

    def normalize(self) -> PagedAdminListQuery:
        return PagedAdminListQuery(**self.filters.model_dump())


__all__ = [
    "PagedAdminListQuery",
    "PagedAdminListRequest",
]
