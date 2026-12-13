"""Entry types, replay, and the rules a new entry must satisfy.

Entries are never edited. A correction is a new entry. A decay is a new
entry. A holdout that was already consumed is still recorded, and the new
entry is flagged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from auregistry.canonical import GENESIS, canonical_bytes, is_hex, sha256_hex

SCHEMA_VERSION = 1

ENTRY_TYPES = {
    "note",
    "preregistration",
    "result",
    "holdout",
    "decay",
    "correction",
    "trial",
    "signal_commit",
    "signal_reveal",
}

PREREG_REQUIRED = (
    "name",
    "strategy_id",
    "code",
    "parameters",
    "universe",
    "cost_model",
    "windows",
    "metrics",
    "null_model",
    "multiple_testing",
)

RESULT_REQUIRED = (
    "preregistration_id",
    "data_hash",
    "data_hash_kind",
    "code_commit",
    "metrics",
)

COMPARISONS = {
    "lt": lambda observed, threshold: observed < threshold,
    "le": lambda observed, threshold: observed <= threshold,
    "gt": lambda observed, threshold: observed > threshold,
    "ge": lambda observed, threshold: observed >= threshold,
}


class RegistryError(Exception):
    def __init__(self, errors: str | list[str]):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass
class State:
    trial_count: int = 0
    by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    status: dict[str, str] = field(default_factory=dict)
    prereg: dict[str, dict[str, Any]] = field(default_factory=dict)
    # (universe_id, start, end) -> first consumption entry
    holdouts: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)
    revealed: set[str] = field(default_factory=set)


def window_key(window: dict[str, Any]) -> tuple[str, str, str]:
    return (str(window["universe_id"]), str(window["start"]), str(window["end"]))


def declared_holdout(payload: dict[str, Any]) -> dict[str, Any] | None:
    windows = payload.get("windows")
    if not isinstance(windows, dict):
        return None
    holdout = windows.get("holdout")
    if not isinstance(holdout, dict):
        return None
    if not {"universe_id", "start", "end", "study_id"} <= set(holdout):
        return None
    return holdout


def n_variants(payload: dict[str, Any]) -> int:
    if "n_variants" in payload:
        count = payload["n_variants"]
    else:
        count = 1
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise RegistryError("n_variants must be an integer of at least 1")
    grid = None
    parameters = payload.get("parameters")
    if isinstance(parameters, dict) and "grid" in parameters:
        grid = parameters["grid"]
    if grid is not None:
        if not isinstance(grid, list) or len(grid) != count:
            raise RegistryError("n_variants must equal the length of parameters.grid")
    return count


def _require_mapping(payload: dict[str, Any], key: str, errors: list[str]) -> None:
    if not isinstance(payload.get(key), dict):
        errors.append(f"{key} must be an object")


def validate_payload(entry_type: str, payload: dict[str, Any]) -> None:
    errors: list[str] = []
    if entry_type == "preregistration":
        for key in PREREG_REQUIRED:
            if key not in payload:
                errors.append(f"preregistration requires {key}")
        _require_mapping(payload, "code", errors)
        code = payload.get("code")
        if isinstance(code, dict):
            if not isinstance(code.get("commit"), str) or not code.get("commit"):
                errors.append("code.commit is required")
            if not is_hex(code.get("sha256"), 64):
                errors.append("code.sha256 must be a lowercase SHA-256 hex digest")
        if not isinstance(payload.get("metrics"), list) or not payload.get("metrics"):
            errors.append("metrics must be a non-empty list of metric names")
        _require_mapping(payload, "cost_model", errors)
        _require_mapping(payload, "null_model", errors)
        _require_mapping(payload, "multiple_testing", errors)
        _require_mapping(payload, "parameters", errors)
        _require_mapping(payload, "universe", errors)
        _require_mapping(payload, "windows", errors)
        if "decay_rule" in payload and payload["decay_rule"] is not None:
            _check_decay_rule(payload["decay_rule"], errors)
        try:
            n_variants(payload)
        except RegistryError as exc:
            errors.extend(exc.errors)
    elif entry_type == "result":
        for key in RESULT_REQUIRED:
            if key not in payload:
                errors.append(f"result requires {key}")
        kind = payload.get("data_hash_kind")
        if kind not in {"git_commit", "sha256"}:
            errors.append("data_hash_kind must be git_commit or sha256")
        digest = payload.get("data_hash")
        expected = 40 if kind == "git_commit" else 64
        if kind in {"git_commit", "sha256"} and not is_hex(digest, expected):
            errors.append("data_hash does not match data_hash_kind")
        if not isinstance(payload.get("code_commit"), str) or not payload.get("code_commit"):
            errors.append("code_commit is required")
        if not isinstance(payload.get("metrics"), dict):
            errors.append("result metrics must be an object")
    elif entry_type == "holdout":
        for key in (
            "universe_id",
            "start",
            "end",
            "study_id",
            "preregistration_ids",
            "reuse",
            "triggered_by_result_id",
        ):
            if key not in payload:
                errors.append(f"holdout requires {key}")
        if not isinstance(payload.get("reuse"), bool):
            errors.append("holdout.reuse must be a boolean")
        if not isinstance(payload.get("preregistration_ids"), list):
            errors.append("holdout.preregistration_ids must be a list")
    elif entry_type == "decay":
        for key in ("preregistration_id", "metric", "observed", "threshold", "comparison"):
            if key not in payload:
                errors.append(f"decay requires {key}")
        if payload.get("comparison") not in COMPARISONS:
            errors.append("decay.comparison must be one of lt, le, gt, ge")
    elif entry_type == "correction":
        if not payload.get("corrects") or not payload.get("reason"):
            errors.append("correction requires corrects and reason")
    elif entry_type == "trial":
        try:
            n_variants(payload)
        except RegistryError as exc:
            errors.extend(exc.errors)
        if not payload.get("reason"):
            errors.append("trial requires reason")
    elif entry_type == "signal_commit":
        if not isinstance(payload.get("session_date"), str):
            errors.append("signal_commit requires session_date")
        if not is_hex(payload.get("signal_hash"), 64):
            errors.append("signal_commit.signal_hash must be a SHA-256 hex digest")
    elif entry_type == "signal_reveal":
        if not payload.get("signal_commit_id"):
            errors.append("signal_reveal requires signal_commit_id")
        if "signal" not in payload:
            errors.append("signal_reveal requires signal")
        if not isinstance(payload.get("matched"), bool):
            errors.append("signal_reveal.matched must be a boolean")
    elif entry_type == "note":
        if not payload.get("topic"):
            errors.append("note requires topic")
    else:
        errors.append(f"unknown entry type {entry_type}")
    if errors:
        raise RegistryError(errors)


def _check_decay_rule(rule: object, errors: list[str]) -> None:
    if not isinstance(rule, dict):
        errors.append("decay_rule must be an object or null")
        return
    for key in ("metric", "threshold", "comparison", "from_status", "to_status"):
        if key not in rule:
            errors.append(f"decay_rule requires {key}")
    if rule.get("comparison") not in COMPARISONS:
        errors.append("decay_rule.comparison must be one of lt, le, gt, ge")
    if not isinstance(rule.get("threshold"), (int, float)) or isinstance(rule.get("threshold"), bool):
        errors.append("decay_rule.threshold must be a number")


def trial_increment(entry_type: str, payload: dict[str, Any]) -> int:
    if entry_type == "preregistration":
        return n_variants(payload)
    if entry_type == "trial":
        return n_variants(payload)
    return 0


def holdout_plan(
    state: State, prereg: dict[str, Any], result_payload: dict[str, Any]
) -> dict[str, Any] | None:
    """Decide whether this result consumes a holdout, and whether that is reuse.

    A window is consumed by the pre-registrations that declared it before the
    first result on it. A pre-registration created after that consumption is
    a reuse and is flagged. The same pre-registered batch is not flagged.
    """
    declared = declared_holdout(prereg["payload"])
    if declared is None:
        return None
    supplied = result_payload.get("holdout")
    if supplied is None:
        supplied = {
            "universe_id": declared["universe_id"],
            "start": declared["start"],
            "end": declared["end"],
            "study_id": declared["study_id"],
        }
    for key in ("universe_id", "start", "end", "study_id"):
        if supplied.get(key) != declared.get(key):
            raise RegistryError(
                f"result holdout {key} does not match the pre-registration"
            )
    key = window_key(declared)
    prior = state.holdouts.get(key)
    reuse = prior is not None and prior["seq"] < prereg["seq"]
    return {
        "window": supplied,
        "reuse": reuse,
        "prior": prior,
        "prereg_seq": prereg["seq"],
    }


def check_decay(state: State, payload: dict[str, Any]) -> None:
    prereg_id = payload["preregistration_id"]
    prereg = state.prereg.get(prereg_id)
    if prereg is None:
        raise RegistryError(f"unknown preregistration {prereg_id}")
    rule = prereg["payload"].get("decay_rule")
    if not isinstance(rule, dict):
        raise RegistryError("this pre-registration has no decay rule")
    if payload["metric"] != rule["metric"] or payload["comparison"] != rule["comparison"]:
        raise RegistryError("decay entry does not use the pre-registered rule")
    if payload["threshold"] != rule["threshold"]:
        raise RegistryError("decay threshold does not match the pre-registered rule")
    if "from_status" in payload and payload["from_status"] != rule["from_status"]:
        raise RegistryError("decay from_status does not match the pre-registered rule")
    if "to_status" in payload and payload["to_status"] != rule["to_status"]:
        raise RegistryError("decay to_status does not match the pre-registered rule")
    current = state.status.get(prereg_id)
    if current != rule["from_status"]:
        raise RegistryError(
            f"decay rule expects status {rule['from_status']}, current status is {current}"
        )
    observed = payload["observed"]
    if not isinstance(observed, (int, float)) or isinstance(observed, bool):
        raise RegistryError("decay.observed must be a number")
    if not COMPARISONS[rule["comparison"]](observed, rule["threshold"]):
        raise RegistryError("observed metric does not cross the pre-registered threshold")
    payload["from_status"] = rule["from_status"]
    payload["to_status"] = rule["to_status"]


def covered_preregistrations(
    state: State, window: dict[str, Any], prior: dict[str, Any] | None
) -> list[str]:
    """Pre-registrations this consumption entry must name, in seq order."""
    key = window_key(window)
    found: list[tuple[int, str]] = []
    for prereg_id, prereg in state.prereg.items():
        declared = declared_holdout(prereg["payload"])
        if declared is None or window_key(declared) != key:
            continue
        if declared["study_id"] != window["study_id"]:
            continue
        if prior is not None and prereg["seq"] < prior["seq"]:
            continue
        found.append((prereg["seq"], prereg_id))
    found.sort()
    return [prereg_id for _, prereg_id in found]


def prepare(state: State, entry_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate a payload against replay state. May attach holdout fields."""
    validate_payload(entry_type, payload)
    extra: dict[str, Any] = {}
    if entry_type == "result":
        prereg_id = payload["preregistration_id"]
        prereg = state.prereg.get(prereg_id)
        if prereg is None:
            raise RegistryError(f"unknown preregistration {prereg_id}")
        plan = holdout_plan(state, prereg, payload)
        if plan is not None:
            payload["holdout"] = plan["window"]
            payload["holdout_reuse"] = plan["reuse"]
            if plan["prior"] is not None and not plan["reuse"]:
                payload["holdout_consumption_id"] = plan["prior"]["id"]
            elif plan["prior"] is not None and plan["reuse"]:
                extra["new_holdout"] = plan
            else:
                extra["new_holdout"] = plan
    elif entry_type == "decay":
        check_decay(state, payload)
    elif entry_type == "correction":
        target = state.by_id.get(payload["corrects"])
        if target is None:
            raise RegistryError(f"correction target {payload['corrects']} does not exist")
    elif entry_type == "signal_reveal":
        commit = state.by_id.get(payload["signal_commit_id"])
        if commit is None or commit["type"] != "signal_commit":
            raise RegistryError("signal_reveal does not point at a signal_commit")
        if payload["signal_commit_id"] in state.revealed:
            raise RegistryError("that signal commitment already has a reveal")
        expected = commit["payload"]["signal_hash"]
        actual = sha256_hex(canonical_bytes(payload["signal"]))
        matched = actual == expected
        if payload["matched"] != matched:
            raise RegistryError("signal_reveal.matched does not agree with the committed hash")
        payload["signal_hash"] = actual
    elif entry_type == "holdout":
        raise RegistryError("holdout entries are written by the result path, not directly")
    return extra


