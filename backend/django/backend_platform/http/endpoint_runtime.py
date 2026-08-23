"""Framework endpoint adapter for one compiled HTTP operation."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from django.http import HttpRequest
from ninja.responses import Status
from pydantic import BaseModel

from backend_platform.execution._context_issuance import execution_context_issuance_authority
from backend_platform.execution.channel import DeploymentInvocationAuthority
from backend_platform.execution.context_admission import AdmittedExecutionContext
from backend_platform.http.binary_rendering import render_binary_success, render_file_success
from backend_platform.http.binding import bound_payload, endpoint_name, endpoint_signature
from backend_platform.http.definitions import CompiledHttpOperation, HttpExecutionContextFactory
from backend_platform.http.problems import classify_failure
from backend_platform.http.request_errors import RequestPayloadTooLarge
from backend_platform.http.signed_admission import SignedExternalDisabled

COMPILED_HTTP_ATTR = "__compiled_http_operation_id__"


def build_endpoint(
    compiled: CompiledHttpOperation,
    context_factory: HttpExecutionContextFactory,
    invocations: DeploymentInvocationAuthority,
    admit_context: Callable[[object], AdmittedExecutionContext],
) -> Callable[..., object]:
    def endpoint(request: HttpRequest, *args: object, **kwargs: object) -> object:
        del args
        signed_binding = compiled.definition.signed_external_binding
        try:
            if signed_binding is not None:
                if len(request.body) > signed_binding.max_bytes:
                    raise RequestPayloadTooLarge(
                        f"signed external body exceeds {signed_binding.max_bytes} bytes"
                    )
                provider = invocations.provider_for(signed_binding.admission_contract)
                payload = provider.admit(request)
                context = execution_context_issuance_authority.issue(
                    provider.context(request, payload)
                )
            else:
                payload = bound_payload(compiled, request, kwargs)
                context = admit_context(context_factory.from_request(request))
            outcome = invocations.invoke(
                compiled.definition.operation_id,
                payload,
                context,
            )
            if compiled.definition.binary_response is not None:
                return render_binary_success(compiled, cast(BaseModel, outcome.value))
            if compiled.definition.file_response is not None:
                return render_file_success(compiled, outcome.value)
        except SignedExternalDisabled:
            status = signed_binding.terminal_statuses[0] if signed_binding else 204
            return Status(status, None)
        except Exception as error:  # noqa: BLE001 - classified, not swallowed
            rendered = classify_failure(error, compiled.operation)
            return Status(rendered.status, rendered.payload)
        return Status(compiled.definition.success_status, outcome.value)

    endpoint.__name__ = endpoint_name(compiled.definition.operation_id)
    endpoint.__qualname__ = endpoint.__name__
    endpoint.__signature__ = endpoint_signature(compiled)
    endpoint.__annotations__ = {"request": HttpRequest, "return": object}
    setattr(endpoint, COMPILED_HTTP_ATTR, compiled.definition.operation_id)
    return endpoint


__all__ = ["COMPILED_HTTP_ATTR", "build_endpoint"]
