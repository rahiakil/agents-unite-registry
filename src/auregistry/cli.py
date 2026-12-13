"""Command line for the registry.

Examples:

  auregistry verify --against origin/main
  auregistry preregister --spec spec.json
  auregistry result --spec result.json
  auregistry summary
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from auregistry.model import RegistryError
from auregistry.registry import Registry, assert_append_only, check_stamps
from auregistry.seed import seed_historical
from auregistry.signals import PublishedData, commit_signals, reveal_signals
from auregistry.stamp import stamp_head, upgrade_stamps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="auregistry")
    parser.add_argument("--root", default="registry", help="directory that holds chain.jsonl")
    sub = parser.add_subparsers(dest="cmd", required=True)

    verify = sub.add_parser("verify", help="check the hash chain, stamps, and optional append-only base")
    verify.add_argument("--against", help="git ref; existing lines must be unchanged")

    sub.add_parser("summary", help="print trial count, status, and holdouts")

    for name, help_text in (
        ("preregister", "append a pre-registration"),
        ("result", "append a result bound to a pre-registration"),
        ("trial", "count an attempted variant that is not a full pre-registration"),
        ("decay", "append a rule-based status change"),
        ("correct", "append a correction; the old line stays"),
        ("note", "append a note"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        _spec_args(cmd)

    seed = sub.add_parser("seed", help="record the pull request 17 strategies after the fact")
    seed.add_argument("--created-at", required=True, help="YYYY-MM-DDTHH:MM:SSZ, the registry record time")

    sub.add_parser("stamp", help="OpenTimestamps-stamp the chain head if it has no stamp yet")
    sub.add_parser("upgrade-stamps", help="upgrade .ots files once Bitcoin has confirmed them")

    signals = sub.add_parser("signals", help="commit or reveal daily signals for live strategies")
    signals_sub = signals.add_subparsers(dest="signals_cmd", required=True)
    for name in ("commit", "reveal"):
        cmd = signals_sub.add_parser(name)
        cmd.add_argument("--date", required=True, help="session date YYYY-MM-DD")
        cmd.add_argument("--data-dir", help="local published graph JSON; default is the public site")
        cmd.add_argument("--created-at")
        if name == "reveal":
            cmd.add_argument("--returns", help="JSON object of symbol to session return")

    args = parser.parse_args(argv)
    try:
        return _run(args)
    except RegistryError as exc:
        for line in exc.errors:
            print(line, file=sys.stderr)
        return 1


def _spec_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--spec", required=True, help="JSON file with the payload")
    parser.add_argument("--id")
    parser.add_argument("--created-at")
    parser.add_argument(
        "--registered-after-the-fact",
        action="store_true",
        help="this row is being recorded after the test already happened",
    )


def _run(args: argparse.Namespace) -> int:
    registry = Registry(args.root)
    if args.cmd == "verify":
        state = registry.verify()
        notes = check_stamps(registry.root, registry.entries())
        if args.against:
            assert_append_only(_git_chain(args.against), registry.raw())
        print(f"ok entries={len(state.by_id)} trials={state.trial_count} head={registry.head()}")
        for note in notes:
            print(note)
        return 0
    if args.cmd == "summary":
        print(json.dumps(registry.summary(), indent=2, sort_keys=True))
        return 0
    if args.cmd == "seed":
        seed_historical(registry, args.created_at)
        summary = registry.summary()
        print(f"seeded entries={summary['entries']} trials={summary['trial_count']}")
        return 0
    if args.cmd == "stamp":
        path = stamp_head(registry)
        print(path)
        return 0
    if args.cmd == "upgrade-stamps":
        changed = upgrade_stamps(registry)
        if not changed:
            print("no stamp upgraded")
        for path in changed:
            print(path)
        return 0
    if args.cmd == "signals":
        published = (
            PublishedData.from_dir(args.data_dir) if args.data_dir else PublishedData.fetch()
        )
        if args.signals_cmd == "commit":
            written = commit_signals(
                registry, args.date, published, created_at=args.created_at
            )
        else:
            returns = None
            if args.returns:
                returns = json.loads(Path(args.returns).read_text(encoding="utf-8"))
            written = reveal_signals(
                registry,
                args.date,
                published,
                returns=returns,
                created_at=args.created_at,
            )
        if not written:
            print("nothing new")
            return 0
        for entry in written:
            print(entry["id"], entry["entry_hash"])
        return 0
    payload = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    method = {
        "preregister": registry.preregister,
        "result": registry.add_result,
        "trial": registry.add_trial,
        "decay": registry.add_decay,
        "correct": registry.add_correction,
        "note": registry.add_note,
    }[args.cmd]
    entry = method(
        payload,
        registered_after_the_fact=args.registered_after_the_fact,
        created_at=args.created_at,
        entry_id=args.id,
    )
    print(entry["id"], entry["entry_hash"])
    return 0


def _git_chain(ref: str) -> bytes:
    probe = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", ref],
        capture_output=True,
    )
    if probe.returncode != 0:
        raise RegistryError(f"git ref {ref} does not exist")
    shown = subprocess.run(
        ["git", "show", f"{ref}:registry/chain.jsonl"],
        capture_output=True,
    )
    if shown.returncode != 0:
        err = shown.stderr.decode("utf-8", errors="replace")
        if "does not exist" in err or "exists on disk" in err:
            return b""
        raise RegistryError(err.strip() or f"could not read {ref}:registry/chain.jsonl")
    return shown.stdout


def load_spec(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
