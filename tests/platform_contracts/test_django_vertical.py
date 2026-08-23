from __future__ import annotations

from datetime import UTC, datetime

import pytest
from backend_platform.audit.contracts import AuditEvent, AuditSubject
from backend_platform.audit.sinks import capture_audit_events, iter_audit_sinks

pytestmark = pytest.mark.integration


def test_installed_platform_exposes_its_health_contract(client) -> None:
    response = client.get("/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "backend-platform"}


def test_side_effect_capture_is_scoped_and_observes_the_emitted_event() -> None:
    event = AuditEvent(
        event_key="documents.created",
        occurred_at=datetime(2026, 1, 2, tzinfo=UTC),
        subject=AuditSubject(domain="documents", entity_type="document", entity_id="doc-1"),
    )

    with capture_audit_events() as captured:
        sinks = iter_audit_sinks()
        assert len(sinks) == 2
        for sink in sinks:
            sink.record(event)

    assert captured == [event]
    assert len(iter_audit_sinks()) == 1