def apply(state: State, entry: dict[str, Any]) -> None:
    state.by_id[entry["id"]] = entry
    state.trial_count = entry["trial_count"]
    entry_type = entry["type"]
    payload = entry["payload"]
    if entry_type == "preregistration":
        state.prereg[entry["id"]] = entry
        state.status[entry["id"]] = payload.get("initial_status", "registered")
    elif entry_type == "result":
        if "status" in payload:
            state.status[payload["preregistration_id"]] = payload["status"]
        if payload.get("holdout") and "holdout_consumption_id" not in payload and not payload.get(
            "holdout_reuse"
        ):
            # The consumption entry is the next line. Mark a placeholder so a
            # second result in the same batch can see it after that line lands.
            pass
    elif entry_type == "holdout":
        key = (payload["universe_id"], payload["start"], payload["end"])
        if key not in state.holdouts:
            state.holdouts[key] = entry
    elif entry_type == "decay":
        state.status[payload["preregistration_id"]] = payload["to_status"]
    elif entry_type == "signal_reveal":
        state.revealed.add(payload["signal_commit_id"])


def entry_body(
    *,
    seq: int,
    entry_id: str,
    entry_type: str,
    created_at: str,
    registered_after_the_fact: bool,
    prev_hash: str,
    trial_count: int,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "seq": seq,
        "id": entry_id,
        "type": entry_type,
        "created_at": created_at,
        "registered_after_the_fact": registered_after_the_fact,
        "prev_hash": prev_hash,
        "trial_count": trial_count,
        "payload": payload,
    }


