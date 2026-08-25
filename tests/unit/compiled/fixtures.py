"""A minimal, fully bound Stack A application for compiled-stack tests.

Everything referenced by identity (plans, authorities, invariants) lives at
module level so each assembled ApplicationDefinition reuses the exact objects
its domain admits.
"""

from __future__ import annotations

from typing import Protocol

from backend_platform.application.definitions import (
    AdapterBinding,
    ApplicationDefinition,
    AuthorityDefinition,
    DeploymentProfile,
    DomainDefinition,
)
from backend_platform.authorization.evaluators import allow_from_matching_grant
from backend_platform.authorization.facts import AuthorizationFacts, ExecutionContext
from backend_platform.authorization.plans import AuthorizationPlanDefinition
from backend_platform.authorization.proof import AuthorizationProof
from backend_platform.authorization.vocabulary import AuditCategory, PolicyPosture
from backend_platform.http.definitions import (
    HttpApiDefinition,
    HttpExecutionContextFactory,
    HttpInputLocation,
    HttpMethod,
    HttpOperationDefinition,
)
from backend_platform.operations.definitions import (
    AuditDefinition,
    AuditTargetDefinition,
    MutationOperationDefinition,
    MutationPosture,
    ProblemDefinition,
    QueryOperationDefinition,
    QueryPosture,
)
from backend_platform.persistence.contracts import (
    AuditSink,
    MeasurementSink,
    TransactionManager,
)
from backend_platform.vocabulary.compiled_identities import DomainIdentity
from pydantic import BaseModel


class WidgetQuery(BaseModel):
    widget_id: str


class WidgetView(BaseModel):
    widget_id: str
    name: str


class CreateWidget(BaseModel):
    name: str


class WidgetCreated(BaseModel):
    widget_id: str


class WidgetProblem(BaseModel):
    code: str


class WidgetFactLoader(Protocol):
    def load(self, value: object, context: ExecutionContext) -> AuthorizationFacts: ...


class WidgetReader(Protocol):
    def fetch(self, widget_id: str) -> tuple[str, str]: ...


class WidgetWriter(Protocol):
    def create(self, name: str) -> str: ...


WIDGETS = DomainIdentity("widgets")
WIDGET_AUTHORITY = AuthorityDefinition(authority_id="widgets.record", owner_domain="widgets")
SETTINGS_AUTHORITY = AuthorityDefinition(authority_id="widgets.settings", owner_domain="widgets")

READ_PLAN = AuthorizationPlanDefinition(
    policy_id="widgets.read",
    owner_domain="widgets",
    capability_id="widgets.read",
    fact_loader_contract=WidgetFactLoader,
    evaluator=allow_from_matching_grant("widgets.read", "widgets.read"),
    scope_kinds=("household",),
    semantic_action="widget.read",
    audit_category=AuditCategory.OPERATIONAL,
    posture=PolicyPosture.ACTION,
)
WRITE_PLAN = AuthorizationPlanDefinition(
    policy_id="widgets.create",
    owner_domain="widgets",
    capability_id="widgets.create",
    fact_loader_contract=WidgetFactLoader,
    evaluator=allow_from_matching_grant("widgets.create", "widgets.create"),
    scope_kinds=("household",),
    semantic_action="widget.create",
    audit_category=AuditCategory.OPERATIONAL,
    posture=PolicyPosture.ACTION,
)


def get_widget(authorized: AuthorizationProof[WidgetQuery], widgets: WidgetReader) -> WidgetView:
    widget_id, name = widgets.fetch(authorized.value.widget_id)
    return WidgetView(widget_id=widget_id, name=name)


def create_widget(
    authorized: AuthorizationProof[CreateWidget], widgets: WidgetWriter
) -> WidgetCreated:
    return WidgetCreated(widget_id=widgets.create(authorized.value.name))


class _FactLoader:
    def load(self, value: object, context: ExecutionContext) -> AuthorizationFacts:
        raise NotImplementedError


