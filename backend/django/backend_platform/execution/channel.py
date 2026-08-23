"""The sole production channel from a compiled deployment to execution."""

from __future__ import annotations

from time import perf_counter

from backend_platform.authorization._issuance import authorization_proof_authority
from backend_platform.authorization.decision_validation import validate_authorization_decision
from backend_platform.authorization.fact_validation import validate_authorization_facts
from backend_platform.compiler import (
    CompiledApplication,
    application_identity,
    require_compiled_application,
)
from backend_platform.execution._issuance import invocation_issuance_authority
from backend_platform.execution.admission import InvocationMaterial
from backend_platform.execution.context_admission import (
    AdmittedExecutionContext,
    require_admitted_execution_context,
)
from backend_platform.execution.executor import (
    AuthorizationDenied,
    ExecutionOutcome,
    execute_admitted_invocation,
    record_operation_measurement,
)


class CounterfeitInvocationAuthority(PermissionError):
    pass


class DeploymentInvocationAuthority:
    """Immutable authority tied to exactly one compiled application identity."""

    __slots__ = ("_application", "_identity", "_seal")

    def __init__(self, seal: object, application: CompiledApplication) -> None:
        if not deployment_invocation_authority_issuer.is_seal(seal):
            raise CounterfeitInvocationAuthority(
                "deployment invocation authorities are composition-issued"
            )
        approved = require_compiled_application(application)
        object.__setattr__(self, "_application", approved)
        object.__setattr__(self, "_identity", application_identity(approved))
        object.__setattr__(self, "_seal", seal)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("deployment invocation authorities are immutable")

    @property
    def application_identity(self) -> str:
        return self._identity

    def invoke(
        self,
        operation_id: str,
        value: object,
        admitted_context: AdmittedExecutionContext,
    ) -> ExecutionOutcome:
        context = require_admitted_execution_context(admitted_context)
        if not deployment_invocation_authority_issuer.is_seal(self._seal):
            raise CounterfeitInvocationAuthority("invocation authority seal changed")
        if application_identity(self._application) != self._identity:
            raise CounterfeitInvocationAuthority("invocation authority application changed")
        started_at = perf_counter()
        operation = self._application.operation(operation_id)
        try:
            validated = _validate(operation.definition.input_contract, value)
            loaded = operation.authorization.fact_loader.load(validated, context)
            facts = validate_authorization_facts(
                operation.authorization.definition, loaded, context
            )
            decision = validate_authorization_decision(
                operation.authorization.definition,
                facts,
                operation.authorization.definition.evaluator(facts),
            )
            if not decision.allowed:
                raise AuthorizationDenied(decision)
            proof = authorization_proof_authority.issue(
                operation.definition.operation_id,
                validated,
                decision,
                operation.authorization.definition,
            )
            invocation = invocation_issuance_authority.issue(
                InvocationMaterial(
                    self._identity,
                    operation,
                    validated,
                    context,
                    decision,
                    proof,
                    tuple(item.binding.provider for item in operation.dependencies),
                )
            )
            return execute_admitted_invocation(invocation, self._identity, started_at=started_at)
        except AuthorizationDenied as error:
            record_operation_measurement(
                operation,
                "denied",
                max(0.0, (perf_counter() - started_at) * 1000.0),
                type(error).__name__,
            )
            raise
        except Exception as error:
            record_operation_measurement(
                operation,
                "failure",
                max(0.0, (perf_counter() - started_at) * 1000.0),
                type(error).__name__,
            )
            raise

    def provider_for(self, contract: type[object]) -> object:
        """Resolve one provider from the sealed compiled topology."""

        matches = tuple(
            item.provider
            for item in self._application.topology.adapter_bindings
            if item.contract is contract
        )
        if len(matches) != 1:
            raise CounterfeitInvocationAuthority(
                f"expected one provider for {contract.__qualname__}, found {len(matches)}"
            )
        return matches[0]


def _validate(contract: type[object], value: object) -> object:
    validator = getattr(contract, "model_validate", None)
    if callable(validator):
        return validator(value)
    if not isinstance(value, contract):
        raise TypeError(f"expected {contract.__qualname__}")
    return value


class DeploymentInvocationAuthorityIssuer:
    """Composition/HTTP authority object intentionally absent from ``__all__``."""

    __slots__ = ("__seal",)

    def __init__(self) -> None:
        self.__seal = object()

    def is_seal(self, candidate: object) -> bool:
        return candidate is self.__seal

    def issue(self, application: CompiledApplication) -> DeploymentInvocationAuthority:
        return DeploymentInvocationAuthority(self.__seal, application)


deployment_invocation_authority_issuer = DeploymentInvocationAuthorityIssuer()


__all__ = [
    "CounterfeitInvocationAuthority",
    "DeploymentInvocationAuthority",
]
