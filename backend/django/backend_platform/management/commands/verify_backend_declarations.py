from __future__ import annotations

from django.core.management import call_command
from django.core.management.base import BaseCommand

from backend_platform.management.commands.require_postgres_major import (
    require_postgres_major,
)


class Command(BaseCommand):
    help = "Run startup and migration-declaration checks; PostgreSQL validation is opt-in."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--require-postgres-major",
            action="store_true",
            help="Also require the configured PostgreSQL major version.",
        )

    def handle(self, *args: object, **options: object) -> None:
        require_postgres = bool(options.pop("require_postgres_major", False))
        del args, options
        call_command("check")
        call_command("makemigrations", check=True, dry_run=True)
        if require_postgres:
            actual = require_postgres_major()
            self.stdout.write(
                self.style.SUCCESS(f"Backend declarations and PostgreSQL {actual} verified.")
            )
            return
        self.stdout.write(self.style.SUCCESS("Backend declarations verified."))
