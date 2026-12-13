"""Register the 14 strategies from agents-unite-graph pull request 17.

These rows are registered_after_the_fact. The tests had already been run
and the results published before this registry existed. The created_at
field is when the registry recorded them, not when the test was designed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from auregistry.canonical import canonical_bytes, sha256_hex
from auregistry.model import RegistryError
from auregistry.registry import Registry

CODE_REPO = "https://github.com/rahiakil/agents-unite-graph"
CODE_COMMIT = "72d694fe7f25b61bcc3dc5a9be766086b01be77f"
PR_HEAD = "9229a0deefdbbf4b0dca7d7a362beda9ecc12af0"
CODE_TREE = "820eabe25fcc3c359e3e7e8bdc73d81379f7705b"
PULL_REQUEST = "https://github.com/rahiakil/agents-unite-graph/pull/17"

LEDGER_REPO = "https://github.com/rahiakil/agents-unite"
LEDGER_COMMIT = "2e776c1a71ee3197d72d1aba02f0eb5857077f48"
LEDGER_READ_AT = "2026-12-10T23:52:31Z"
UNIVERSE_ID = "agents-unite:" + LEDGER_COMMIT
STUDY_ID = "pr17-sentiment-swarm"

METRICS_SHA256 = "432bbb0776a7b36ea9c0476643d122551e8b8601950a383d1074393ae2efee55"
META_SHA256 = "f361196860e5218e81d101ee2f0c4007db8fb25fa6273b5721c7a1656fdd194e"
RESULTS_SHA256 = "baec8fd24da8a81d508e7f269092565762bb6beb76e25a72cc26cef0f1074117"

# SHA-256 of each file in src/augraph/backtest at tree 820eabe25fcc3c359e3e7e8bdc73d81379f7705b.
PACKAGE_FILES = [
    ("src/augraph/backtest/__init__.py", "64664524de12f84aa438de4acb43957b0e1b26fde35fc9aadc373f4ec78d94c4"),
    ("src/augraph/backtest/metrics.py", "a081220f2a4f697bbf74b7676f00b50caa35f16a7d155a8cb975aaed2cf33b92"),
    ("src/augraph/backtest/panel.py", "3c30aeebf425b5cb6e93c7fc1ce98d8779777ea0e062d26454e7a7ee4f0a218c"),
    ("src/augraph/backtest/run.py", "75503a935a5116ea7333bcccec4abdc801165dd5baf6ce727e06f3481eb993b9"),
    ("src/augraph/backtest/split.py", "35f96658c13b4e26f713a80557c7442c1b64f70485f2051c5fd84a56ad3bb1e5"),
    ("src/augraph/backtest/strategies/__init__.py", "858c782c05eedfc5c7a7de0e8450decc7593a6474baaa414b19924c39585644c"),
    ("src/augraph/backtest/strategies/attention.py", "85db818910b8795f122e11223ee2034aabe2e75068e75b7e8867c5b2cdf7f3cf"),
    ("src/augraph/backtest/strategies/base.py", "d7d67395025c7706047ab0a263841c0a86a624a1c5a3c7842f05fcd6342de176"),
    ("src/augraph/backtest/strategies/bullish.py", "0aba97d2352332a690be5c1fe466174a3e1827edeebf242f1c6ad34079486551"),
    ("src/augraph/backtest/strategies/cluster.py", "e1924cd63a586add3b53ece1cdad8a3b31e42bce0f4dbaab08aef22bcb876461"),
    ("src/augraph/backtest/strategies/consensus.py", "41ac40f022ea2072300207a36665405ad7f6b51eed8fa4b7f838084d59539ddb"),
    ("src/augraph/backtest/strategies/contrarian.py", "d2869f4586bef22b11a7ffb50408e050c56c97adbe9f4f312c8ca66ec2629f74"),
    ("src/augraph/backtest/strategies/contributor.py", "857325dcd93c5ce75fcdd1c9dc501abf0b226af16c6d9780da243f5850f252be"),
    ("src/augraph/backtest/strategies/leadlag.py", "3600005294d6d363acd3e640d56ea6a7c40b1f6bbf80de8ef367c04e409e8eba"),
    ("src/augraph/backtest/strategies/lexicon.py", "93a402f92006c5548d899e82255f7d031b01936160b9e4b2cd8347cc8c693a2c"),
    ("src/augraph/backtest/strategies/market_timing.py", "a46d80c20555b4ee6142bff0f68d1b4cbcf10769ba59dd23e0a34fb4973fd3b3"),
    ("src/augraph/backtest/strategies/ml_logit.py", "f734e8143b5e4f45439635a0879d51bd7615ed2ac2a75cf86acfad4373b4eda4"),
    ("src/augraph/backtest/strategies/momentum.py", "328eefbebd8adc41012c7a9b7917b9e4374e31e1ac8a126392dfcb1c3299cef7"),
    ("src/augraph/backtest/strategies/sector.py", "56475474d59a5f3b69786b5600214b0d45842b24ea84cbc4b766b8795079a1ee"),
    ("src/augraph/backtest/strategies/zscore.py", "f21a9c0ddf92f92e3a4d4a1b36c079b9e9f4b3aeaab296d33fc343a3710f6cbd"),
    ("src/augraph/backtest/verdict.py", "38c1adef754c05690aaf78430b0337a97f86349830a0e787a43498d92ab521da"),
    ("src/augraph/backtest/weights.py", "a7cb556165b632814ba14a8d971f4f144ed2b4325b7f69861441140514698a61"),
]

STRATEGIES = [
    {
        "id": "bullish_decile_long",
        "name": "Bullish decile, long only",
        "path": "src/augraph/backtest/strategies/bullish.py",
        "rule": "Long the strongest bullish scores: top decile, long only.",
        "grid": [{}],
    },
    {
        "id": "bullish_decile_ls",
        "name": "Bullish decile, long/short",
        "path": "src/augraph/backtest/strategies/bullish.py",
        "rule": "Long the top sentiment decile and short the bottom decile.",
        "grid": [{}],
    },
    {
        "id": "contrarian_ls",
        "name": "Contrarian extremes",
        "path": "src/augraph/backtest/strategies/contrarian.py",
        "rule": "Fade extreme scores: long the gloomiest decile and short the brightest.",
        "grid": [{}],
    },
    {
        "id": "sentiment_momentum",
        "name": "Sentiment momentum",
        "path": "src/augraph/backtest/strategies/momentum.py",
        "rule": "Long/short the change in the rolling mean score.",
        "grid": [{"window": window} for window in (3, 5, 10)],
    },
    {
        "id": "sentiment_zscore",
        "name": "Sentiment z-score",
        "path": "src/augraph/backtest/strategies/zscore.py",
        "rule": "Long when the 60-session z-score is above a threshold and short when it is below the negative threshold.",
        "grid": [{"threshold": threshold} for threshold in (1.0, 1.5, 2.0)],
    },
    {
        "id": "consensus",
        "name": "Consensus and confidence",
        "path": "src/augraph/backtest/strategies/consensus.py",
        "rule": "Score times log of report count, with a minimum user count of 1 or 2.",
        "grid": [{"min_users": users} for users in (1, 2)],
    },
    {
        "id": "attention_spike",
        "name": "Attention after a quiet spell",
        "path": "src/augraph/backtest/strategies/attention.py",
        "rule": "Score times one minus trailing report frequency, kept only when that frequency is at or below max_freq.",
        "grid": [{"max_freq": freq} for freq in (0.25, 0.50)],
    },
    {
        "id": "sector_rotation",
        "name": "Sector rotation",
        "path": "src/augraph/backtest/strategies/sector.py",
        "rule": "Rotate across sector labels, long/short or long only. Unlabeled names are not traded.",
        "grid": [{"mode": mode} for mode in ("long_short", "long_only")],
    },
    {
        "id": "lead_lag",
        "name": "Lead and lag",
        "path": "src/augraph/backtest/strategies/leadlag.py",
        "rule": "Follow a trailing leader. The leader map is rebuilt from past returns, not from stored edges.",
        "grid": [{}],
    },
    {
        "id": "cluster_reversion",
        "name": "Cluster mean reversion",
        "path": "src/augraph/backtest/strategies/cluster.py",
        "rule": "Long a name that has lagged its trailing peers and short one that has led them.",
        "grid": [{}],
    },
    {
        "id": "market_timing_spy",
        "name": "Market timing on SPY",
        "path": "src/augraph/backtest/strategies/market_timing.py",
        "rule": "Hold SPY when the cross-sectional mean score is above its 60-session median, otherwise flat or short.",
        "grid": [{"mode": mode} for mode in ("flat", "short")],
    },
    {
        "id": "ml_logit",
        "name": "Logistic ensemble",
        "path": "src/augraph/backtest/strategies/ml_logit.py",
        "rule": "Logistic model on lagged features, refit on a walk-forward schedule, with an L2 penalty.",
        "grid": [{"l2": l2} for l2 in (0.1, 1.0)],
    },
    {
        "id": "contributor_follow",
        "name": "Contributor track record",
        "path": "src/augraph/backtest/strategies/contributor.py",
        "rule": "Follow contributors whose trailing hit rate clears a threshold.",
        "grid": [{"hit_rate": rate} for rate in (0.52, 0.55, 0.58)],
    },
    {
        "id": "lexicon_agree",
        "name": "Lexicon agreement",
        "path": "src/augraph/backtest/strategies/lexicon.py",
        "rule": "Long or short only when the model score and the lexicon score agree in sign, past fixed absolute floors.",
        "grid": [{}],
    },
]


def package_sha256() -> str:
    rows = [{"path": path, "sha256": digest} for path, digest in PACKAGE_FILES]
    return sha256_hex(canonical_bytes(rows))


def seed_historical(registry: Registry, created_at: str) -> None:
    if registry.raw():
        raise RegistryError("refusing to seed a chain that already has entries")
    metrics_path = _metrics_path()
    raw = metrics_path.read_bytes()
    if sha256_hex(raw) != METRICS_SHA256:
        raise RegistryError("vendored backtest_metrics.json hash does not match pull request 17")
    rows = {row["id"]: row for row in json.loads(raw)}
    if len(STRATEGIES) != 14:
        raise RegistryError("the seed list is not the 14 strategies")
    file_hash = {path: digest for path, digest in PACKAGE_FILES}
    common = _common_spec()
    registry.add_note(
        _study_note(),
        registered_after_the_fact=True,
        created_at=created_at,
        entry_id="pr17-study-note",
    )
    for spec in STRATEGIES:
        registry.preregister(
            _prereg_payload(spec, file_hash, common),
            registered_after_the_fact=True,
            created_at=created_at,
            entry_id="pr17-" + spec["id"],
        )
    for spec in STRATEGIES:
        registry.add_result(
            _result_payload(spec, rows[spec["id"]], file_hash),
            registered_after_the_fact=True,
            created_at=created_at,
            entry_id="pr17-" + spec["id"] + "-result",
        )
    baselines = [rows[key] for key in ("spy_buy_hold", "always_bullish", "equal_weight")]
    registry.add_note(
        _baseline_note(baselines),
        registered_after_the_fact=True,
        created_at=created_at,
        entry_id="pr17-baseline-note",
    )


def _metrics_path() -> Path:
    return Path(__file__).resolve().parents[2] / "sources" / "pr17" / "backtest_metrics.json"


def _common_spec() -> dict[str, Any]:
    return {
        "universe": {
            "description": "Symbols the ledger listed that also had Yahoo prices stored in the graph.",
            "symbols": 1513,
            "sessions": 1378,
            "sample_start": "2021-06-17",
            "sample_end": "2026-12-10",
            "first_report": "2022-01-03",
            "sector_labels": 529,
            "peer_cap": 500,
        },
        "cost_model": {
            "bps_per_side": 10,
            "unit": "flat fee per unit of weight change",
            "entry": "next session open after the signal close",
            "exit": "the following session open",
            "prices": "split-adjusted opens; if the open is missing, the adjusted close is used",
            "spread_model": "none",
            "impact_model": "none",
        },
        "windows": {
            "sample_start": "2021-06-17",
            "sample_end": "2026-12-10",
            "train": {
                "start": "2021-06-17",
                "end_exclusive": "2026-06-10",
                "label_gap_sessions": 2,
                "walk_forward_min_train": 252,
                "walk_forward_test_len": 63,
                "parameter_selection": "inside pre-holdout data only",
            },
            "holdout": {
                "universe_id": UNIVERSE_ID,
                "start": "2026-06-10",
                "end": "2026-12-10",
                "study_id": STUDY_ID,
            },
        },
        "metrics": [
            "holdout_sharpe",
            "walk_forward_sharpe",
            "cagr",
            "sortino",
            "max_drawdown",
            "hit_rate",
            "turnover",
            "n_trades",
            "avg_trade",
            "positive_months",
            "positive_quarters",
            "rolling_6m_sharpe_positive",
            "t_stat",
            "p_bonferroni",
            "rank_vs_random",
            "deflated_sharpe",
        ],
        "null_model": {
            "name": "ticker_reassignment",
            "seeds": 300,
            "description": (
                "Each seed keeps the sentiment paths and assigns every path to a "
                "different ticker, then trades the long/short score decile after "
                "the same 10 bps cost. The reassignment is fixed for the sample."
            ),
        },
        "multiple_testing": {
            "bonferroni_family_size": 14,
            "bonferroni_note": (
                "The published p-value was multiplied by 14, the number of strategies."
            ),
            "deflated_sharpe_parameter_settings": 25,
            "deflated_sharpe_note": (
                "Deflated Sharpe used 25 parameter settings, which is every grid "
                "point that was estimated. This registry's trial counter counts those 25."
            ),
        },
        "decision_rule": {
            "consistent_sharpe_above": 0.5,
            "bonferroni_p_below": 0.05,
            "positive_quarter_share_at_least": 0.60,
            "month_rule_when_quarters_below": 4,
            "positive_month_share_at_least": 0.60,
            "max_drawdown_better_than": -0.40,
            "min_invested_days": 30,
            "source": "src/augraph/backtest/verdict.py at the cited tree",
        },
        "decay_rule": None,
    }


def _prereg_payload(spec: dict[str, Any], file_hash: dict[str, str], common: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "name": spec["name"],
        "strategy_id": spec["id"],
        "rule": spec["rule"],
        "initial_status": "registered",
        "n_variants": len(spec["grid"]),
        "parameters": {"grid": spec["grid"]},
        "signal_spec": {
            "kind": "not_live",
            "reason": "The holdout verdict was no edge. This registration is not live.",
        },
        "code": {
            "repo": CODE_REPO,
            "commit": CODE_COMMIT,
            "pr_head": PR_HEAD,
            "tree": CODE_TREE,
            "pull_request": PULL_REQUEST,
            "path": spec["path"],
            "sha256": file_hash[spec["path"]],
            "package_sha256": package_sha256(),
        },
    }
    payload.update(common)
    return payload


def _result_payload(spec: dict[str, Any], row: dict[str, Any], file_hash: dict[str, str]) -> dict[str, Any]:
    return {
        "preregistration_id": "pr17-" + spec["id"],
        "data_hash": LEDGER_COMMIT,
        "data_hash_kind": "git_commit",
        "data_source": {
            "repo": LEDGER_REPO,
            "ref": "main",
            "commit": LEDGER_COMMIT,
            "read_at": LEDGER_READ_AT,
            "ingest_report_count": 627896,
            "backtest_report_rows": 627890,
            "source": (
                "reports/nightly/ingest_log.json in agents-unite-graph at tree "
                + CODE_TREE
            ),
        },
        "code_commit": CODE_COMMIT,
        "code_sha256": file_hash[spec["path"]],
        "status": "no_edge",
        "metrics": {
            "verdict": row["verdict"],
            "reason": row["reason"],
            "selected_parameters": row["params"],
            "holdout": row["holdout"],
            "walk_forward": row["walk_forward"],
            "p_value": row["p_value"],
            "p_bonferroni": row["p_bonferroni"],
            "rank_vs_random": row["rank"],
            "beats_median_random": row["beats_median"],
            "deflated_sharpe": row["deflated_sharpe"],
            "artifact": {
                "path": "reports/nightly/web/data/backtest_metrics.json",
                "sha256": METRICS_SHA256,
                "commit": CODE_COMMIT,
            },
        },
    }


def _study_note() -> dict[str, Any]:
    return {
        "topic": "pr17-after-the-fact-registration",
        "text": (
            "The 14 strategy rows that follow were tested in agents-unite-graph "
            "pull request 17 before this registry existed. registered_after_the_fact "
            "is true on every one of them. created_at is the time this registry "
            "recorded the rows. It is not the time the test was designed, and it "
            "is not a pre-registration. The holdout 2026-06-10 through 2026-12-10 "
            "was already used. Every strategy verdict in the published table is "
            "No edge after 10 bps per side."
        ),
        "facts": {
            "pull_request": PULL_REQUEST,
            "merged_at": "2026-12-11T11:13:08Z",
            "code_commit": CODE_COMMIT,
            "pr_head": PR_HEAD,
            "tree": CODE_TREE,
            "same_tree": True,
            "results_md_sha256": RESULTS_SHA256,
            "backtest_meta_sha256": META_SHA256,
            "backtest_metrics_sha256": METRICS_SHA256,
            "package_files": [
                {"path": path, "sha256": digest} for path, digest in PACKAGE_FILES
            ],
            "package_sha256": package_sha256(),
            "n_strategies": 14,
            "n_parameter_settings": 25,
            "verdicts": {"consistent_edge": 0, "weak_or_unstable": 0, "no_edge": 14},
            "elapsed_seconds": 24.34914,
            "ledger": _ledger_facts(),
        },
    }


def _baseline_note(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "topic": "pr17-baselines-and-ledger-caveats",
        "text": (
            "Three baselines were reported with the 14 strategies and are not "
            "strategy trials. The ledger figures below are from the chain head "
            "the graph read, and from that commit's data/_index/cost.json. "
            "The cost index and the ingest count are not the same snapshot."
        ),
        "baselines": [
            {
                "id": row["id"],
                "name": row["name"],
                "verdict": row["verdict"],
                "holdout_sharpe": row["holdout"]["sharpe"],
                "holdout_cagr": row["holdout"]["cagr"],
                "t_stat": row["holdout"]["t_stat"],
            }
            for row in rows
        ],
        "ledger": _ledger_facts(),
        "report_caveats": [
            "rahiakil-grokbot wrote 99.97 percent of the reports used in the backtest (top_share 0.999718).",
            "99.5 percent of ticker-days with a report contain exactly one report (single_share 0.995081).",
            "The universe is whatever the ledger listed and whatever Yahoo prices were already stored. A name that died before that download can be absent. A missing later price is carried forward in the equal-weight baseline instead of being marked to zero. Both choices are survivorship bias.",
            "Stored correlation and lead edges are one window that ends on the report date. The run rebuilds peers and leaders from trailing returns, refreshed every 21 sessions, and keeps at most 500 names.",
            "Sector labels cover 529 of 1513 symbols.",
            "Sentiment is a post-close recap. The same session's return is not a tradable result of that recap.",
            "Costs are a flat fee per unit of weight change, not a model of spread or impact.",
            "The random null is 300 seeds. Bonferroni multiplied each strategy null p-value by 14. Deflated Sharpe used 25 parameter settings.",
            "The price calendar starts on 2021-06-17 and the first report is on 2022-01-03. Strategies stay in cash until a score exists.",
        ],
    }


def _ledger_facts() -> dict[str, Any]:
    return {
        "repo": LEDGER_REPO,
        "commit": LEDGER_COMMIT,
        "commit_subject": "sentiment: backfill 2026-12-09 (501 tickers, lexicon, zero-token) (#1575)",
        "commit_time": "2026-12-10T19:21:03Z",
        "graph_read_at": LEDGER_READ_AT,
        "ingest_reports": 627896,
        "ingest_provisional_reports": 0,
        "ingest_synthetic_reports": 6,
        "backtest_report_rows": 627890,
        "backtest_ticker_days": 624755,
        "backtest_single_share": 0.995081,
        "backtest_top_contributor": "rahiakil-grokbot",
        "backtest_top_share": 0.999718,
        "cost_index": {
            "path": "data/_index/cost.json",
            "generated_at": "2026-12-09T22:42:56Z",
            "reports": 624877,
            "reports_lexicon": 622423,
            "reports_lexicon_share": 0.9960728271323797,
            "reports_unmetered_llm": 2289,
            "reports_metered": 0,
            "methods": {
                "lexicon-vader-fin-v1+nightly-script-v1": 622420,
                "lexicon-vader-fin-v1+backfill-pit-v1": 2092,
                "lexicon-vader-fin-v1": 200,
                "unspecified": 165,
            },
            "note": (
                "622423 of 624877 reports (99.6073 percent) are lexicon, and "
                "metered LLM reports are 0. That is the 99.6 percent figure: "
                "not live metered research. It is not the same count as the "
                "2,092 rows whose method name contains backfill-pit. The "
                "nightly lexicon script wrote 622420 of the lexicon rows. "
                "The cost index has fewer reports than the graph ingest of "
                "this commit because the index was generated the day before."
            ),
        },
    }
