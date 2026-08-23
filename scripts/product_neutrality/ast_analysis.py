"""AST import and public-declaration analysis for neutrality proofs."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable

from .contracts import NeutralityDiagnostic

_PATH_PART = re.compile(r"[A-Za-z0-9]+")
_IDENTIFIER_PART = re.compile(r"[A-Z]+(?=[A-Z][a-z]|[0-9]|$)|[A-Z]?[a-z]+|[0-9]+")


def scan_python_source(
    relative_path: str,
    source: bytes,
    forbidden_path_segments: Iterable[str],
    forbidden_string_terms: Iterable[str] | None = None,
) -> list[NeutralityDiagnostic]:
    """Inspect imports, resolvable dynamic imports, and public declarations."""

    try:
        tree = ast.parse(source.decode("utf-8"), filename=relative_path)
    except (UnicodeDecodeError, SyntaxError) as exc:
        return [
            NeutralityDiagnostic(
                "product-neutrality.provenance-scope-invalid",
                relative_path,
                f"cannot parse governed Python source: {exc}",
            )
        ]

    forbidden = frozenset(forbidden_path_segments)
    string_terms = frozenset(forbidden_string_terms or forbidden)
    diagnostics: list[NeutralityDiagnostic] = []
    aliases = _dynamic_import_aliases(tree)
    bindings = _static_string_bindings(tree)
    seen_runtime_strings: set[tuple[int | None, str]] = set()
    for node in ast.walk(tree):
        runtime_string = _runtime_string(node, bindings)
        if runtime_string is not None:
            forbidden_string = _forbidden_component(runtime_string, string_terms)
            if forbidden_string is None:
                forbidden_string = _forbidden_identifier(runtime_string, string_terms)
            identity = (getattr(node, "lineno", None), runtime_string)
            if forbidden_string and identity not in seen_runtime_strings:
                seen_runtime_strings.add(identity)
                diagnostics.append(
                    NeutralityDiagnostic(
                        "product-neutrality.forbidden-runtime-string",
                        relative_path,
                        f"runtime string contains forbidden component {forbidden_string!r}: {runtime_string}",
                        getattr(node, "lineno", None),
                    )
                )
        for module in _imports_for_node(node, aliases, bindings):
            forbidden_module = _forbidden_component(module, forbidden)
            if forbidden_module:
                diagnostics.append(
                    NeutralityDiagnostic(
                        "product-neutrality.forbidden-import",
                        relative_path,
                        f"import resolves to forbidden component {forbidden_module!r}: {module}",
                        getattr(node, "lineno", None),
                    )
                )
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            forbidden_identifier = _forbidden_identifier(node.name, forbidden)
            if forbidden_identifier:
                diagnostics.append(
                    NeutralityDiagnostic(
                        "product-neutrality.forbidden-public-identifier",
                        relative_path,
                        f"public declaration contains forbidden component {forbidden_identifier!r}: {node.name}",
                        getattr(node, "lineno", None),
                    )
                )
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                public_name = alias.asname or alias.name.rsplit(".", 1)[-1]
                if not public_name.startswith("_"):
                    forbidden_identifier = _forbidden_identifier(public_name, forbidden)
                    if forbidden_identifier:
                        diagnostics.append(
                            NeutralityDiagnostic(
                                "product-neutrality.forbidden-public-identifier",
                                relative_path,
                                f"public import alias contains forbidden component {forbidden_identifier!r}: {public_name}",
                                getattr(node, "lineno", None),
                            )
                        )
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    forbidden_identifier = _forbidden_identifier(target.id, forbidden)
                    if forbidden_identifier:
                        diagnostics.append(
                            NeutralityDiagnostic(
                                "product-neutrality.forbidden-public-identifier",
                                relative_path,
                                f"public binding contains forbidden component {forbidden_identifier!r}: {target.id}",
                                getattr(node, "lineno", None),
                            )
                        )
                    if target.id == "__all__":
                        for exported in _public_export_names(node.value):
                            forbidden_identifier = _forbidden_identifier(exported, forbidden)
                            if forbidden_identifier:
                                diagnostics.append(
                                    NeutralityDiagnostic(
                                        "product-neutrality.forbidden-public-identifier",
                                        relative_path,
                                        f"__all__ export contains forbidden component {forbidden_identifier!r}: {exported}",
                                        getattr(node, "lineno", None),
                                    )
                                )
    return diagnostics


def _runtime_string(node: ast.AST, bindings: dict[str, str]) -> str | None:
    if not isinstance(node, (ast.Constant, ast.BinOp, ast.JoinedStr)):
        return None
    return _static_string(node, bindings)


def _imports_for_node(
    node: ast.AST,
    aliases: dict[str, str],
    bindings: dict[str, str],
) -> tuple[str, ...]:
    if isinstance(node, ast.Import):
        return tuple(alias.name for alias in node.names)
    if isinstance(node, ast.ImportFrom):
        if node.module:
            return (node.module,)
        return tuple(alias.name for alias in node.names)
    dynamic = _dynamic_imported_module(node, aliases, bindings)
    return (dynamic,) if dynamic else ()


def _dynamic_imported_module(
    node: ast.AST,
    aliases: dict[str, str],
    bindings: dict[str, str],
) -> str | None:
    if not isinstance(node, ast.Call) or (not node.args and not node.keywords):
        return None
    function = _canonical_dynamic_import_function(
        _normalize_dynamic_import_function(_dotted_name(node.func), aliases)
    )
    if function not in {
        "__import__",
        "import_module",
        "importlib.import_module",
        "import_string",
        "django.utils.module_loading.import_string",
    }:
        return None
    argument = _dynamic_import_argument(node, function)
    return _static_string(argument, bindings) if argument is not None else None


def _dynamic_import_argument(node: ast.Call, function: str | None) -> ast.AST | None:
    if node.args:
        return node.args[0]
    keyword_names = ("dotted_path",) if function and "import_string" in function else ("name",)
    for keyword in node.keywords:
        if keyword.arg in keyword_names:
            return keyword.value
    return None


def _static_string(node: ast.AST, bindings: dict[str, str]) -> str | None:
    if isinstance(node, ast.Name):
        return bindings.get(node.id)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _static_string(node.left, bindings)
        right = _static_string(node.right, bindings)
        if left is not None and right is not None:
            return left + right
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
                return None
            parts.append(value.value)
        return "".join(parts)
    return None


def _static_string_bindings(tree: ast.AST) -> dict[str, str]:
    bindings: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and node.value is not None:
            value = _static_string(node.value, bindings)
            if value is not None:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        bindings[target.id] = value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            value = _static_string(node.value, bindings) if node.value is not None else None
            if value is not None:
                bindings[node.target.id] = value
    return bindings


def _public_export_names(value: ast.AST | None) -> tuple[str, ...]:
    if not isinstance(value, (ast.List, ast.Set, ast.Tuple)):
        return ()
    return tuple(
        element.value
        for element in value.elts
        if isinstance(element, ast.Constant) and isinstance(element.value, str)
    )


def _dynamic_import_aliases(tree: ast.AST) -> dict[str, str]:
    aliases: dict[str, str] = {}
    recognized = {
        "__import__",
        "importlib.import_module",
        "django.utils.module_loading.import_string",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                imported = _canonical_dynamic_import_function(f"{node.module}.{alias.name}")
                if imported in recognized:
                    aliases[alias.asname or alias.name] = imported
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in {"builtins", "importlib", "django.utils.module_loading"}:
                    aliases[alias.asname or alias.name] = alias.name
    for _ in range(len(aliases) + len(tuple(ast.walk(tree))) + 1):
        changed = False
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            imported = (
                _canonical_dynamic_import_function(
                    _normalize_dynamic_import_function(_dotted_name(value), aliases)
                )
                if value is not None
                else None
            )
            if imported not in recognized:
                continue
            for target in targets:
                if isinstance(target, ast.Name) and aliases.get(target.id) != imported:
                    aliases[target.id] = imported
                    changed = True
        if not changed:
            break
    return aliases


def _normalize_dynamic_import_function(function: str | None, aliases: dict[str, str]) -> str | None:
    if function is None:
        return None
    for alias in sorted(aliases, key=len, reverse=True):
        if function == alias:
            return aliases[alias]
        if function.startswith(f"{alias}."):
            return f"{aliases[alias]}{function[len(alias) :]}"
    return function


def _canonical_dynamic_import_function(function: str | None) -> str | None:
    if function == "builtins.__import__":
        return "__import__"
    return function


def _dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else None
    return None


def _path_components(value: str) -> tuple[str, ...]:
    return tuple(part.lower() for part in _PATH_PART.findall(value.replace("\\", "/")))


def _identifier_components(value: str) -> tuple[str, ...]:
    pieces = value.replace("-", "_").split("_")
    return tuple(part.lower() for piece in pieces for part in _IDENTIFIER_PART.findall(piece))


def _forbidden_component(value: str, forbidden: frozenset[str]) -> str | None:
    return next(
        (component for component in _path_components(value) if component in forbidden), None
    )


def _forbidden_identifier(value: str, forbidden: frozenset[str]) -> str | None:
    for piece in re.split(r"[_\-.]", value):
        for component in forbidden:
            start = 0
            lowered = piece.lower()
            while (index := lowered.find(component, start)) >= 0:
                end = index + len(component)
                left_boundary = index == 0 or (
                    piece[index].isupper() and piece[index - 1].islower()
                )
                right_boundary = (
                    end == len(piece)
                    or piece[end].isdigit()
                    or (piece[end].isupper() and end + 1 < len(piece) and piece[end + 1].islower())
                )
                if left_boundary and right_boundary:
                    return component
                start = index + 1
    return None
