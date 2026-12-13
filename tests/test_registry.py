"""Registry rules, the pull request 17 seed, and append-only checks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from auregistry.canonical import canonical_bytes, sha256_hex
from auregistry.model import RegistryError, entry_body, parse_chain, seal, verify_entries
from auregistry.registry import Registry, assert_append_only, check_stamps
from auregistry.seed import seed_historical
from auregistry.signals import PublishedData, commit_signals, reveal_signals

ROOT = Path(__file__).resolve().parents[1]
CREATED = "2026-12-13T19:45:00Z"


def prereg(**overrides):
    payload = {
        "name": "Example",
        "strategy_id": "example",
        "code": {
            "repo": "https://example.test/repo",
            "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "sha256": "a" * 64,
            "path": "strategy.py",
        },
        "parameters": {"grid": [{}]},
        "n_variants": 1,
        "universe": {"symbols": 1},
        "cost_model": {"bps_per_side": 10},
        "windows": {
            "train": {"start": "2020-01-01", "end_exclusive": "2024-01-01"},
            "holdout": {
                "universe_id": "universe",
                "start": "2024-01-01",
                "end": "2024-06-01",
                "study_id": "study",
            },
        },
        "metrics": ["sharpe"],
        "null_model": {"name": "shuffle", "seeds": 10},
        "multiple_testing": {"method": "bonferroni", "family_size": 1},
        "decay_rule": None,
    }
    payload.update(overrides)
    return payload


def result(prereg_id, **overrides):
    payload = {
        "preregistration_id": prereg_id,
        "data_hash": "b" * 40,
        "data_hash_kind": "git_commit",
        "code_commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "metrics": {"sharpe": 0.1},
        "status": "no_edge",
    }
    payload.update(overrides)
    return payload


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.id().replace(".", "_"))
        # unittest id is not a path; use a real temp dir under /tmp
        import tempfile

        self.dir = Path(tempfile.mkdtemp())
        self.reg = Registry(self.dir / "registry")

    def test_edit_breaks_the_chain(self):
        self.reg.add_note({"topic": "hello", "text": "one"}, created_at=CREATED)
        self.reg.add_note({"topic": "hello", "text": "two"}, created_at=CREATED)
        raw = bytearray(self.reg.raw())
        # Flip a payload byte inside the first line without resigning it.
        raw[raw.index(b"one")] = ord("X")
        with self.assertRaises(RegistryError):
            verify_entries(parse_chain(bytes(raw)))

    def test_append_only_rejects_a_changed_prefix(self):
        self.reg.add_note({"topic": "hello", "text": "one"}, created_at=CREATED)
        base = self.reg.raw()
        self.reg.add_note({"topic": "hello", "text": "two"}, created_at=CREATED)
        assert_append_only(base, self.reg.raw())
        tampered = bytearray(self.reg.raw())
        tampered[tampered.index(b"one")] = ord("Y")
        with self.assertRaises(RegistryError):
            assert_append_only(base, bytes(tampered))

    def test_resealed_trial_count_is_rejected(self):
        self.reg.preregister(prereg(), created_at=CREATED, entry_id="p1")
        entries = self.reg.entries()
        body = {key: entries[0][key] for key in entries[0] if key != "entry_hash"}
        body["trial_count"] = 99
        forged = seal(body)
        line = canonical_bytes(forged) + b"\n"
        with self.assertRaises(RegistryError):
            verify_entries(parse_chain(line))

    def test_grid_and_explicit_trials_both_count(self):
        payload = prereg(parameters={"grid": [{"a": 1}, {"a": 2}, {"a": 3}]}, n_variants=3)
        self.reg.preregister(payload, created_at=CREATED)
        self.reg.add_trial(
            {"n_variants": 2, "reason": "two abandoned settings"},
            created_at=CREATED,
        )
        self.assertEqual(self.reg.summary()["trial_count"], 5)

    def test_shared_holdout_is_consumed_once_and_a_later_one_is_flagged(self):
        self.reg.preregister(prereg(strategy_id="a", name="A"), created_at=CREATED, entry_id="a")
        self.reg.preregister(prereg(strategy_id="b", name="B"), created_at=CREATED, entry_id="b")
        self.reg.add_result(result("a"), created_at=CREATED, entry_id="a-result")
        self.reg.add_result(result("b"), created_at=CREATED, entry_id="b-result")
        holdouts = [entry for entry in self.reg.entries() if entry["type"] == "holdout"]
        self.assertEqual(len(holdouts), 1)
        self.assertFalse(holdouts[0]["payload"]["reuse"])
        self.assertEqual(holdouts[0]["payload"]["preregistration_ids"], ["a", "b"])
        second = [entry for entry in self.reg.entries() if entry["id"] == "b-result"][0]
        self.assertFalse(second["payload"]["holdout_reuse"])
        self.assertEqual(second["payload"]["holdout_consumption_id"], holdouts[0]["id"])

        self.reg.preregister(prereg(strategy_id="c", name="C"), created_at=CREATED, entry_id="c")
        self.reg.add_result(result("c", status="no_edge"), created_at=CREATED, entry_id="c-result")
        flagged = [entry for entry in self.reg.entries() if entry["type"] == "holdout"]
        self.assertEqual(len(flagged), 2)
        self.assertTrue(flagged[1]["payload"]["reuse"])
        self.assertEqual(flagged[1]["payload"]["preregistration_ids"], ["c"])
        self.assertTrue(
            [entry for entry in self.reg.entries() if entry["id"] == "c-result"][0]["payload"][
                "holdout_reuse"
            ]
        )

    def test_decay_follows_the_rule_and_does_not_delete(self):
        rule = {
            "metric": "rolling_oos_sharpe",
            "threshold": 0.0,
            "comparison": "lt",
            "from_status": "live",
            "to_status": "decayed",
        }
        self.reg.preregister(
            prereg(decay_rule=rule, initial_status="live"),
            created_at=CREATED,
            entry_id="live-one",
        )
        with self.assertRaises(RegistryError):
            self.reg.add_decay(
                {
                    "preregistration_id": "live-one",
                    "metric": "rolling_oos_sharpe",
                    "observed": 0.4,
                    "threshold": 0.0,
                    "comparison": "lt",
                },
                created_at=CREATED,
            )
        before = self.reg.raw()
        self.reg.add_decay(
            {
                "preregistration_id": "live-one",
                "metric": "rolling_oos_sharpe",
                "observed": -0.2,
                "threshold": 0.0,
                "comparison": "lt",
            },
            created_at=CREATED,
        )
        self.assertTrue(self.reg.raw().startswith(before))
        self.assertEqual(self.reg.summary()["status"]["live-one"], "decayed")
        self.assertEqual(self.reg.entries()[0]["payload"]["name"], "Example")

    def test_correction_appends_and_leaves_the_old_line(self):
        self.reg.add_note({"topic": "sharpe", "text": "1.2"}, created_at=CREATED, entry_id="n1")
        original = self.reg.raw()
        self.reg.add_correction(
            {"corrects": "n1", "reason": "the figure was 0.2", "replacement": {"text": "0.2"}},
            created_at=CREATED,
        )
        self.assertTrue(self.reg.raw().startswith(original))
        self.assertEqual(self.reg.entries()[0]["payload"]["text"], "1.2")
        self.assertEqual(self.reg.entries()[1]["payload"]["corrects"], "n1")

    def test_signal_commit_then_reveal_and_a_mismatch_stays_on_the_log(self):
        spec = {
            "kind": "series_decile",
            "params": {"mode": "long_short"},
        }
        self.reg.preregister(
            prereg(signal_spec=spec, initial_status="live", strategy_id="decile"),
            created_at=CREATED,
            entry_id="decile",
        )
        data = self.dir / "data"
        _write_fixture(data)
        published = PublishedData.from_dir(data)
        first = commit_signals(self.reg, "2026-12-15", published, created_at=CREATED)
        again = commit_signals(self.reg, "2026-12-15", published, created_at=CREATED)
        self.assertEqual([entry["id"] for entry in first], [entry["id"] for entry in again])
        reveal_signals(
            self.reg,
            "2026-12-15",
            published,
            returns={"AAA": 0.01, "BBB": -0.02, "CCC": 0.03},
            created_at=CREATED,
        )
        reveal = [entry for entry in self.reg.entries() if entry["type"] == "signal_reveal"][0]
        self.assertTrue(reveal["payload"]["matched"])
        self.assertIsNotNone(reveal["payload"]["score"])

        # A second day, then the published file changes before the reveal.
        commit_signals(self.reg, "2026-12-16", published, created_at=CREATED)
        changed = json.loads((data / "series" / "AAA.json").read_text(encoding="utf-8"))
        changed[1]["avg_score"] = 0.9
        (data / "series" / "AAA.json").write_text(json.dumps(changed), encoding="utf-8")
        reveal_signals(self.reg, "2026-12-16", PublishedData.from_dir(data), created_at=CREATED)
        second = [entry for entry in self.reg.entries() if entry["type"] == "signal_reveal"][-1]
        self.assertFalse(second["payload"]["matched"])
        self.assertEqual(self.reg.summary()["status"]["decile"], "live")


class SeedTests(unittest.TestCase):
    def test_seed_records_the_fourteen_failures_and_consumes_the_holdout(self):
        import tempfile

        reg = Registry(Path(tempfile.mkdtemp()) / "registry")
        seed_historical(reg, CREATED)
        summary = reg.summary()
        self.assertEqual(summary["trial_count"], 25)
        strategies = [
            entry for entry in reg.entries() if entry["type"] == "preregistration"
        ]
        results = [entry for entry in reg.entries() if entry["type"] == "result"]
        self.assertEqual(len(strategies), 14)
        self.assertEqual(len(results), 14)
        self.assertTrue(all(entry["registered_after_the_fact"] for entry in reg.entries()))
        self.assertTrue(all(entry["payload"]["status"] == "no_edge" for entry in results))
        self.assertEqual(
            {entry["payload"]["metrics"]["verdict"] for entry in results},
            {"No edge"},
        )
        holdouts = [entry for entry in reg.entries() if entry["type"] == "holdout"]
        self.assertEqual(len(holdouts), 1)
        holdout = holdouts[0]["payload"]
        self.assertFalse(holdout["reuse"])
        self.assertEqual(holdout["start"], "2026-06-10")
        self.assertEqual(holdout["end"], "2026-12-10")
        self.assertEqual(len(holdout["preregistration_ids"]), 14)
        by_id = {
            entry["payload"]["preregistration_id"].removeprefix("pr17-"): entry
            for entry in results
        }
        self.assertAlmostEqual(by_id["sector_rotation"]["payload"]["metrics"]["holdout"]["sharpe"], -0.08884)
        self.assertIsNone(by_id["contributor_follow"]["payload"]["metrics"]["holdout"]["sharpe"])
        self.assertEqual(by_id["sector_rotation"]["payload"]["data_hash"], "2e776c1a71ee3197d72d1aba02f0eb5857077f48")
        note = reg.entries()[-1]["payload"]
        self.assertEqual(note["ledger"]["cost_index"]["reports_lexicon"], 622423)
        self.assertEqual(note["ledger"]["cost_index"]["reports_metered"], 0)
        self.assertIn("99.6073", note["ledger"]["cost_index"]["note"])
        self.assertEqual(summary["status"]["pr17-sector_rotation"], "no_edge")

    def test_committed_chain_matches_the_seeder(self):
        committed = Registry(ROOT / "registry")
        if not committed.chain_path.exists():
            self.fail("registry/chain.jsonl is missing")
        created = committed.entries()[0]["created_at"]
        import tempfile

        fresh = Registry(Path(tempfile.mkdtemp()) / "registry")
        seed_historical(fresh, created)
        self.assertEqual(fresh.raw(), committed.raw())
        check_stamps(committed.root, committed.entries())


def _write_fixture(root: Path) -> None:
    series = root / "series"
    series.mkdir(parents=True)
    daily = []
    for offset in range(50):
        day = offset + 1
        daily.append(
            {
                "date": f"2026-10-{day:02d}" if day <= 31 else f"2026-11-{day - 31:02d}",
                "avg_score": 0.01 * ((offset % 5) - 2),
                "ticker_count": 3,
                "report_count": 3,
            }
        )
    (root / "daily_market.json").write_text(json.dumps(daily), encoding="utf-8")
    as_of = daily[-1]["date"]
    scores = {"AAA": 0.8, "BBB": 0.1, "CCC": -0.4}
    for symbol, score in scores.items():
        rows = [{"date": as_of, "avg_score": score, "count": 1}]
        # A second row keeps the mismatch test from depending on a one-element file.
        rows.append({"date": "2026-10-01", "avg_score": 0.0, "count": 1})
        (series / f"{symbol}.json").write_text(json.dumps(rows), encoding="utf-8")


class StampFormatTests(unittest.TestCase):
    def test_entry_body_round_trip(self):
        body = entry_body(
            seq=1,
            entry_id="note-000001",
            entry_type="note",
            created_at=CREATED,
            registered_after_the_fact=False,
            prev_hash="0" * 64,
            trial_count=0,
            payload={"topic": "t"},
        )
        full = seal(body)
        self.assertEqual(len(full["entry_hash"]), 64)
        line = canonical_bytes(full) + b"\n"
        self.assertEqual(parse_chain(line)[0]["id"], "note-000001")


if __name__ == "__main__":
    unittest.main()
