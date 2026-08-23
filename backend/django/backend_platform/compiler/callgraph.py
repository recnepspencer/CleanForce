"""What a callable can reach, without judging whether it should.

Split out of the ambient-dependency rule because two phases need different
answers from the same traversal. Phase 2 asks "does this handler reach a
forbidden identity"; Phase 3 asks "does this observer reach the implementation
it claims to judge independently". A second copy of the scope machinery would
let the two answers drift.

Resolving a name at a call site to the object it means is the subtle half and
lives in `callgraph_scope`. What is here is the traversal itself and the
vocabulary it reports in: which reaches are resolved calls, which are values the
caller supplied, and which the traversal is admitting it could not see.

Nothing here imports a module the caller forbids. A rule that loads Django in
order to decide that Django must not be loaded has already lost.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from backend_platform.compiler.callgraph_scope import (
    bind_constructions,
    call_name,
    closure_scope,
    import_module_named,
    resolve,
    supplied_names,
)

UNREADABLE = "source.unavailable"
"""Recorded when a callable's source cannot be read.

Treating "I could not look" as "I found nothing" would make every rule built on
this traversal optional: an author wanting an unanalysable function need only
put it somewhere the compiler cannot read.
"""


DYNAMIC_DISPATCH = frozenset(
    {
        "builtins.getattr",
        "builtins.setattr",
        "builtins.delattr",
        "builtins.eval",
        "builtins.exec",
        "builtins.compile",
        "builtins.globals",
        "builtins.vars",
        "builtins.locals",
        "builtins.__import__",
        "importlib.import_module",
        "importlib.__import__",
        "operator.attrgetter",
        "operator.methodcaller",
    }
)
"""Calls that choose their target at run time, by a name this traversal cannot read.

