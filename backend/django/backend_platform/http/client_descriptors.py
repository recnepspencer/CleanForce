"""Emit compiled operation descriptors and the manifest that carries them.

Each operation becomes a `defineCompiledOperation` descriptor: its kind, the
authorities it reads or writes, its declared problems, and an `execute`
function that performs the wire exchange and returns a `BoundaryOutcome`.
The descriptor runtime is emitted into the artifact itself so the generated
client stays free of any runtime package name; a consuming runtime admits the
manifest structurally and refuses it when `contractVersion` is unknown.

Only domain-declared problems enter `problemsByStatus`. Platform failures
(401/403/500...) surface as `unexpectedStatus` transport failures: features
must not branch on infrastructure weather.

Inputs are encoded through their contract schema before the request is
built: constraint violations and transform failures surface locally as an
`inputDefect` outcome without a wire exchange, and transformed scalars
(Date, BigDecimal) serialize through the same schema that decodes them.
Multipart inputs carry binary parts no schema can express and keep the
direct wire expression.

Mutation cache semantics are derived from the transport declaration, which is
already explicit: POST with 201 creates, other POST is a command, PUT/PATCH
updates, DELETE removes.
"""

from __future__ import annotations

import json

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.client import _safe_identifier
from backend_platform.http.client_contracts import ENCODABLE_INPUT_LOCATIONS
from backend_platform.http.client_requests import request_expression
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
    HttpMethod,
    HttpOperationDefinition,
)
from backend_platform.operations.definitions import OperationKind, RetryPosture

DESCRIPTOR_CONTRACT_VERSION = "1.1.0"

_RETRY_SPELLINGS = {
    RetryPosture.NEVER: "never",
    RetryPosture.SAFE: "safe",
    RetryPosture.NATURALLY_IDEMPOTENT: "naturallyIdempotent",
}


def descriptor_runtime_lines(has_binary: bool, has_encodable: bool) -> list[str]:
    lines = [
        f"export const DESCRIPTOR_CONTRACT_VERSION = {json.dumps(DESCRIPTOR_CONTRACT_VERSION)};",
        "",
        "export type DecodeResult<TValue> =",
        "  | { readonly ok: true; readonly value: TValue }",
        "  | { readonly ok: false; readonly issues: unknown };",
        "",
        "export type BoundaryOutcome<TValue, TProblem> =",
        '  | { readonly kind: "ok"; readonly status: number; readonly value: TValue }',
        '  | { readonly kind: "problem"; readonly status: number; readonly problemId: string; readonly problem: TProblem }',
        '  | { readonly kind: "transportFailure"; readonly reason: "network" | "unexpectedStatus"; readonly status: number | null; readonly error: unknown }',
        '  | { readonly kind: "decodeDefect"; readonly operationId: string; readonly surface: "success" | "problem"; readonly status: number; readonly issues: unknown }',
        '  | { readonly kind: "inputDefect"; readonly operationId: string; readonly issues: unknown };',
        "",
        "interface CompiledOperationWire<TValue, TProblem> {",
        "  readonly operationId: string;",
        "  readonly successStatus: number;",
        "  readonly decodeSuccess: (input: unknown) => DecodeResult<TValue>;",
        "  readonly problemsByStatus: {",
        "    readonly [status: number]: { readonly problemId: string; readonly decode: (input: unknown) => DecodeResult<TProblem> };",
        "  };",
        "}",
        "",
        "const decodeWith =",
        "  <TValue, TEncoded>(schema: Schema.Schema<TValue, TEncoded, never>) =>",
        "  (input: unknown): DecodeResult<TValue> => {",
        "    const decoded = Schema.decodeUnknownEither(schema)(input);",
        '    return decoded._tag === "Right"',
        "      ? { ok: true, value: decoded.right }",
        "      : { ok: false, issues: decoded.left };",
        "  };",
        "",
    ]
    if has_encodable:
        lines.extend(
            [
                "const encodeWith =",
                "  <TValue, TEncoded>(schema: Schema.Schema<TValue, TEncoded, never>) =>",
                "  (input: TValue): DecodeResult<TEncoded> => {",
                "    const encoded = Schema.encodeEither(schema)(input);",
                '    return encoded._tag === "Right"',
                "      ? { ok: true, value: encoded.right }",
                "      : { ok: false, issues: encoded.left };",
                "  };",
                "",
            ]
        )
    if has_binary:
        lines.extend(
            [
                "const decodeBinary = (input: unknown): DecodeResult<CompiledBinaryBody> => ({",
                "  ok: true,",
                "  value: input as CompiledBinaryBody,",
                "});",
                "",
            ]
        )
    lines.extend(
        [
            "const performCompiledOperation = async <TValue, TProblem>(",
            "  transport: CompiledRequest,",
            "  request: CompiledRequestSpec,",
            "  wire: CompiledOperationWire<TValue, TProblem>,",
            "): Promise<BoundaryOutcome<TValue, TProblem>> => {",
            "  let response: CompiledResponse;",
            "  try {",
            "    response = await transport(request);",
            "  } catch (error) {",
            '    return { kind: "transportFailure", reason: "network", status: null, error };',
            "  }",
            "  if (response.status === wire.successStatus) {",
            "    const decoded = wire.decodeSuccess(response.body);",
            "    if (decoded.ok) {",
            '      return { kind: "ok", status: response.status, value: decoded.value };',
            "    }",
            '    return { kind: "decodeDefect", operationId: wire.operationId, surface: "success", status: response.status, issues: decoded.issues };',
            "  }",
            "  const problem = wire.problemsByStatus[response.status];",
            "  if (problem !== undefined) {",
            "    const decoded = problem.decode(response.body);",
            "    if (decoded.ok) {",
            '      return { kind: "problem", status: response.status, problemId: problem.problemId, problem: decoded.value };',
            "    }",
            '    return { kind: "decodeDefect", operationId: wire.operationId, surface: "problem", status: response.status, issues: decoded.issues };',
            "  }",
            '  return { kind: "transportFailure", reason: "unexpectedStatus", status: response.status, error: response.body };',
            "};",
            "",
            "const defineCompiledOperation = <const TDescriptor extends object>(",
            "  descriptor: TDescriptor,",
            "): Readonly<TDescriptor> => Object.freeze(descriptor);",
            "",
        ]
    )
    return lines