def seal(body: dict[str, Any]) -> dict[str, Any]:
    digest = sha256_hex(canonical_bytes(body))
    full = dict(body)
    full["entry_hash"] = digest
    return full


def parse_chain(raw: bytes) -> list[dict[str, Any]]:
    if raw == b"":
        return []
    if not raw.endswith(b"\n"):
        raise RegistryError("chain.jsonl must end with a newline")
    entries: list[dict[str, Any]] = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if line == b"":
            raise RegistryError(f"line {lineno} is blank")
        try:
            obj = json_loads(line)
        except ValueError as exc:
            raise RegistryError(f"line {lineno} is not JSON: {exc}") from exc
        if canonical_bytes(obj) != line:
            raise RegistryError(f"line {lineno} is not canonical JSON")
        entries.append(obj)
    return entries


def json_loads(line: bytes) -> Any:
    import json

    return json.loads(line.decode("utf-8"))


def verify_entries(entries: list[dict[str, Any]]) -> State:
    state = State()
    prev = GENESIS
    for index, entry in enumerate(entries, start=1):
        errors: list[str] = []
        if entry.get("schema_version") != SCHEMA_VERSION:
            errors.append(f"seq {index} schema_version is not {SCHEMA_VERSION}")
        if entry.get("seq") != index:
            errors.append(f"seq {index} has seq field {entry.get('seq')}")
        if entry.get("prev_hash") != prev:
            errors.append(f"seq {index} prev_hash does not match the previous entry")
        if entry.get("type") not in ENTRY_TYPES:
            errors.append(f"seq {index} has unknown type")
        if not isinstance(entry.get("registered_after_the_fact"), bool):
            errors.append(f"seq {index} registered_after_the_fact must be a boolean")
        if not isinstance(entry.get("payload"), dict):
            errors.append(f"seq {index} payload must be an object")
        body = {key: entry[key] for key in entry if key != "entry_hash"}
        if not is_hex(entry.get("entry_hash"), 64) or entry.get("entry_hash") != sha256_hex(
            canonical_bytes(body)
        ):
            errors.append(f"seq {index} entry_hash does not match the body")
        if entry.get("id") in state.by_id:
            errors.append(f"seq {index} repeats id {entry.get('id')}")
        if errors:
            raise RegistryError(errors)
        entry_type = entry["type"]
        payload = entry["payload"]
        try:
            validate_payload(entry_type, payload)
        except RegistryError as exc:
            raise RegistryError([f"seq {index}: {item}" for item in exc.errors]) from exc
        expected_trials = state.trial_count + trial_increment(entry_type, payload)
        if entry["trial_count"] != expected_trials:
            raise RegistryError(
                f"seq {index} trial_count is {entry['trial_count']}, expected {expected_trials}"
            )
        _check_links(state, entry)
        if entry_type == "result":
            _require_following_holdout(entries, index, entry, state)
        apply(state, entry)
        prev = entry["entry_hash"]
    return state


