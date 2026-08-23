"""Read text resources from installable runtime package roots."""

from __future__ import annotations

import zipfile


def read_runtime_text_resources(
    archive: zipfile.ZipFile,
    members: tuple[str, ...],
    runtime_roots: frozenset[str],
) -> dict[str, str]:
    """Decode every textual runtime member without trusting its suffix."""

    resources: dict[str, str] = {}
    for name in members:
        if name.split("/", 1)[0] not in runtime_roots or name.endswith(".py"):
            continue
        content = archive.read(name)
        if b"\0" in content:
            continue
        try:
            resources[name] = content.decode("utf-8")
        except UnicodeDecodeError:
            continue
    return resources
