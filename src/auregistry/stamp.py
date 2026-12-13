"""OpenTimestamps stamps of the chain head.

`ots stamp` submits the head file to the public calendars. The .ots file in
git is a commitment. Until `ots upgrade` pulls a Bitcoin attestation, the
stamp is pending and is not yet a Bitcoin time proof.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from auregistry.canonical import GENESIS
from auregistry.model import RegistryError
from auregistry.registry import Registry


def stamp_head(registry: Registry) -> Path:
    ots = _ots_bin()
    head = registry.head()
    if head == GENESIS:
        raise RegistryError("cannot stamp an empty chain")
    registry.stamp_dir.mkdir(parents=True, exist_ok=True)
    head_path = registry.stamp_dir / f"{head}.head"
    body = (head + "\n").encode("ascii")
    if head_path.exists() and head_path.read_bytes() != body:
        raise RegistryError(f"{head_path.name} does not match the chain head")
    if not head_path.exists():
        head_path.write_bytes(body)
    ots_path = Path(str(head_path) + ".ots")
    if ots_path.exists():
        return ots_path
    result = subprocess.run(
        [ots, "stamp", str(head_path)],
        capture_output=True,
        text=True,
    )
    if not ots_path.exists():
        detail = (result.stderr or result.stdout or "").strip()
        raise RegistryError(f"ots stamp did not write a proof: {detail}")
    return ots_path


def upgrade_stamps(registry: Registry) -> list[Path]:
    ots = _ots_bin()
    changed: list[Path] = []
    for ots_path in sorted(registry.stamp_dir.glob("*.head.ots")):
        before = ots_path.read_bytes()
        subprocess.run([ots, "upgrade", str(ots_path)], capture_output=True, text=True)
        if ots_path.exists() and ots_path.read_bytes() != before:
            changed.append(ots_path)
    return changed


def _ots_bin() -> str:
    path = shutil.which("ots")
    if path is None:
        local = Path.home() / ".local" / "bin" / "ots"
        if local.is_file():
            return str(local)
        raise RegistryError(
            "ots is not on PATH. Install opentimestamps-client, which is free."
        )
    return path
