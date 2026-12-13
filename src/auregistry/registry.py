"""Append entries to registry/chain.jsonl and read them back."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from auregistry.canonical import GENESIS, canonical_bytes, is_hex, sha256_hex
from auregistry.model import (
    RegistryError,
    State,
    covered_preregistrations,
    parse_chain,
    prepare,
    trial_increment,
    verify_entries,
    entry_body,
    seal,
)

__all__ = ["Registry", "RegistryError"]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Registry:
    def __init__(self, root: str | Path = "registry"):
        self.root = Path(root)
        self.chain_path = self.root / "chain.jsonl"
        self.stamp_dir = self.root / "stamps"

    def raw(self) -> bytes:
        if not self.chain_path.exists():
            return b""
        return self.chain_path.read_bytes()

    def entries(self) -> list[dict[str, Any]]:
        return parse_chain(self.raw())

    def verify(self) -> State:
        return verify_entries(self.entries())

    def head(self) -> str:
        entries = self.entries()
        if not entries:
            return GENESIS
        return entries[-1]["entry_hash"]

    def summary(self) -> dict[str, Any]:
        state = self.verify()
        return {
            "entries": len(state.by_id),
            "trial_count": state.trial_count,
            "status": dict(state.status),
            "holdouts": [
                {
                    "id": entry["id"],
                    "universe_id": entry["payload"]["universe_id"],
                    "start": entry["payload"]["start"],
                    "end": entry["payload"]["end"],
                    "study_id": entry["payload"]["study_id"],
                    "reuse": entry["payload"]["reuse"],
                    "preregistration_ids": entry["payload"]["preregistration_ids"],
                }
                for entry in state.holdouts.values()
            ],
            "head": self.head(),
        }

    def preregister(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "preregistration",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_result(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "result",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_trial(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "trial",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_decay(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "decay",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_correction(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "correction",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_note(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "note",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_signal_commit(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "signal_commit",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def add_signal_reveal(
        self,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        return self.append(
            "signal_reveal",
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created_at,
            entry_id=entry_id,
        )

    def append(
        self,
        entry_type: str,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool = False,
        created_at: str | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise RegistryError("payload must be an object")
        state = self.verify()
        extra = prepare(state, entry_type, payload)
        created = created_at or utc_now()
        if not _timestamp(created):
            raise RegistryError("created_at must be YYYY-MM-DDTHH:MM:SSZ")
        built: list[dict[str, Any]] = []
        entry = self._build(
            state,
            entry_type,
            payload,
            registered_after_the_fact=registered_after_the_fact,
            created_at=created,
            entry_id=entry_id,
            prev_hash=None,
        )
        built.append(entry)
        plan = extra.get("new_holdout")
        if plan is not None:
            window = plan["window"]
            holdout_payload = {
                "universe_id": window["universe_id"],
                "start": window["start"],
                "end": window["end"],
                "study_id": window["study_id"],
                "reuse": plan["reuse"],
                "preregistration_ids": covered_preregistrations(state, window, plan["prior"]),
                "triggered_by_result_id": entry["id"],
            }
            # A result does not add a pre-registration, so the id list is the
            # same before the result line is applied.
            built.append(
                self._build(
                    state,
                    "holdout",
                    holdout_payload,
                    registered_after_the_fact=registered_after_the_fact,
                    created_at=created,
                    entry_id=None,
                    prev_hash=entry["entry_hash"],
                    seq_offset=1,
                )
            )
        blob = b"".join(canonical_bytes(item) + b"\n" for item in built)
        verify_entries(parse_chain(self.raw() + blob))
        self.root.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        fd = os.open(self.chain_path, flags, 0o644)
        try:
            os.write(fd, blob)
        finally:
            os.close(fd)
        self.verify()
        return entry

    def _build(
        self,
        state: State,
        entry_type: str,
        payload: dict[str, Any],
        *,
        registered_after_the_fact: bool,
        created_at: str,
        entry_id: str | None,
        prev_hash: str | None,
        seq_offset: int = 0,
    ) -> dict[str, Any]:
        seq = len(state.by_id) + 1 + seq_offset
        if entry_id is None:
            entry_id = f"{entry_type}-{seq:06d}"
        if entry_id in state.by_id:
            raise RegistryError(f"id {entry_id} already exists")
        if prev_hash is None:
            prev_hash = GENESIS if seq == 1 else self.entries()[-1]["entry_hash"]
        body = entry_body(
            seq=seq,
            entry_id=entry_id,
            entry_type=entry_type,
            created_at=created_at,
            registered_after_the_fact=registered_after_the_fact,
            prev_hash=prev_hash,
            trial_count=state.trial_count + trial_increment(entry_type, payload),
            payload=payload,
        )
        return seal(body)


def assert_append_only(base: bytes, current: bytes) -> None:
    """Current chain bytes must keep every base line unchanged."""
    if base and not base.endswith(b"\n"):
        raise RegistryError("base chain does not end with a newline")
    if current and not current.endswith(b"\n"):
        raise RegistryError("chain does not end with a newline")
    if not current.startswith(base):
        raise RegistryError("existing chain lines were modified or deleted")
    rest = current[len(base) :]
    if rest:
        parse_chain(base + rest)


def check_stamps(root: Path, entries: list[dict[str, Any]]) -> list[str]:
    """Return human-readable stamp notes. Raise if a stamp does not match the chain.

    This check is offline. It proves the stamped file is still a chain head
    that appears in the log. It does not prove Bitcoin time. Use the OpenTimestamps
    client for that.
    """
    notes: list[str] = []
    stamp_dir = root / "stamps"
    if not stamp_dir.exists():
        raise RegistryError("registry/stamps is missing")
    hashes = {entry["entry_hash"] for entry in entries}
    ots_files = sorted(stamp_dir.glob("*.head.ots"))
    if not ots_files:
        raise RegistryError("no OpenTimestamps stamp of a chain head is present")
    for ots_path in ots_files:
        head_path = Path(str(ots_path)[: -len(".ots")])
        if head_path.suffix != ".head":
            raise RegistryError(f"{ots_path.name} is not next to a .head file")
        if not head_path.exists():
            raise RegistryError(f"missing {head_path.name}")
        head_bytes = head_path.read_bytes()
        if not head_bytes.endswith(b"\n"):
            raise RegistryError(f"{head_path.name} must end with a newline")
        head = head_bytes[:-1].decode("ascii")
        if not is_hex(head, 64) or head not in hashes:
            raise RegistryError(f"{head_path.name} is not a chain entry hash")
        if head_path.name != f"{head}.head":
            raise RegistryError(f"{head_path.name} does not match its contents")
        digest = stamped_digest(ots_path.read_bytes())
        if digest != sha256_hex(head_bytes):
            raise RegistryError(f"{ots_path.name} does not commit to {head_path.name}")
        notes.append(f"{ots_path.name} commits to chain head {head}")
    return notes


def stamped_digest(ots_bytes: bytes) -> str:
    """Read the SHA-256 file digest from a detached OpenTimestamps proof.

    Detached proofs start with the magic header, a version byte, the file
    hash operation, and the raw digest. SHA-256 is tag 0x08 followed by 32
    bytes. Pending and upgraded proofs both keep that digest at the front.
    """
    magic = b"\x00OpenTimestamps\x00\x00Proof\x00\xbf\x89\xe2\xe8\x84\xe8\x92\x94"
    if not ots_bytes.startswith(magic):
        raise RegistryError("stamp is not a detached OpenTimestamps proof")
    cursor = len(magic)
    if cursor >= len(ots_bytes):
        raise RegistryError("stamp header is truncated")
    # Major version byte.
    cursor += 1
    if cursor >= len(ots_bytes) or ots_bytes[cursor] != 0x08:
        raise RegistryError("stamp file hash is not SHA-256")
    cursor += 1
    digest = ots_bytes[cursor : cursor + 32]
    if len(digest) != 32:
        raise RegistryError("stamp digest is truncated")
    return digest.hex()


def _timestamp(value: str) -> bool:
    if len(value) != 20 or not value.endswith("Z") or value[10] != "T":
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True
