from __future__ import annotations

import time

from django.core.management.base import BaseCommand

from backend_platform.jobs import run_pending_jobs


class Command(BaseCommand):
    help = "Continuously run backend platform jobs."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--batch-size", type=int, default=50)
        parser.add_argument("--poll-seconds", type=float, default=1.5)

    def handle(self, *args: object, **options: object) -> None:
        raw_batch_size = options.get("batch_size")
        raw_poll_seconds = options.get("poll_seconds")
        batch_size = raw_batch_size if isinstance(raw_batch_size, int) else 50
        poll_seconds = raw_poll_seconds if isinstance(raw_poll_seconds, (int, float)) else 1.5

        self.stdout.write(self.style.SUCCESS("Platform worker started."))
        while True:
            processed = run_pending_jobs(limit=batch_size)
            if processed == 0:
                time.sleep(poll_seconds)
