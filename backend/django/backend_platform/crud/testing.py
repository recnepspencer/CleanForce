from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from backend_platform.crud.contracts import CrudAction
from backend_platform.crud.standard import (
    AnyStandardCrudResourceDefinition,
    StandardCrudDeviationKind,
)


def _empty_omitted_operation_paths() -> dict[CrudAction, str]:
    return {}


@dataclass(frozen=True)
class StandardCrudTestScenario:
    definition: AnyStandardCrudResourceDefinition
    client_factory: Callable[[], Client]
    route_prefix: str = "/api"
    existing_resource_id: str | None = None
    create_payload: object | None = None
    update_payload: object | None = None
    omitted_operation_paths: Mapping[CrudAction, str] = field(
        default_factory=_empty_omitted_operation_paths
    )


def assert_standard_response_semantics(
    scenario: StandardCrudTestScenario,
) -> None:
    list_response, _ = _capture_request(
        scenario.client_factory(),
        method="get",
        path=_prefixed_path(scenario.route_prefix, scenario.definition.list_path),
    )
    assert list_response.status_code == 200
    assert isinstance(list_response.json(), list), (
        f"{scenario.definition.tag} list must render a JSON array."
    )

    if scenario.definition.detail_path is not None:
        if scenario.existing_resource_id is None:
            raise AssertionError(
                f"{scenario.definition.tag} detail response test scenario requires an existing resource id."
            )
        detail_response, _ = _capture_request(
            scenario.client_factory(),
            method="get",
            path=_fill_resource_path(
                _prefixed_path(scenario.route_prefix, scenario.definition.detail_path),
                scenario.definition.id_parameter_name,
                scenario.existing_resource_id,
            ),
        )
        assert detail_response.status_code == 200
        assert isinstance(detail_response.json(), dict), (
            f"{scenario.definition.tag} detail must render a JSON object."
        )

    if scenario.create_payload is not None:
        create_response, _ = _capture_request(
            scenario.client_factory(),
            method="post",
            path=_prefixed_path(scenario.route_prefix, scenario.definition.create_path),
            payload=scenario.create_payload,
        )
        assert create_response.status_code == 201
        assert isinstance(create_response.json(), dict), (
            f"{scenario.definition.tag} create must render a JSON object."
        )

    if scenario.definition.update_path is not None and scenario.update_payload is not None:
        if scenario.existing_resource_id is None:
            raise AssertionError(
                f"{scenario.definition.tag} update response test scenario requires an existing resource id."
            )
        update_response, _ = _capture_request(
            scenario.client_factory(),
            method="put",
            path=_fill_resource_path(
                _prefixed_path(scenario.route_prefix, scenario.definition.update_path),
                scenario.definition.id_parameter_name,
                scenario.existing_resource_id,
            ),
            payload=scenario.update_payload,
        )
        assert update_response.status_code == 200
        assert isinstance(update_response.json(), dict), (
            f"{scenario.definition.tag} update must render a JSON object."
        )

    if scenario.definition.delete_path is not None and scenario.existing_resource_id is not None:
        delete_response, _ = _capture_request(
            scenario.client_factory(),
            method="delete",
            path=_fill_resource_path(
                _prefixed_path(scenario.route_prefix, scenario.definition.delete_path),
                scenario.definition.id_parameter_name,
                scenario.existing_resource_id,
            ),
        )
        assert delete_response.status_code == 200
        assert isinstance(delete_response.json(), dict), (
            f"{scenario.definition.tag} delete must render a JSON object."
        )


def assert_standard_read_query_budgets(
    scenario: StandardCrudTestScenario,
) -> None:
    budget = scenario.definition.performance_budget
    if budget is None:
        raise AssertionError(
            f"{scenario.definition.tag} must define a performance budget for the query-budget assertion."
        )

    if budget.list_max_queries is not None:
        list_response, list_queries = _capture_request(
            scenario.client_factory(),
            method="get",
            path=_prefixed_path(scenario.route_prefix, scenario.definition.list_path),
        )
        assert list_response.status_code == 200
        assert list_queries <= budget.list_max_queries, (
            f"{scenario.definition.tag} list used {list_queries} queries; expected <= {budget.list_max_queries}"
        )

    if budget.detail_max_queries is not None:
        if scenario.existing_resource_id is None or scenario.definition.detail_path is None:
            raise AssertionError(
                f"{scenario.definition.tag} detail budget requires a detail path and existing resource id."
            )
        detail_path = _fill_resource_path(
            _prefixed_path(scenario.route_prefix, scenario.definition.detail_path),
            scenario.definition.id_parameter_name,
            scenario.existing_resource_id,
        )
        detail_response, detail_queries = _capture_request(
            scenario.client_factory(),
            method="get",
            path=detail_path,
        )
        assert detail_response.status_code == 200
        assert detail_queries <= budget.detail_max_queries, (
            f"{scenario.definition.tag} detail used {detail_queries} queries; expected <= {budget.detail_max_queries}"
        )


def assert_declared_omitted_operations(
    scenario: StandardCrudTestScenario,
) -> None:
    omitted_actions = {
        action
        for deviation in scenario.definition.deviations
        if deviation.kind is StandardCrudDeviationKind.OMITTED_OPERATION
        for action in deviation.actions
    }
    missing_paths = omitted_actions.difference(scenario.omitted_operation_paths.keys())
    if missing_paths:
        raise AssertionError(
            f"{scenario.definition.tag} omitted-operation assertion is missing paths for: "
            f"{sorted(action.value for action in missing_paths)}"
        )

    for action in omitted_actions:
        path = scenario.omitted_operation_paths[action]
        response, _ = _capture_request(
            scenario.client_factory(),
            method=_method_for_action(action),
            path=path,
            payload=_payload_for_action(action),
        )
        assert response.status_code == 405, (
            f"{scenario.definition.tag} omitted {action.value} should return 405 at {path}, "
            f"got {response.status_code}"
        )


def _capture_request(
    client: Client,
    *,
    method: str,
    path: str,
    payload: object | None = None,
) -> tuple[Any, int]:
    with CaptureQueriesContext(connection) as context:
        if payload is None:
            response = getattr(client, method)(path)
        else:
            response = getattr(client, method)(
                path,
                data=json.dumps(payload),
                content_type="application/json",
            )
    return response, len(context.captured_queries)


def _fill_resource_path(path_template: str, parameter_name: str, resource_id: str) -> str:
    return path_template.replace(f"{{{parameter_name}}}", resource_id)


def _prefixed_path(prefix: str, path: str) -> str:
    return f"{prefix.rstrip('/')}{path}"


def _method_for_action(action: CrudAction) -> str:
    method_map = {
        CrudAction.DETAIL: "get",
        CrudAction.UPDATE: "put",
        CrudAction.DELETE: "delete",
    }
    try:
        return method_map[action]
    except KeyError as exc:
        raise AssertionError(
            f"No omitted-operation assertion method mapping for {action.value}."
        ) from exc


def _payload_for_action(action: CrudAction) -> object | None:
    if action is CrudAction.UPDATE:
        return {"placeholder": True}
    return None