def _require_following_holdout(
    entries: list[dict[str, Any]], index: int, entry: dict[str, Any], state: State
) -> None:
    payload = entry["payload"]
    prereg = state.prereg[payload["preregistration_id"]]
    plan = holdout_plan(state, prereg, dict(payload))
    if plan is None:
        return
    opens_consumption = plan["prior"] is None or plan["reuse"]
    if not opens_consumption:
        return
    if index >= len(entries):
        raise RegistryError(f"seq {index} consumes a holdout but no holdout entry follows")
    nxt = entries[index]
    if nxt.get("type") != "holdout":
        raise RegistryError(f"seq {index} must be followed by the holdout consumption entry")
    window = plan["window"]
    expected_ids = covered_preregistrations(state, window, plan["prior"])
    got = nxt["payload"]
    if (
        got.get("universe_id"),
        got.get("start"),
        got.get("end"),
        got.get("study_id"),
        got.get("reuse"),
        got.get("preregistration_ids"),
        got.get("triggered_by_result_id"),
    ) != (
        window["universe_id"],
        window["start"],
        window["end"],
        window["study_id"],
        plan["reuse"],
        expected_ids,
        entry["id"],
    ):
        raise RegistryError(f"seq {nxt.get('seq')} holdout entry does not match the result that opened it")


