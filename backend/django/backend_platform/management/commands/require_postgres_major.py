from __future__ import annotations

import os

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


def require_postgres_major() -> int:
    required = int(os.environ.get("REQUIRED_POSTGRES_MAJOR", "17"))
    with connection.cursor() as cursor:
        cursor.execute("SHOW server_version_num")
        row = cursor.fetchone()
    if row is None:
        raise CommandError("PostgreSQL did not report server_version_num.")
    actual = int(str(row[0])) // 10000
    if actual != required:
        raise CommandError(
            f"PostgreSQL {required} is required; connected server is major {actual}."
        )
    return actual


class Command(BaseCommand):
    help = "Fail unless the application database uses the required PostgreSQL major version."

    def handle(self, *args: object, **options: object) -> None:
        del args, options
        actual = require_postgres_major()
        self.stdout.write(self.style.SUCCESS(f"PostgreSQL {actual} verified."))