class _Reader:
    def fetch(self, widget_id: str) -> tuple[str, str]:
        raise NotImplementedError


class _Writer:
    def create(self, name: str) -> str:
        raise NotImplementedError


class _Measurement:
    def record(self, record: object) -> None:
        raise NotImplementedError


class _Transactions:
    def run(self, action: object) -> object:
        raise NotImplementedError


class _Audit:
    def record(self, record: object) -> None:
        raise NotImplementedError


class _ContextFactory:
    def from_request(self, request: object) -> ExecutionContext:
        raise NotImplementedError


def query_operation(
    query: QueryPosture | None,
    problems: tuple[ProblemDefinition, ...] = (),
) -> QueryOperationDefinition:
    return QueryOperationDefinition(
        identity=WIDGETS.operation("get_widget"),
        input=WidgetQuery,
        output=WidgetView,
        handler=get_widget,
        authorization=READ_PLAN,
        query=query,
        problems=problems,
    )


def mutation_operation() -> MutationOperationDefinition:
    return MutationOperationDefinition(
        identity=WIDGETS.operation("create_widget"),
        input=CreateWidget,
        output=WidgetCreated,
        handler=create_widget,
        authorization=WRITE_PLAN,
        mutation=MutationPosture(
            writes=(WIDGET_AUTHORITY,),
            audit=AuditDefinition(
                event="widget.created",
                target=AuditTargetDefinition(
                    entity_type="widget",
                    identifier_fields=("widget_id",),
                    source="output",
                ),
            ),
            measurement_key="widget.create",
        ),
    )


def application(
    query: QueryOperationDefinition,
    authorities: tuple[AuthorityDefinition, ...] = (WIDGET_AUTHORITY,),
) -> ApplicationDefinition:
    domain = DomainDefinition(
        identity=WIDGETS,
        authorities=authorities,
        operations=(query, mutation_operation()),
        authorization_plans=(READ_PLAN, WRITE_PLAN),
    )
    deployment = DeploymentProfile(
        profile_id="default",
        domain_ids=("widgets",),
        transports=("http",),
        adapter_bindings=(
            AdapterBinding(
                contract=WidgetFactLoader, provider=_FactLoader(), owner_domain="widgets"
            ),
            AdapterBinding(contract=WidgetReader, provider=_Reader(), owner_domain="widgets"),
            AdapterBinding(
                contract=WidgetWriter,
                provider=_Writer(),
                owner_domain="widgets",
                writes_authorities=("widgets.record",),
            ),
            AdapterBinding(
                contract=MeasurementSink, provider=_Measurement(), owner_domain="widgets"
            ),
            AdapterBinding(
                contract=TransactionManager, provider=_Transactions(), owner_domain="widgets"
            ),
            AdapterBinding(contract=AuditSink, provider=_Audit(), owner_domain="widgets"),
            AdapterBinding(
                contract=HttpExecutionContextFactory,
                provider=_ContextFactory(),
                owner_domain="widgets",
            ),
        ),
    )
    return ApplicationDefinition(
        application_id="compiled-tests", domains=(domain,), deployment=deployment
    )


def http_definition(compiled_application: object) -> HttpApiDefinition:
    operations = {
        str(item.definition.operation_id): item.definition
        for item in compiled_application.operations  # type: ignore[attr-defined]
    }
    return HttpApiDefinition(
        api_id="compiled-tests",
        title="Compiled Tests",
        version="1.0.0",
        application=compiled_application,  # type: ignore[arg-type]
        operations=(
            HttpOperationDefinition(
                operation=operations["widgets.get_widget"],
                method=HttpMethod.GET,
                path="/widgets/{widget_id}",
                input_location=HttpInputLocation.PATH,
                success_status=200,
                summary="Fetch one widget.",
            ),
            HttpOperationDefinition(
                operation=operations["widgets.create_widget"],
                method=HttpMethod.POST,
                path="/widgets",
                input_location=HttpInputLocation.BODY,
                success_status=201,
                summary="Create a widget.",
            ),
        ),
    )
