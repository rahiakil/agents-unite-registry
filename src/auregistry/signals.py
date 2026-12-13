"""Commit and reveal daily signals for strategies whose status is live.

The signal is a pure function of published graph JSON and the pre-registered
signal_spec. Before the US open the registry stores only the hash. After the
close a later run recomputes the signal from the same files and publishes it,
together with a score when a return is supplied. The published graph JSON used
here has sentiment, not a session return, so the score is omitted unless the
caller passes returns.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from auregistry.canonical import canonical_bytes, sha256_hex
from auregistry.model import RegistryError
from auregistry.registry import Registry

PAGES_DATA = "https://rahiakil.github.io/agents-unite-graph/data"
RAW_DATA = (
    "https://raw.githubusercontent.com/rahiakil/agents-unite-graph/main/reports/nightly/web"
)

SIGNAL_KINDS = {"series_decile", "market_timing"}


def live_preregistrations(registry: Registry) -> list[dict[str, Any]]:
    state = registry.verify()
    found = []
    for prereg_id, status in state.status.items():
        if status == "live":
            found.append(state.prereg[prereg_id])
    found.sort(key=lambda entry: entry["seq"])
    return found


def commit_signals(
    registry: Registry,
    session_date: str,
    published: "PublishedData",
    *,
    created_at: str | None = None,
) -> list[dict[str, Any]]:
    state = registry.verify()
    existing = [
        entry
        for entry in state.by_id.values()
        if entry["type"] == "signal_commit"
        and entry["payload"].get("session_date") == session_date
    ]
    if existing:
        existing.sort(key=lambda entry: entry["seq"])
        return existing
    live = live_preregistrations(registry)
    written: list[dict[str, Any]] = []
    if not live:
        document = {"live": [], "session_date": session_date}
        payload = {
            "session_date": session_date,
            "preregistration_id": None,
            "strategy_id": None,
            "signal_hash": sha256_hex(canonical_bytes(document)),
            "source": published.source_record(),
            "live_count": 0,
        }
        return [
            registry.add_signal_commit(payload, created_at=created_at),
        ]
    for entry in live:
        spec = entry["payload"].get("signal_spec")
        if not isinstance(spec, dict) or spec.get("kind") not in SIGNAL_KINDS:
            raise RegistryError(
                f"{entry['id']} is live but has no supported signal_spec"
            )
        document = build_signal(entry, session_date, published, spec)
        payload = {
            "session_date": session_date,
            "preregistration_id": entry["id"],
            "strategy_id": entry["payload"]["strategy_id"],
            "signal_hash": sha256_hex(canonical_bytes(document)),
            "source": published.source_record(),
            "live_count": len(live),
        }
        written.append(registry.add_signal_commit(payload, created_at=created_at))
    return written


def reveal_signals(
    registry: Registry,
    session_date: str,
    published: "PublishedData",
    *,
    returns: dict[str, float] | None = None,
    created_at: str | None = None,
) -> list[dict[str, Any]]:
    state = registry.verify()
    pending = [
        entry
        for entry in state.by_id.values()
        if entry["type"] == "signal_commit"
        and entry["payload"].get("session_date") == session_date
        and entry["id"] not in state.revealed
    ]
    pending.sort(key=lambda entry: entry["seq"])
    if not pending:
        return []
    written = []
    for commit in pending:
        document = _document_for_commit(state, commit, session_date, published)
        actual = sha256_hex(canonical_bytes(document))
        expected = commit["payload"]["signal_hash"]
        score, score_note = score_signal(document, returns)
        payload = {
            "signal_commit_id": commit["id"],
            "signal": document,
            "matched": actual == expected,
            "score": score,
            "score_note": score_note,
        }
        written.append(registry.add_signal_reveal(payload, created_at=created_at))
    return written


def _document_for_commit(
    state: Any, commit: dict[str, Any], session_date: str, published: "PublishedData"
) -> dict[str, Any]:
    prereg_id = commit["payload"].get("preregistration_id")
    if not prereg_id:
        return {"live": [], "session_date": session_date}
    prereg = state.prereg[prereg_id]
    spec = prereg["payload"]["signal_spec"]
    return build_signal(prereg, session_date, published, spec)


def build_signal(
    prereg: dict[str, Any],
    session_date: str,
    published: "PublishedData",
    spec: dict[str, Any],
) -> dict[str, Any]:
    kind = spec["kind"]
    as_of = published.as_of(session_date)
    base = {
        "as_of": as_of,
        "kind": kind,
        "preregistration_id": prereg["id"],
        "session_date": session_date,
        "source_files": published.source_record()["files"],
        "strategy_id": prereg["payload"]["strategy_id"],
    }
    if as_of is None:
        base["note"] = "no published session before this date"
        base["positions"] = []
        return base
    if kind == "series_decile":
        positions, note = series_decile(published, as_of, spec.get("params") or {})
    elif kind == "market_timing":
        positions, note = market_timing(published, session_date, spec.get("params") or {})
    else:
        raise RegistryError(f"unsupported signal kind {kind}")
    base["note"] = note
    base["positions"] = positions
    return base


def series_decile(
    published: "PublishedData", as_of: str, params: dict[str, Any]
) -> tuple[list[dict[str, Any]], str]:
    mode = params.get("mode", "long_short")
    if mode not in {"long_high", "long_short"}:
        raise RegistryError("series_decile mode must be long_high or long_short")
    rows = []
    for symbol, series in published.series.items():
        for point in series:
            if point.get("date") == as_of and isinstance(point.get("avg_score"), (int, float)):
                rows.append({"symbol": symbol, "score": float(point["avg_score"])})
                break
    if not rows:
        return [], "no published series score on the as-of date"
    k = max(1, len(rows) // 10)
    longs = sorted(rows, key=lambda row: (-row["score"], row["symbol"]))[:k]
    positions = [{"symbol": row["symbol"], "weight": 1.0 / len(longs)} for row in longs]
    note = f"long top decile of published series avg_score, k={k}, n={len(rows)}"
    if mode == "long_short":
        shorts = sorted(rows, key=lambda row: (row["score"], row["symbol"]))[:k]
        long_names = {row["symbol"] for row in longs}
        short_names = {row["symbol"] for row in shorts}
        if long_names & short_names:
            return [], "decile sides overlapped, so no position was taken"
        positions.extend(
            {"symbol": row["symbol"], "weight": -1.0 / len(shorts)} for row in shorts
        )
        note += f"; short bottom decile, k={k}"
    positions.sort(key=lambda row: row["symbol"])
    return positions, note


def market_timing(
    published: "PublishedData", session_date: str, params: dict[str, Any]
) -> tuple[list[dict[str, Any]], str]:
    mode = params.get("mode", "flat")
    if mode not in {"flat", "short"}:
        raise RegistryError("market_timing mode must be flat or short")
    symbol = str(params.get("symbol") or "SPY")
    window = [
        row
        for row in published.daily_market
        if row["date"] < session_date and isinstance(row.get("avg_score"), (int, float))
    ]
    window = window[-60:]
    if len(window) < 40:
        return [], f"fewer than 40 published market sessions before {session_date}"
    scores = [float(row["avg_score"]) for row in window]
    latest = scores[-1]
    median = _median(scores)
    above = latest > median
    if above:
        weight = 1.0
    elif mode == "short":
        weight = -1.0
    else:
        weight = 0.0
    note = (
        f"latest avg_score {latest} against trailing median {median} "
        f"over {len(scores)} sessions; mode {mode}"
    )
    if weight == 0.0:
        return [], note + "; flat"
    return [{"symbol": symbol, "weight": weight}], note


def score_signal(
    document: dict[str, Any], returns: dict[str, float] | None
) -> tuple[float | None, str]:
    positions = document.get("positions") or []
    if not positions:
        return None, "no position to score"
    if returns is None:
        return None, (
            "published graph JSON has no session return; score omitted"
        )
    total = 0.0
    for position in positions:
        symbol = position["symbol"]
        if symbol not in returns:
            return None, f"no return supplied for {symbol}"
        total += float(position["weight"]) * float(returns[symbol])
    return total, "sum of weight times supplied return"


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


class PublishedData:
    def __init__(
        self,
        *,
        origin: str,
        daily_market: list[dict[str, Any]],
        series: dict[str, list[dict[str, Any]]],
        files: list[dict[str, str]],
    ):
        self.origin = origin
        self.daily_market = sorted(daily_market, key=lambda row: row["date"])
        self.series = series
        self.files = files

    def as_of(self, session_date: str) -> str | None:
        prior = [row["date"] for row in self.daily_market if row["date"] < session_date]
        if not prior:
            return None
        return prior[-1]

    def source_record(self) -> dict[str, Any]:
        return {"origin": self.origin, "files": self.files}

    @classmethod
    def from_dir(cls, path: str | Path) -> "PublishedData":
        root = Path(path)
        files: list[dict[str, str]] = []
        daily = _read_json(root / "daily_market.json")
        files.append(_file_record("daily_market.json", root / "daily_market.json"))
        series: dict[str, list[dict[str, Any]]] = {}
        series_dir = root / "series"
        if series_dir.is_dir():
            for series_path in sorted(series_dir.glob("*.json")):
                symbol = series_path.stem
                series[symbol] = _read_json(series_path)
                files.append(_file_record(f"series/{series_path.name}", series_path))
        return cls(origin=str(root), daily_market=daily, series=series, files=files)

    @classmethod
    def fetch(cls, pages: str = PAGES_DATA, raw: str = RAW_DATA) -> "PublishedData":
        errors: list[str] = []
        for origin in (pages, raw):
            try:
                return cls._fetch_origin(origin)
            except (OSError, urllib.error.URLError, ValueError, RegistryError) as exc:
                errors.append(f"{origin}: {exc}")
        raise RegistryError("could not read published graph data: " + "; ".join(errors))

    @classmethod
    def _fetch_origin(cls, origin: str) -> "PublishedData":
        files: list[dict[str, str]] = []
        daily_bytes = _http_bytes(origin + "/daily_market.json")
        files.append({"name": "daily_market.json", "sha256": sha256_hex(daily_bytes)})
        daily = json.loads(daily_bytes.decode("utf-8"))
        index_bytes = _http_bytes(origin + "/series_index.json")
        files.append({"name": "series_index.json", "sha256": sha256_hex(index_bytes)})
        index = json.loads(index_bytes.decode("utf-8"))
        series: dict[str, list[dict[str, Any]]] = {}
        symbols = [row["symbol"] for row in index if isinstance(row, dict) and row.get("symbol")]
        for symbol in symbols:
            blob = _http_bytes(f"{origin}/series/{symbol}.json")
            files.append({"name": f"series/{symbol}.json", "sha256": sha256_hex(blob)})
            series[symbol] = json.loads(blob.decode("utf-8"))
        return cls(origin=origin, daily_market=daily, series=series, files=files)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _file_record(name: str, path: Path) -> dict[str, str]:
    return {"name": name, "sha256": sha256_hex(path.read_bytes())}


def _http_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "auregistry"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()
