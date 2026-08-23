from __future__ import annotations

from collections.abc import Callable

from backend_platform.compiler.callgraph import (
    DYNAMIC_DISPATCH,
    UNREADABLE,
    ReachKind,
    walk_reachable,
)

__all__ = [
    "FORBIDDEN_IMPORT_PREFIXES",
    "FORBIDDEN_MODULE_PREFIXES",
    "FORBIDDEN_SPELLINGS",
    "FORBIDDEN_TARGETS",
    "PLATFORM_SPECIFIC_TARGETS",
    "ambient_dependencies",
]


# Identities, not spellings. `datetime.datetime.now` and a locally aliased
# `clock.now` are the same callable, and a rule that reads source text sees two
# unrelated strings. Each entry is "<module>.<qualname>" of the resolved object.
#
# Each entry is the identity of a real object, which is a stronger claim than it
# looks: `builtins.open` is `_io.open`, `random.Random.random` is implemented in
# `_random`, and `os.urandom` is `nt.urandom` on Windows but `posix.urandom` on
# Linux. An entry that names no reachable object is a rule that can never fire,
# so `phase_2_determinism` resolves every one of these and refuses a mismatch.
FORBIDDEN_TARGETS = frozenset(
    {
        "_io.open",
        "_random.Random.getrandbits",
        "_random.Random.random",
        "datetime.date.today",
        "datetime.datetime.now",
        "datetime.datetime.today",
        "datetime.datetime.utcnow",
        "django.utils.timezone.localtime",
        "django.utils.timezone.now",
        "nt.urandom",
        "os.getenv",
        "posix.urandom",
        # Both spellings, because they are genuinely different objects: the module
        # conveniences (`random.random()`) are methods *bound* to a hidden singleton
        # and report `random`, while `random.Random().random()` reaches the unbound
        # descriptor, which reports the C module that implements it.
        "random.Random.choice",
        "random.Random.getrandbits",
        "random.Random.randint",
        "random.Random.random",
        "random.Random.randrange",
        "random.Random.sample",
        "random.Random.shuffle",
        "random.Random.uniform",
        "requests.api.get",
        "requests.api.post",
        "secrets.randbelow",
        "secrets.token_bytes",
        "secrets.token_hex",
        "secrets.token_urlsafe",
        "socket.socket",
        "time.monotonic",
        "time.monotonic_ns",
        "time.perf_counter",
        "time.time",
        "time.time_ns",
        "uuid.uuid1",
        "uuid.uuid4",
    }
)

# `os.urandom` resolves to the platform's own module, so exactly one of these is
# reachable on any given interpreter. Naming both keeps the rule true on the
# developer's machine and in CI without either becoming a dead entry there.
PLATFORM_SPECIFIC_TARGETS = frozenset({"nt.urandom", "posix.urandom"})

# Kept as a closed fallback for names that cannot be resolved to an object at
# all — a handler compiled from a string, or an attribute on a value the
# compiler cannot see. Losing resolution must not mean losing the rule.
FORBIDDEN_SPELLINGS = frozenset(
    {
        "datetime.now",
        "datetime.utcnow",
        "datetime.today",
        "timezone.now",
        "time.time",
        "uuid.uuid1",
        "uuid.uuid4",
        "uuid1",
        "uuid4",
        "random.random",
        "random.randint",
        "os.getenv",
        "open",
        "requests.get",
        "requests.post",
        "socket.socket",
    }
)

FORBIDDEN_MODULE_PREFIXES = (
    "boto3",
    "django.db",
    "httpx",
    "os",
    "pathlib",
    "requests",
    "socket",
    "subprocess",
    "urllib",
)
FORBIDDEN_IMPORT_PREFIXES = FORBIDDEN_MODULE_PREFIXES


def ambient_dependencies(handler: Callable[..., object]) -> tuple[str, ...]:
    """Every ambient dependency `handler` can reach, directly or through its own helpers.

    Domain behavior is not one function: a handler that delegates its clock read
    to a private helper is exactly as nondeterministic as one that inlines it.
    The traversal in `callgraph` follows calls into functions the handler's own
    package defines and stops at the package boundary, because adapters are
    where ambient access is legitimate. This function only decides which of
    those reaches are forbidden.
    """

    violations: set[str] = set()
    for reach in walk_reachable(handler, do_not_import=FORBIDDEN_IMPORT_PREFIXES):
        if reach.kind is ReachKind.UNREADABLE_SOURCE:
            violations.add(UNREADABLE)
        elif reach.kind is ReachKind.IMPORT:
            if reach.name.startswith(FORBIDDEN_IMPORT_PREFIXES):
                violations.add(reach.name)
        elif reach.kind is ReachKind.UNRESOLVED:
            if reach.name in FORBIDDEN_SPELLINGS:
                violations.add(reach.name)
        elif reach.identity in DYNAMIC_DISPATCH:
            violations.add(reach.identity)
        elif reach.module.startswith(FORBIDDEN_MODULE_PREFIXES):
            violations.add(reach.module)
        elif reach.identity in FORBIDDEN_TARGETS:
            violations.add(reach.identity)
    return tuple(sorted(violations))