def descriptor_diagnostics(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    for item in operations:
        if item.definition.signed_external_binding is not None:
            continue
        seen: dict[int, str] = {}
        for problem in item.operation.definition.problems:
            if problem.status in seen and seen[problem.status] != problem.problem_id:
                diagnostics.append(
                    CompilationDiagnostic(
                        "http.client_problem_status_ambiguous",
                        f"operations.{item.definition.operation_id}",
                        f"problems {seen[problem.status]!r} and {problem.problem_id!r} "
                        f"share status {problem.status}",
                        correction="give each declared problem a distinct HTTP status",
                    )
                )
            seen[problem.status] = problem.problem_id
    return tuple(diagnostics)


def descriptor_lines(item: CompiledHttpOperation) -> list[str]:
    definition = item.operation.definition
    edge = item.definition
    function_name = _safe_identifier(edge.operation_id)
    outcome_name = f"{function_name[:1].upper()}{function_name[1:]}Outcome"
    binary = edge.binary_response is not None or edge.file_response is not None
    success_type = "CompiledBinaryBody" if binary else definition.output_contract.__name__
    problems = tuple(
        dict.fromkeys(
            (problem.status, problem.problem_id, problem.code, problem.contract.__name__)
            for problem in definition.problems
        )
    )
    problem_union = " | ".join(sorted({name for _, _, _, name in problems})) or "never"
    lines = [
        f"// operation-id: {edge.operation_id}",
        f"export type {outcome_name} = BoundaryOutcome<{success_type}, {problem_union}>;",
        "",
        f"export const {function_name} = defineCompiledOperation({{",
        f"  operationId: {json.dumps(edge.operation_id)},",
        f"  kind: {json.dumps(definition.kind.value)},",
    ]
    if definition.kind is OperationKind.QUERY:
        lines.append(f"  scope: {json.dumps(definition.collection_scope.value)},")
    else:
        retry = (
            definition.write_safety.retry
            if definition.write_safety is not None
            else RetryPosture.NEVER
        )
        lines.append(f"  semantics: {json.dumps(_mutation_semantics(edge))},")
        lines.append(f"  retry: {json.dumps(_RETRY_SPELLINGS[retry])},")
    lines.extend(
        [
            f"  method: {json.dumps(edge.method.value)},",
            f"  path: {json.dumps(edge.path)},",
        ]
    )
    if definition.kind is OperationKind.QUERY:
        lines.append(f"  reads: {json.dumps(sorted(definition.read_authorities))},")
    else:
        lines.append(f"  writes: {json.dumps(sorted(definition.written_authorities))},")
    if problems:
        lines.append("  problems: [")
        for status, problem_id, code, _ in sorted(problems):
            lines.append(
                f"    {{ problemId: {json.dumps(problem_id)}, status: {status}, "
                f"code: {json.dumps(code)} }},"
            )
        lines.append("  ],")
    else:
        lines.append("  problems: [],")
    input_name = definition.input_contract.__name__
    encodable = edge.input_location in ENCODABLE_INPUT_LOCATIONS
    if encodable:
        lines.extend(
            [
                "  execute: (",
                "    transport: CompiledRequest,",
                f"    input: {input_name},",
                f"  ): Promise<{outcome_name}> => {{",
                f"    const encoded = encodeWith({input_name}Schema)(input);",
                "    if (!encoded.ok) {",
                '      return Promise.resolve({ kind: "inputDefect", '
                f"operationId: {json.dumps(edge.operation_id)}, issues: encoded.issues }});",
                "    }",
                "    const wire = encoded.value;",
                f"    return performCompiledOperation(transport, {request_expression(item, 'wire')}, {{",
                f"      operationId: {json.dumps(edge.operation_id)},",
                f"      successStatus: {edge.success_status},",
                f"      decodeSuccess: {_success_decoder(item)},",
            ]
        )
    else:
        lines.extend(
            [
                "  execute: (",
                "    transport: CompiledRequest,",
                f"    input: {input_name},",
                f"  ): Promise<{outcome_name}> =>",
                f"    performCompiledOperation(transport, {request_expression(item)}, {{",
                f"      operationId: {json.dumps(edge.operation_id)},",
                f"      successStatus: {edge.success_status},",
                f"      decodeSuccess: {_success_decoder(item)},",
            ]
        )
    if problems:
        lines.append("      problemsByStatus: {")
        for status, problem_id, _, contract_name in sorted(problems):
            lines.append(
                f"        {status}: {{ problemId: {json.dumps(problem_id)}, "
                f"decode: decodeWith({contract_name}Schema) }},"
            )
        lines.append("      },")
    else:
        lines.append("      problemsByStatus: {},")
    if encodable:
        lines.extend(
            [
                "    });",
                "  },",
                "});",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "    }),",
                "});",
                "",
            ]
        )
    return lines


def manifest_lines(
    api: CompiledHttpApi,
    operations: tuple[CompiledHttpOperation, ...],
) -> list[str]:
    names = [
        _safe_identifier(item.definition.operation_id)
        for item in operations
        if item.definition.signed_external_binding is None
    ]
    return [
        "export const compiledOperationManifest = Object.freeze({",
        "  contractVersion: DESCRIPTOR_CONTRACT_VERSION,",
        f"  apiId: {json.dumps(api.api_id)},",
        f"  apiVersion: {json.dumps(api.version)},",
        f"  applicationDigest: {json.dumps(api.application.compilation_digest)},",
        "  operations: Object.freeze([",
        *(f"    {name}," for name in names),
        "  ]),",
        "} as const);",
        "",
    ]


def _mutation_semantics(edge: HttpOperationDefinition) -> str:
    if edge.method is HttpMethod.POST:
        return "create" if edge.success_status == 201 else "command"
    if edge.method is HttpMethod.PUT or edge.method is HttpMethod.PATCH:
        return "update"
    if edge.method is HttpMethod.DELETE:
        return "remove"
    return "command"


def _success_decoder(item: CompiledHttpOperation) -> str:
    if item.definition.binary_response is not None or item.definition.file_response is not None:
        return "decodeBinary"
    return f"decodeWith({item.operation.definition.output_contract.__name__}Schema)"


__all__ = [
    "DESCRIPTOR_CONTRACT_VERSION",
    "descriptor_diagnostics",
    "descriptor_lines",
    "descriptor_runtime_lines",
    "manifest_lines",
]
