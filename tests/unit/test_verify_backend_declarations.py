from __future__ import annotations

from backend_platform.management.commands import verify_backend_declarations as module


def test_verify_backend_declarations_defaults_to_generic_checks(monkeypatch) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    monkeypatch.setattr(
        module,
        "call_command",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    monkeypatch.setattr(
        module,
        "require_postgres_major",
        lambda: (_ for _ in ()).throw(AssertionError("PostgreSQL check was not opt-in")),
    )

    module.Command().handle(require_postgres_major=False)

    assert calls == [
        (("check",), {}),
        (("makemigrations",), {"check": True, "dry_run": True}),
    ]


def test_verify_backend_declarations_can_explicitly_require_postgres_major(monkeypatch) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    monkeypatch.setattr(
        module,
        "call_command",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    postgres_major_calls: list[bool] = []
    monkeypatch.setattr(
        module,
        "require_postgres_major",
        lambda: postgres_major_calls.append(True) or 17,
    )

    module.Command().handle(require_postgres_major=True)

    assert postgres_major_calls == [True]
    assert calls == [
        (("check",), {}),
        (("makemigrations",), {"check": True, "dry_run": True}),
    ]