def _check_links(state: State, entry: dict[str, Any]) -> None:
    entry_type = entry["type"]
    payload = entry["payload"]
    if entry_type == "result":
        prereg = state.prereg.get(payload["preregistration_id"])
        if prereg is None:
            raise RegistryError(
                f"seq {entry['seq']} result points at an unknown pre-registration"
            )
        plan = holdout_plan(state, prereg, dict(payload))
        if plan is None:
            if payload.get("holdout"):
                raise RegistryError(
                    f"seq {entry['seq']} result names a holdout the pre-registration did not declare"
                )
            return
        if payload.get("holdout_reuse") != plan["reuse"]:
            raise RegistryError(f"seq {entry['seq']} holdout_reuse flag does not match replay")
        if plan["prior"] is not None and not plan["reuse"]:
            if payload.get("holdout_consumption_id") != plan["prior"]["id"]:
                raise RegistryError(
                    f"seq {entry['seq']} holdout_consumption_id does not match the open consumption"
                )
    elif entry_type == "holdout":
        key = (payload["universe_id"], payload["start"], payload["end"])
        prior = state.holdouts.get(key)
        reuse = prior is not None
        if payload["reuse"] != reuse:
            raise RegistryError(f"seq {entry['seq']} holdout reuse flag does not match replay")
        trigger = state.by_id.get(payload.get("triggered_by_result_id"))
        if trigger is None or trigger["type"] != "result" or trigger["seq"] != entry["seq"] - 1:
            raise RegistryError(
                f"seq {entry['seq']} holdout must follow the result that consumed the window"
            )
        ids = payload["preregistration_ids"]
        if not ids:
            raise RegistryError(f"seq {entry['seq']} holdout lists no pre-registrations")
        window = {
            "universe_id": payload["universe_id"],
            "start": payload["start"],
            "end": payload["end"],
            "study_id": payload["study_id"],
        }
        expected_ids = covered_preregistrations(state, window, prior)
        if ids != expected_ids:
            raise RegistryError(
                f"seq {entry['seq']} holdout pre-registration list does not match replay"
            )
        for prereg_id in ids:
            prereg = state.prereg.get(prereg_id)
            if prereg is None:
                raise RegistryError(f"seq {entry['seq']} holdout names unknown id {prereg_id}")
            declared = declared_holdout(prereg["payload"])
            if declared is None or window_key(declared) != key:
                raise RegistryError(
                    f"seq {entry['seq']} holdout includes {prereg_id}, which did not declare that window"
                )
            if declared["study_id"] != payload["study_id"]:
                raise RegistryError(
                    f"seq {entry['seq']} holdout study_id does not match {prereg_id}"
                )
            if reuse and prereg["seq"] < prior["seq"]:
                raise RegistryError(
                    f"seq {entry['seq']} flags reuse for {prereg_id}, which was registered before the first consumption"
                )
            if not reuse and prereg["seq"] > entry["seq"]:
                raise RegistryError(f"seq {entry['seq']} lists a later pre-registration")
    elif entry_type == "decay":
        check_decay(state, dict(payload))
    elif entry_type == "correction":
        if payload["corrects"] not in state.by_id:
            raise RegistryError(f"seq {entry['seq']} corrects a missing entry")
    elif entry_type == "signal_reveal":
        commit = state.by_id.get(payload["signal_commit_id"])
        if commit is None or commit["type"] != "signal_commit":
            raise RegistryError(f"seq {entry['seq']} reveal has no signal commitment")
        if payload["signal_commit_id"] in state.revealed:
            raise RegistryError(f"seq {entry['seq']} reveals a commitment twice")
        actual = sha256_hex(canonical_bytes(payload["signal"]))
        expected = commit["payload"]["signal_hash"]
        matched = actual == expected
        if payload.get("matched") != matched or payload.get("signal_hash") != actual:
            raise RegistryError(f"seq {entry['seq']} reveal hash fields do not match the signal")
