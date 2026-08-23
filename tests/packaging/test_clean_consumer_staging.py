from __future__ import annotations

from pathlib import Path

from scripts.distribution_audit.consumer import clean_subprocess_environment, stage_consumer


def test_clean_consumer_staging_contains_only_the_external_example(tmp_path: Path) -> None:
    staged = stage_consumer(tmp_path / "consumer")

    assert (staged / "manage.py").is_file()
    assert (staged / "config" / "settings.py").is_file()
    assert (staged / "_wheel_consumer_probe.py").is_file()
    assert (staged / "probe_authentication.py").is_file()
    assert (staged / "probe_impersonation.py").is_file()
    assert (staged / "_wheel_consumer_saml_probe.py").is_file()
    assert (staged / "_wheel_consumer_idp_cert.pem").is_file()
    assert "sys.path" not in (staged / "manage.py").read_text(encoding="utf-8")
    assert not (staged / "backend").exists()
    assert not (staged / "tests").exists()


def test_clean_consumer_environment_removes_python_checkout_leakage() -> None:
    environment = clean_subprocess_environment(
        {
            "PYTHONPATH": "checkout/backend/django",
            "PYTHONHOME": "checkout",
            "PYTHONUSERBASE": "user-site",
            "VIRTUAL_ENV": "old-venv",
            "DJANGO_SETTINGS_MODULE": "checkout.settings",
            "IDENTITY_PROVIDER_RUNTIME_MODE": "enabled",
            "IDENTITY_PROVIDER_ADAPTER": "checkout.adapter",
            "KEEP_ME": "1",
        }
    )

    assert all(
        key not in environment
        for key in (
            "PYTHONPATH",
            "PYTHONHOME",
            "PYTHONUSERBASE",
            "VIRTUAL_ENV",
            "DJANGO_SETTINGS_MODULE",
            "IDENTITY_PROVIDER_RUNTIME_MODE",
            "IDENTITY_PROVIDER_ADAPTER",
        )
    )
    assert environment["PYTHONNOUSERSITE"] == "1"
    assert environment["KEEP_ME"] == "1"
