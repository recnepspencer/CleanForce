"""Check the runtime package dependency direction and public-facade usage."""

from __future__ import annotations

import argparse
import ast
from pathlib import Path

RUNTIME_ROOTS = {
    "backend_platform": "backend/django/backend_platform",
    "cleanforce_identity": "backend/django/cleanforce_identity",
}
REPOSITORY_ONLY_ROOTS = frozenset({"config", "examples", "scripts", "tests"})
ALLOWED_UNRESOLVED_DYNAMIC_IMPORT_FILES = frozenset(
    {
        "backend/django/backend_platform/authorization/policy/__init__.py",
        "backend/django/backend_platform/authorization/policy/bootstrap.py",
        "backend/django/backend_platform/authorization/runtime/__init__.py",
        "backend/django/backend_platform/authorization/__init__.py",
        "backend/django/backend_platform/api/__init__.py",
        "backend/django/backend_platform/api/composition.py",
        "backend/django/backend_platform/api/controller_analysis.py",
        "backend/django/backend_platform/api/endpoints.py",
        "backend/django/backend_platform/api/routing.py",
        "backend/django/backend_platform/bootstrap/facade.py",
        "backend/django/backend_platform/checking/common.py",
        "backend/django/backend_platform/checking/declarations.py",
        "backend/django/backend_platform/checking/dependencies.py",
        "backend/django/backend_platform/checking/route_checks.py",
        "backend/django/backend_platform/checks.py",
        "backend/django/backend_platform/compiler/callgraph_scope.py",
        "backend/django/backend_platform/management/commands/generate_compiled_api_artifacts.py",
        "backend/django/backend_platform/middleware/api_key_authentication.py",
        "backend/django/backend_platform/realtime/__init__.py",
        "backend/django/backend_platform/realtime/auth.py",
        "backend/django/cleanforce_identity/authentication/providers/configuration.py",
        "backend/django/cleanforce_identity/impersonation/authorization.py",
    }
)
ALLOWED_UNRESOLVED_DYNAMIC_IMPORT_ARGUMENTS = frozenset(
    {
        "module_name",
        "type_name",
        "provider_path",
        "root_urlconf",
        "dependency.type_name",
        "name",
        "resolver_path",
        "settings.SESSION_ENGINE",
        "configured.strip()",
    }
)
AUTHENTICATION_MODULE = "cleanforce_identity.authentication"
AUTHENTICATION_ROOT = "backend/django/cleanforce_identity/authentication/"


def boundary_failures(root: Path) -> list[str]:
    failures: list[str] = []
    for package, relative_root in RUNTIME_ROOTS.items():
        package_root = root / relative_root
        if not package_root.is_dir():
            failures.append(f"package-boundary: missing runtime root {relative_root}")
            continue
        for path in sorted(package_root.rglob("*.py")):
            failures.extend(_file_failures(root, package, path))
    return failures


def _file_failures(root: Path, package: str, path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, SyntaxError) as exc:
        return [f"package-boundary: cannot inspect {path.relative_to(root)}: {exc}"]

    failures: list[str] = []
    relative = path.relative_to(root).as_posix()
    dynamic_import_aliases = _dynamic_import_aliases(tree)
    static_bindings = _static_string_bindings(tree)
    for node in ast.walk(tree):
        for module in _imported_modules(
            node,
            dynamic_import_aliases,
            static_bindings,
            relative,
        ):
            failures.extend(_module_failures(package, relative, module))
        if (
            _is_dynamic_import_call(node, dynamic_import_aliases)
            and _dynamic_imported_module(node, dynamic_import_aliases, static_bindings) is None
            and not _is_allowed_unresolved_dynamic_import(
                relative,
                node,
                dynamic_import_aliases,
            )
        ):
            failures.append(
                f"package-boundary: unresolved dynamic import requires an explicit authority allowance: {relative}"
            )
    return failures


def _module_failures(package: str, relative: str, module: str) -> list[str]:
    failures: list[str] = []
    module_root = module.split(".", 1)[0]
    if module_root in REPOSITORY_ONLY_ROOTS:
        failures.append(
            f"package-boundary: runtime imports repository-only code: {relative}: {module}"
        )
    if relative.startswith("backend/django/backend_platform/requests/") and (
        module == "backend_platform.api" or module.startswith("backend_platform.api.")
    ):
        failures.append(f"package-boundary: requests imports the API adapter: {relative}: {module}")
    if relative.startswith("backend/django/backend_platform/resources/") and (
        module_root in {"django", "ninja"}
        or module == "backend_platform.api"
        or module.startswith("backend_platform.api.")
    ):
        failures.append(
            f"package-boundary: resources imports transport behavior: {relative}: {module}"
        )
    if package == "backend_platform" and _is_identity_module(module):
        failures.append(
            f"package-boundary: backend_platform imports identity: {relative}: {module}"
        )
    if package == "cleanforce_identity" and _is_private_platform_module(module):
        failures.append(
            f"package-boundary: cleanforce_identity imports platform internals: "
            f"{relative}: {module}"
        )
    failures.extend(_authentication_import_failures(relative, module))
    return failures


