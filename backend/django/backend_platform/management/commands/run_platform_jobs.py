from __future__ import annotations

from django.core.management.base import BaseCommand

from backend_platform.jobs import run_pending_jobs


class Command(BaseCommand):
    help = "Run pending backend platform jobs."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args: object, **options: object) -> None:
        raw_limit = options.get("limit")
        limit = raw_limit if isinstance(raw_limit, int) else 100
        processed = run_pending_jobs(limit=limit)
        self.stdout.write(self.style.SUCCESS(f"Processed {processed} platform job(s)."))
