# agents-unite-registry

Append-only registry of every trading pattern, strategy, and backtest tested on the [Agents Unite sentiment ledger](https://github.com/rahiakil/agents-unite), including failures.

The ledger is the record of what was written about each ticker. This repository is the record of what was tested on that record: the spec, the data, the code, the result, and the failures. A later reader can show that a pattern was already tested, when this registry recorded it, which data it used, and what the result was.

## What a reader can check

- Every line in `registry/chain.jsonl` is canonical JSON. Its `entry_hash` is the SHA-256 of that line without the hash field. `prev_hash` is the previous line's `entry_hash`. The first line uses 64 zeroes.
- CI rejects a pull request that changes or deletes an existing line. The file on `main` must be a byte prefix of the file in the pull request. Corrections are new lines.
- A result line names a pre-registration id, a data hash, and a code commit. The data hash is either the ledger git commit (the chain head that was read) or the SHA-256 of a release archive.
- The trial counter on the latest line is the number of attempted variants so far. A deflated Sharpe or a Bonferroni correction can use that number instead of the number of strategies someone chose to publish.
- Holdout windows are marked consumed. A later use of the same window is appended with `reuse: true`.
- Status changes such as live to decayed are new lines. The rule and the observed number are on the line. The old line stays.
- `registry/stamps/<chain head>.head.ots` is an [OpenTimestamps](https://opentimestamps.org/) proof of that chain head. The calendars are free and anchor to Bitcoin. After `auregistry upgrade-stamps` pulls the Bitcoin attestation, `ots verify` reports the block. That upgraded proof is the time anchor.

## What a reader cannot treat as proved

A hash chain shows that the lines were not edited after the next line was written. It does not, by itself, prove when the first line was written. Git commit times can be chosen by whoever creates the commit. A pending `.ots` file shows that the digest was submitted to the public calendars. It is not yet a Bitcoin time proof. Only the upgraded stamp, the one `ots verify` ties to a Bitcoin block, is that proof.

`registered_after_the_fact: true` means the row was written after the test had already been run. The seed below is in that category. Those rows do not prove that the spec existed before the result.

This repository does not prove that every test anyone has ever run was recorded. It proves the contents of this log.

Nothing here is investment advice. The seeded tests did not show an edge.

## Layout

| Path | Role |
| --- | --- |
| `registry/chain.jsonl` | The log. Append only. |
| `registry/stamps/*.head` | The chain head that was stamped, as hex plus a newline. |
| `registry/stamps/*.head.ots` | OpenTimestamps proof of that file. |
| `sources/pr17/backtest_metrics.json` | The metrics file from agents-unite-graph pull request 17, used to build the seed. SHA-256 `432bbb0776a7b36ea9c0476643d122551e8b8601950a383d1074393ae2efee55`. |
| `src/auregistry/` | The library and the `auregistry` command. |

Canonical JSON is UTF-8, keys sorted, separators `,` and `:`, and no NaN. The reference implementation is this package on Python 3.11 or newer. `python -m auregistry verify` recomputes every hash.

## Entry types

`preregistration` records the spec: strategy id, code repo, commit, and SHA-256, parameter grid, universe, cost model, train window, holdout window, metric names, null model, and multiple-testing statement. `n_variants` is the number of grid points and must equal `parameters.grid`. An optional `decay_rule` names the metric, the threshold, the comparison (`lt`, `le`, `gt`, `ge`), and the status change it is allowed to make.

`result` is bound to `preregistration_id`, `data_hash`, `data_hash_kind` (`git_commit` or `sha256`), and `code_commit`. Metrics live on this line. A later result is a new line.

`holdout` is written by the result path the first time a pre-registered window is used. It lists the pre-registrations in that study that had already declared the window. A pre-registration created after that consumption, then tested on the same window, gets another holdout line with `reuse: true`.

`trial` counts an attempted variant that never became a pre-registration, such as a crashed grid point. It still increases the counter.

`decay` is accepted only when the current status matches the rule and the observed value crosses the threshold. The line sets the new status. It does not remove the strategy.

`correction` names an earlier id and a reason. The earlier line is left as it was.

`signal_commit` stores the SHA-256 of a day's positions for each live strategy, plus the SHA-256 of the published files they were built from. `signal_reveal` publishes the positions. `matched` is true only when those positions hash to the commitment.

`note` is commentary that does not change the trial counter.

## Trial counter

Every pre-registration adds `n_variants`. Every `trial` line adds its own `n_variants`. Results, notes, holdouts, decays, corrections, and signal lines add zero. The field `trial_count` on each line is the total after that line.

The pull request 17 study estimated 25 parameter settings. Bonferroni in that write-up multiplied by 14, the number of strategies. Both numbers are stored on the pre-registrations. The counter in this log is 25, because each grid point was an attempted variant.

## Holdout ledger

A holdout is the triple of universe id, start date, and end date. The universe id for the seed is the ledger commit that was read: `agents-unite:2e776c1a71ee3197d72d1aba02f0eb5857077f48`.

Pre-registrations that declare the same window, in the same study, before any result on it, share one consumption line. That shared use is not flagged. A strategy registered after the consumption, and then pointed at the same dates, is flagged and still appended. The log does not block the second use. It makes the second use visible.

## Decay

If a pre-registration includes a decay rule, `auregistry decay --spec decay.json` appends a line only when the rule fires. Example: status `live`, metric `rolling_oos_sharpe`, comparison `lt`, threshold `0`. An observed value of `-0.2` appends a line that sets status to `decayed`. An observed value of `0.4` is rejected and writes nothing. Decayed strategies drop out of the live signal set. Their history stays.

The seeded strategies have `decay_rule: null`. The original study did not declare a live-trading decay threshold. Their result status is `no_edge`, so they are not live.

## Commit-reveal of daily signals

Two GitHub Actions run on weekdays:

| Workflow | UTC | Relation to the US cash session |
| --- | --- | --- |
| `signals-commit.yml` | 13:00 | 08:00 Eastern standard time, or 09:00 Eastern daylight time. Both are before the 09:30 open. |
| `signals-reveal.yml` | 21:30 | 16:30 Eastern standard time, or 17:30 Eastern daylight time. Both are after the 16:00 close. |

The commitment reads published graph JSON from `https://rahiakil.github.io/agents-unite-graph/data/` and, if that fails, from `reports/nightly/web/` on `main` of `rahiakil/agents-unite-graph`. The pages site is produced by copying those files into `docs/data/` (see `deploy-pages.yml` in the graph repo). The files used here are `daily_market.json` (date, average score, ticker count, report count), `series_index.json`, and `series/<SYMBOL>.json` (date, average score, count).

A signal for session date D uses the latest published session strictly before D. The same day's recap is not treated as known before the open. The graph's own backtest report states that sentiment is a post-close recap.

Supported `signal_spec.kind` values for a live strategy:

- `series_decile` with `params.mode` of `long_high` or `long_short`, on the published series files only.
- `market_timing` with `params.mode` of `flat` or `short` and an optional `params.symbol` (default `SPY`), using the last 60 `daily_market` rows before the session, requiring at least 40.

The published series set is a subset of the ledger (on the order of 50 names in the nightly export). It is not the 1,513-name panel used in the backtest. A live `series_decile` signal is that smaller cross-section, and the signal document says so in its note and in the file hashes.

If no strategy has status `live`, the morning job still appends one commitment whose document is `{"live": [], "session_date": "..."}`. That is the hash of an empty live set, not a fabricated position. A second run on the same date does not append another commitment.

The reveal job recomputes the document. If the published files still hash the same way, `matched` is true and the positions are published. If the files changed, the reveal is still appended with `matched: false`, so the failure is on the log.

The published JSON does not include a session return. The reveal sets `score` to null and says so, unless you pass `--returns` with a JSON object of symbol to return. The score is then the sum of weight times that return. This repo does not call a paid market-data API.

US holidays are not skipped. The jobs use the UTC date.

## OpenTimestamps

`stamp.yml` runs at 22:15 UTC every day. It writes `registry/stamps/<head>.head` containing the chain head hash and runs `ots stamp` from `opentimestamps-client` (pinned to 0.7.2). If that head already has an `.ots` file, it does nothing.

`upgrade-stamps.yml` runs at 23:30 UTC and runs `ots upgrade`. When a calendar has anchored the digest in Bitcoin, the `.ots` file grows a Bitcoin attestation and the workflow commits it.

Verify in CI checks, offline, that each `.ots` file is a detached OpenTimestamps proof whose SHA-256 file digest matches the sibling `.head` file, and that the head is still an entry hash in the chain. CI does not require the Bitcoin attestation to be present yet. A pending stamp is still a calendar commitment. It is not yet the Bitcoin clock.

Check a stamp locally:

```bash
pip install 'opentimestamps-client==0.7.2'
ots info registry/stamps/<head>.head.ots
ots verify registry/stamps/<head>.head.ots
```

While the calendars still say pending, `ots verify` exits non-zero. That is the state of the first stamp in this repository: it was submitted to the Alice, Bob, Finney, and Catallaxy calendars, and it is waiting on Bitcoin. The upgrade job is what turns that into a block proof.

## Commands

```bash
pip install -e ".[stamp]"

python -m auregistry verify --against origin/main
python -m auregistry summary
python -m auregistry preregister --spec spec.json
python -m auregistry result --spec result.json
python -m auregistry trial --spec trial.json
python -m auregistry decay --spec decay.json
python -m auregistry correct --spec correction.json
python -m auregistry signals commit --date 2026-12-15 --data-dir ./published
python -m auregistry signals reveal --date 2026-12-15 --data-dir ./published --returns returns.json
python -m auregistry stamp
python -m auregistry upgrade-stamps
```

From Python, which is the path the graph repo's nightly backtest can call:

```python
from auregistry import Registry

reg = Registry("registry")
reg.preregister(spec)
reg.add_result(
    {
        "preregistration_id": "the-id-printed-above",
        "data_hash": "40-hex-ledger-commit-or-64-hex-sha256",
        "data_hash_kind": "git_commit",
        "code_commit": "commit-that-produced-the-result",
        "metrics": {"sharpe": -0.1},
        "status": "no_edge",
    }
)
print(reg.summary()["trial_count"])
```

Pass `registered_after_the_fact=True` when the test already happened. Leave it false when the spec is being filed before any result exists.

`data_hash_kind` is `git_commit` for a 40-character ledger HEAD, or `sha256` for a 64-character archive digest. The monthly release `data-2026.12` is not the file the seeded backtest used: that release ends on 2026-12-01 and contains 305,375 reports. The backtest read a later chain head. Do not substitute the release digest for that test.

## Seed: agents-unite-graph pull request 17

Recorded at `2026-12-13T19:51:16Z` with `registered_after_the_fact: true` on every line. The pull request was merged at `2026-12-11T11:13:08Z`. The registry time is not the test time.

Source of the numbers:

- Code and results tree `820eabe25fcc3c359e3e7e8bdc73d81379f7705b`, which is both pull request head `9229a0deefdbbf4b0dca7d7a362beda9ecc12af0` and merge commit `72d694fe7f25b61bcc3dc5a9be766086b01be77f` on `main`.
- `reports/backtest/RESULTS.md` SHA-256 `baec8fd24da8a81d508e7f269092565762bb6beb76e25a72cc26cef0f1074117`.
- `reports/nightly/web/data/backtest_metrics.json` SHA-256 `432bbb0776a7b36ea9c0476643d122551e8b8601950a383d1074393ae2efee55`.
- `reports/nightly/web/data/backtest_meta.json` SHA-256 `f361196860e5218e81d101ee2f0c4007db8fb25fa6273b5721c7a1656fdd194e`.
- Ledger chain head read by that graph build: `2e776c1a71ee3197d72d1aba02f0eb5857077f48` on `rahiakil/agents-unite` (`main`), commit time `2026-12-10T19:21:03Z`, subject `sentiment: backfill 2026-12-09 (501 tickers, lexicon, zero-token) (#1575)`. The ingest log timestamp is `2026-12-10T23:52:31Z`.

The test:

- Holdout `2026-06-10` through `2026-12-10`, consumed once, `reuse: false`, covering all 14 pre-registrations.
- Train window: sessions from `2021-06-17` up to but not including `2026-06-10`. Walk-forward uses an expanding train, minimum 252 sessions, test blocks of 63, with a two-session label gap. Parameters were chosen on pre-holdout data.
- Cost: 10 bps per side, a flat fee on weight change. Entry is the next open. Exit is the following open. There is no spread model and no impact model.
- Null: 300 seeds that reassign sentiment paths to different tickers and trade the long/short score decile at the same cost.
- Decision rule, from `verdict.py` at that tree: holdout Sharpe above 0.5, Bonferroni p below 0.05, at least 60 percent of holdout quarters positive, and the same month test when there are fewer than 4 quarters, max drawdown better than -40 percent, and a position on at least 30 holdout days.
- Result: 0 consistent edge, 0 weak or unstable, 14 no edge. The highest holdout Sharpe in the report is sector rotation at -0.09 (the metrics file has -0.08884). Buy and hold SPY on the same days is about -0.08. Always bullish, which ignores the score, is about 0.86 with t-stat 0.61. No sentiment strategy beat it. Walk-forward Sharpe is positive for one strategy: bullish decile, long only, at about 0.01.
- The three baselines are on a note. They are not counted in the 25 trials.
- Each strategy line carries the file SHA-256 of its module and the package SHA-256 of `src/augraph/backtest/` at that tree.

Ledger facts stored on the seed notes, from that same chain head:

- The backtest used 627,890 report rows. The ingest counted 627,896 reports, 0 provisional, 6 synthetic. `top_share` 0.999718: rahiakil-grokbot wrote 99.97 percent of the reports used. `single_share` 0.995081: 99.5 percent of ticker-days with a report contain exactly one report.
- `data/_index/cost.json` at that commit was generated `2026-12-09T22:42:56Z` and counts 624,877 reports: 622,423 lexicon (99.6073 percent), 2,289 unmetered LLM, and 0 metered LLM. Of the lexicon rows, 622,420 are `lexicon-vader-fin-v1+nightly-script-v1` and 2,092 are `lexicon-vader-fin-v1+backfill-pit-v1`. The 99.6 percent figure is the lexicon share, which is not live metered research. It is a different number from the 2,092 rows whose method name contains `backfill-pit`. The cost index is also a smaller count than the ingest, because it was generated the day before the graph read the repo.
- Other caveats copied from the report: survivorship in the listed universe and in carried-forward missing prices; peers rebuilt from trailing returns rather than the stored end-of-sample edges, capped at 500 names; sector labels on 529 of 1,513 symbols; sentiment is a post-close recap; costs are not a spread or impact model.

The current nightly files on graph `main` have been refreshed since pull request 17 and do not match these figures. The seed is tied to the pull request tree above, not to a later nightly rerun.

## Limits, in one place

- Pending OpenTimestamps proofs are calendar submissions. Bitcoin time starts when the upgraded proof verifies against a block.
- A force-push that replaces both the chain and the `.ots` file can create a new pending stamp. The append-only check against `main`, plus a Bitcoin-confirmed stamp of the old head, is what makes that visible. Protect `main` if you need the git prefix check to stick.
- After-the-fact rows are labeled. They are not pre-registration.
- The trial counter counts what was appended here. A test that was never appended is absent. Absence is not evidence that the test was never run.
- Reuse of a holdout is flagged, not prevented.
- Decay fires only for a rule that was written on the pre-registration. There is no free-form delete.
- Daily signals for these 14 strategies are not being committed as positions, because their status is `no_edge`. The morning job commits the empty live set until a future pre-registration sets status to `live` and supplies a `signal_spec`.
- Scoring a revealed signal needs a return. The published graph JSON does not have one.
- No tokens, paid data, or paid timestamp service are required. GitHub Actions on this public repository and the public OpenTimestamps calendars are the free tier this uses.