Every one of these turns a reachability question into a string lookup. A rule
built on the traversal is only as strong as its weakest spelling, so a caller
enforcing a closed boundary refuses these outright rather than recording that a
call to `getattr` reached `builtins`.
"""


class ReachKind(StrEnum):
    CALL = "call"
    SUPPLIED = "supplied"
    UNRESOLVED = "unresolved"
    IMPORT = "import"
    UNREADABLE_SOURCE = "unreadable_source"


@dataclass(frozen=True, slots=True)
class Reach:
    """One thing a callable reaches.

    `name` is the spelling at the site, which is all that survives when the
    target cannot be resolved. `identity` and `module` describe the resolved
    object and are empty for every kind but `CALL`.

    `SUPPLIED` and `UNRESOLVED` are both unresolved names, and separating them is
    the whole point. A call on a value the function was *handed* — its parameter,
    or something derived from it — cannot be resolved statically and must not be:
    the caller chose it, and a rule that refused it would refuse every function
    that takes an argument. A call on anything else that will not resolve is the
    traversal admitting it does not know, which is what a security-bearing rule has
    to refuse.
    """

    kind: ReachKind
    name: str
    identity: str = ""
    module: str = ""


def walk_reachable(
    function: Callable[..., object],
    *,
    do_not_import: tuple[str, ...] = (),
    follow_external: bool = False,
) -> tuple[Reach, ...]:
    """Everything `function` reaches, following calls into its own package.

    Domain behavior is not one function: a function that delegates to a private
    helper reaches everything the helper reaches. Traversal stops at the package
    boundary because that is where a port becomes an adapter, and an adapter is
    supposed to touch the things a caller may not.
    """

    found: list[Reach] = []
    _walk(function, found, set(), do_not_import, follow_external)
    return tuple(found)


def reachable_modules(
    function: Callable[..., object],
    *,
    do_not_import: tuple[str, ...] = (),
    follow_external: bool = False,
) -> frozenset[str]:
    """Every module `function` reaches, including the one that defines it."""

    modules = {module_of(function)}
    for reach in walk_reachable(
        function,
        do_not_import=do_not_import,
        follow_external=follow_external,
    ):
        modules.add(reach.module or "")
    return frozenset(name for name in modules if name)


def reachable_identities(
    function: Callable[..., object],
    *,
    do_not_import: tuple[str, ...] = (),
    follow_external: bool = False,
) -> frozenset[str]:
    """Exact Python callables reachable from a root, including the root itself."""

    identities = {identity(function)}
    identities.update(
        reach.identity
        for reach in walk_reachable(
            function,
            do_not_import=do_not_import,
            follow_external=follow_external,
        )
        if reach.kind is ReachKind.CALL and reach.identity
    )
    return frozenset(identities)


def identity(target: object) -> str:
    """Canonical "<module>.<qualname>" for a callable."""

    name = getattr(target, "__qualname__", None) or getattr(target, "__name__", "") or ""
    return f"{module_of(target)}.{name}"


def module_of(target: object) -> str:
    """The module a callable came from.

    C-implemented methods such as `datetime.datetime.now` report no `__module__`
    at all, so the owner they are bound to is the only thing that says where they
    came from. Reading `__module__` alone silently identifies every one of them
    as the empty module and matches nothing.
    """

    module = getattr(target, "__module__", None)
    if not module:
        owner = getattr(target, "__self__", None)
        module = getattr(owner, "__module__", None) or getattr(owner, "__name__", None)
    if not module:
        declaring = getattr(target, "__objclass__", None)
        module = getattr(declaring, "__module__", None)
    return module or ""


def _walk(
    function: Callable[..., object],
    found: list[Reach],
    visited: set[int],
    do_not_import: tuple[str, ...],
    follow_external: bool,
) -> None:
    code = getattr(function, "__code__", None)
    if code is None or id(code) in visited:
        return
    visited.add(id(code))
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    except (OSError, TypeError, SyntaxError, IndentationError):
        found.append(Reach(ReachKind.UNREADABLE_SOURCE, UNREADABLE))
        return

    scope = dict(getattr(function, "__globals__", {}))
    scope.update(closure_scope(function))
    _collect_imports(tree, scope, found, do_not_import)
    bind_constructions(tree, scope)
    supplied = supplied_names(tree)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = call_name(node.func)
        if not name:
            continue
        target = resolve(name, scope)
        if target is None:
            rooted_in_argument = name.split(".", 1)[0] in supplied
            kind = ReachKind.SUPPLIED if rooted_in_argument else ReachKind.UNRESOLVED
            found.append(Reach(kind, name))
            continue
        found.append(Reach(ReachKind.CALL, name, identity(target), module_of(target)))
        if callable(target) and _is_followed_behavior(target, function, follow_external):
            _walk(target, found, visited, do_not_import, follow_external)


def _collect_imports(
    tree: ast.AST,
    scope: dict[str, object],
    found: list[Reach],
    do_not_import: tuple[str, ...],
) -> None:
    """Bind names imported inside the function and record the modules by name.

    The module name is recorded whether or not it could be imported, because a
    caller that forbids a module still needs to know the function named it.
    """

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append(Reach(ReachKind.IMPORT, alias.name, module=alias.name))
                bound = alias.asname or alias.name.split(".", 1)[0]
                module = import_module_named(
                    alias.name if alias.asname else alias.name.split(".", 1)[0],
                    do_not_import,
                )
                if module is not None:
                    scope[bound] = module
        elif isinstance(node, ast.ImportFrom):
            module_name = node.module or ""
            found.append(Reach(ReachKind.IMPORT, module_name, module=module_name))
            module = import_module_named(module_name, do_not_import)
            if module is None:
                continue
            for alias in node.names:
                member = getattr(module, alias.name, None)
                if member is not None:
                    scope[alias.asname or alias.name] = member


def _is_followed_behavior(
    target: object,
    caller: Callable[..., object],
    follow_external: bool,
) -> bool:
    """Follow all Python behavior when a closed security traversal asks for it."""

    if not callable(target) or getattr(target, "__code__", None) is None:
        return False
    caller_module = getattr(caller, "__module__", "") or ""
    target_module = getattr(target, "__module__", "") or ""
    if not caller_module or not target_module:
        return False
    if follow_external:
        return True
    return target_module.split(".", 1)[0] == caller_module.split(".", 1)[0]
