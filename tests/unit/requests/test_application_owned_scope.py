from __future__ import annotations

from backend_platform.contracts import StrictContract
from backend_platform.requests import (
    IdentityPathPayloadRequest,
    IdentityPathQueryRequest,
    IdentityPathRequest,
    RequestBindingState,
)
from django.test import RequestFactory


class _DocumentPath(StrictContract):
    document_id: str


class _DocumentPayload(StrictContract):
    title: str


class _DocumentQuery(StrictContract):
    include_history: bool = False


class _ReadDocumentRequest(IdentityPathRequest[object, _DocumentPath, object]):
    @property
    def document_id(self) -> str:
        return self.route.document_id


class _UpdateDocumentRequest(
    IdentityPathPayloadRequest[object, _DocumentPath, _DocumentPayload, object]
):
    @property
    def document_id(self) -> str:
        return self.route.document_id


class _ListDocumentRequest(IdentityPathQueryRequest[object, _DocumentPath, _DocumentQuery, object]):
    @property
    def document_id(self) -> str:
        return self.route.document_id


def _binding(
    *,
    path: _DocumentPath,
    query: object = None,
    payload: object = None,
) -> RequestBindingState[object, _DocumentPath, object, object]:
    return RequestBindingState(
        http_request=RequestFactory().get("/documents/cleanforce-1"),
        identity=object(),
        path=path,
        query=query,
        payload=payload,
    )


def test_consumer_path_contract_owns_identifier_meaning() -> None:
    request = _ReadDocumentRequest.from_binding(
        _binding(path=_DocumentPath(document_id="cleanforce-1"))
    )

    assert request.document_id == "cleanforce-1"


def test_generic_path_payload_and_query_contracts_remain_available() -> None:
    path = _DocumentPath(document_id="cleanforce-2")
    update = _UpdateDocumentRequest.from_binding(
        _binding(path=path, payload=_DocumentPayload(title="Updated"))
    )
    listing = _ListDocumentRequest.from_binding(
        _binding(path=path, query=_DocumentQuery(include_history=True))
    )

    assert update.document_id == "cleanforce-2"
    assert update.data.title == "Updated"
    assert listing.document_id == "cleanforce-2"
    assert listing.filters.include_history is True
