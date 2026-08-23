"""Turning a name written at a call site into the object it means.

Split out of `callgraph` because it is a different question from the traversal.
The traversal asks what a function reaches; this asks what a spelling *is* — which
requires the function's globals, its closure, its local imports, the classes it
constructs inline, and which of its local names hold values it was handed rather
than values it found. Answering both in one module put the subtle half where the
composition limit had to be argued with rather than met.

Nothing here imports a module the caller forbids. A rule that loads Django in
order to decide that Django must not be loaded has already lost.
"""

from __future__ import annotations

import ast
import builtins
import importlib
import sys
from collections.abc import Callable


def resolve(dotted: str, scope: dict[str, object]) -> object | None:
    head, *rest = dotted.split(".")
    current = scope.get(head)
    if current is None:
        current = getattr(builtins, head, None)
    for attribute in rest:
        if current is None:
            return None
        current = getattr(current, attribute, None)
    return current


def closure_scope(function: Callable[..., object]) -> dict[str, object]:
    code = getattr(function, "__code__", None)
    closure = getattr(function, "__closure__", None)
    if code is None or not closure:
        return {}
    bound: dict[str, object] = {}
    for name, cell in zip(code.co_freevars, closure, strict=False):
        try:
            bound[name] = cell.cell_contents
        except ValueError:
            continue
    return bound


def bind_constructions(tree: ast.AST, scope: dict[str, object]) -> None:
    """Bind local names assigned a constructed object to the class constructing it.

    `adapter = Clock()` followed by `adapter.now()` is the same reach as
    `Clock().now()`, and a traversal that only understands the second spelling is
    defeated by a local variable. The binding is the class, not an instance:
    nothing here may run the function's code to find out what it built.
    """

    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
            continue
        constructed = resolve(call_name(node.value.func), scope)
        if not isinstance(constructed, type):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name):
                scope[target.id] = constructed


def import_module_named(name: str, do_not_import: tuple[str, ...]) -> object | None:
    """Resolve a module name without importing anything the caller forbids."""

    if do_not_import and name.startswith(do_not_import):
        return None
    if name in sys.modules:
        return sys.modules[name]
    try:
        return importlib.import_module(name)
    except Exception:  # noqa: BLE001 - an unimportable name simply stays unresolved
        return None


def call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    if isinstance(node, ast.Call):
        # `Clock().now()` names the same method as `Clock.now`. Reading only the
        # attribute would leave the bare name `now`, which resolves to nothing
        # and lets a caller reach forbidden behavior by constructing its own
        # adapter instead of receiving one through a port.
        return call_name(node.func)
    return ""


def supplied_names(tree: ast.AST) -> frozenset[str]:
    """Local names that hold a value the function was handed rather than found.

    Starts from every parameter of every function in the source — including nested
    ones, whose parameters are supplied by whoever calls them — and then follows
    the value: `record = world.lease.resolve(handle)` makes `record` supplied too,
    because it came out of a supplied object. Without that propagation the
    traversal would call an ordinary intermediate variable unanalysable and refuse
    every reader that names its observation before judging it.

    Widened to a fixed point rather than in one pass, so an assignment chain is
    followed in whatever order the source happens to state it.
    """

    supplied = _parameter_names(tree)
    bindings = _local_bindings(tree)
    while True:
        grown = {
            target for target, source in bindings if source in supplied and target not in supplied
        }
        if not grown:
            return frozenset(supplied)
        supplied |= grown


def _parameter_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            continue
        arguments = node.args
        declared = (
            *arguments.posonlyargs,
            *arguments.args,
            *arguments.kwonlyargs,
            *(item for item in (arguments.vararg, arguments.kwarg) if item is not None),
        )
        names.update(item.arg for item in declared)
    return names


def _local_bindings(tree: ast.AST) -> tuple[tuple[str, str], ...]:
    """`(bound name, root name of the value it came from)` for every local binding."""

    bindings: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            bindings.extend(_bindings_from(node.targets, node.value))
        elif isinstance(node, ast.AnnAssign | ast.AugAssign) and node.value is not None:
            bindings.extend(_bindings_from([node.target], node.value))
        elif isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
            bindings.extend(_bindings_from([node.target], node.iter))
        elif isinstance(node, ast.With | ast.AsyncWith):
            for item in node.items:
                if item.optional_vars is not None:
                    bindings.extend(_bindings_from([item.optional_vars], item.context_expr))
    return tuple(bindings)


def _bindings_from(targets: list[ast.expr], value: ast.expr) -> list[tuple[str, str]]:
    root = _root_name(value)
    if not root:
        return []
    return [(name, root) for target in targets for name in _bound_names(target)]


def _bound_names(target: ast.expr) -> list[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, ast.Tuple | ast.List):
        return [name for item in target.elts for name in _bound_names(item)]
    if isinstance(target, ast.Starred):
        return _bound_names(target.value)
    return []


def _root_name(node: ast.expr) -> str:
    """The name an expression's value ultimately comes out of."""

    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return _root_name(node.value)
    if isinstance(node, ast.Subscript):
        return _root_name(node.value)
    if isinstance(node, ast.Call):
        return _root_name(node.func)
    if isinstance(node, ast.Await):
        return _root_name(node.value)
    return ""