def _authentication_import_failures(relative: str, module: str) -> list[str]:
    if module != AUTHENTICATION_MODULE and not module.startswith(f"{AUTHENTICATION_MODULE}."):
        return []
    if relative.startswith(AUTHENTICATION_ROOT) or module in {
        f"{AUTHENTICATION_MODULE}.api",
        f"{AUTHENTICATION_MODULE}.facade",
    }:
        return []
    return [
        f"package-boundary: identity imports private authentication module: {relative}: {module}"
    ]


def _imported_modules(
    node: ast.AST,
    dynamic_import_aliases: dict[str, str],
    static_bindings: dict[str, str],
    relative: str,
) -> tuple[str, ...]:
    if isinstance(node, ast.Import):
        return tuple(alias.name for alias in node.names)
    if isinstance(node, ast.ImportFrom):
        module = _resolved_import_from_module(node, relative)
        if module is None:
            return ()
        if node.module is None:
            return tuple(f"{module}.{alias.name}" for alias in node.names)
        return (module,)
    dynamic = _dynamic_imported_module(node, dynamic_import_aliases, static_bindings)
    return (dynamic,) if dynamic else ()


def _resolved_import_from_module(node: ast.ImportFrom, relative: str) -> str | None:
    if node.level == 0:
        return node.module

    source = Path(relative.removeprefix("backend/django/")).with_suffix("")
    package_parts = list(source.parts[:-1])
    parent_count = node.level - 1
    if parent_count > len(package_parts):
        return None
    base_parts = package_parts[: len(package_parts) - parent_count]
    if node.module:
        base_parts.extend(node.module.split("."))
    return ".".join(base_parts) if base_parts else None


def _dynamic_imported_module(
    node: ast.AST,
    dynamic_import_aliases: dict[str, str],
    static_bindings: dict[str, str],
) -> str | None:
    if not isinstance(node, ast.Call) or not node.args:
        return None
    function = _normalize_dynamic_import_function(_dotted_name(node.func), dynamic_import_aliases)
    if function not in {
        "__import__",
        "import_module",
        "importlib.import_module",
        "import_string",
        "django.utils.module_loading.import_string",
    }:
        return None
    return _static_string(node.args[0], static_bindings)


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


def _is_dynamic_import_call(node: ast.AST, aliases: dict[str, str]) -> bool:
    if not isinstance(node, ast.Call) or not node.args:
        return False
    function = _normalize_dynamic_import_function(_dotted_name(node.func), aliases)
    return function in {
        "__import__",
        "import_module",
        "importlib.import_module",
        "import_string",
        "django.utils.module_loading.import_string",
    }


def _dynamic_import_aliases(tree: ast.AST) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                imported = f"{node.module}.{alias.name}"
                if imported in {
                    "builtins.__import__",
                    "importlib.import_module",
                    "django.utils.module_loading.import_string",
                }:
                    aliases[alias.asname or alias.name] = imported.removeprefix("builtins.")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in {"builtins", "importlib", "django.utils.module_loading"}:
                    aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            imported = _dotted_name(value) if value is not None else None
            if imported in {
                "builtins.__import__",
                "importlib.import_module",
                "django.utils.module_loading.import_string",
            }:
                for target in targets:
                    if isinstance(target, ast.Name):
                        aliases[target.id] = imported.removeprefix("builtins.")
    return aliases


def _is_allowed_unresolved_dynamic_import(
    relative: str,
    node: ast.AST,
    aliases: dict[str, str],
) -> bool:
    if relative not in ALLOWED_UNRESOLVED_DYNAMIC_IMPORT_FILES:
        return False
    if not isinstance(node, ast.Call) or not node.args:
        return False
    return ast.unparse(node.args[0]) in ALLOWED_UNRESOLVED_DYNAMIC_IMPORT_ARGUMENTS


def _normalize_dynamic_import_function(
    function: str | None,
    aliases: dict[str, str],
) -> str | None:
    if function is None:
        return None
    for alias in sorted(aliases, key=len, reverse=True):
        if function == alias:
            return aliases[alias]
        if function.startswith(f"{alias}."):
            return f"{aliases[alias]}{function[len(alias) :]}"
    return function


def _dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else None
    return None


def _is_identity_module(module: str) -> bool:
    return module == "cleanforce_identity" or module.startswith("cleanforce_identity.")


def _is_private_platform_module(module: str) -> bool:
    parts = module.split(".")
    return len(parts) > 2 and parts[0] == "backend_platform"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    failures = boundary_failures(args.repository_root.resolve())
    if failures:
        print("package-boundaries-invalid")
        print("\n".join(failures))
        return 1
    print("package-boundaries-valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
