"""What the config's checks can find. A stream anomaly is only planted when a check will report it.

The numbers mirror the pipeline validator: a batch count above factor x the median count, a batch mean beyond factor x
the median of the batch means, a quiet stretch longer than ``max_gap_minutes``.
"""

from ...fields import parse_timestamp, value_at
from ...planner.allocate import Shortfall

# The pipeline validator does not run the config's outlier check yet (docs/defect_engine/req_for_pipeline.md, N1).
# Set to True once it does; placement already keeps outliers on checked fields and off shifted batches.
OUTLIERS_VALIDATED = False

DEFAULTS = {
    "volume_profile": {"check": "volume_profile", "method": "batch count > factor x median batch count", "factor": 3},
    "distribution_drift": {"check": "distribution_drift", "method": "batch mean > factor x median of batch means",
                           "factor": 2, "min_values": 10},
    "timestamp_continuity": {"check": "timestamp_continuity", "max_gap_minutes": 30,
                             "ignore": "gaps explained by a missing checkpoint"},
}


def clean_pauses(anomaly_checks, stream) -> list:
    """A warning when the clean stream already breaks the continuity check (few events per batch, or a tight limit)."""
    setting = index(anomaly_checks).get("timestamp_continuity")
    times = sorted(t for rows in stream.batches for row in rows
                   if (t := parse_timestamp(value_at(row, stream.event_time))) is not None)
    longest = max(((b - a).total_seconds() / 60 for a, b in zip(times, times[1:])), default=0)
    if setting is None or longest <= setting.get("max_gap_minutes", 30):
        return []
    return [Shortfall("CHECK", "TIMESTAMP_GAP", 0, 0,
                      f"clean events already pause for {longest:.0f} minutes, above the "
                      f"{setting.get('max_gap_minutes', 30):g} the continuity check allows, so it will flag clean "
                      "batches: raise max_gap_minutes or events_per_batch")]


class Undetectable(Exception):
    pass


def index(anomaly_checks) -> dict:
    """check name -> its setting (the last one wins, as in the validator); outlier checks are kept as a list."""
    found = {}
    for setting in anomaly_checks or []:
        if setting.get("check") == "outlier":
            found.setdefault("outlier", []).append(setting)
        else:
            found[setting.get("check")] = setting
    return found


def _need(by_check: dict, name: str, wanted: dict, **extra) -> dict:
    if name in by_check:
        return by_check[name]
    suggestion = {**DEFAULTS[name], **extra}
    wanted[name] = suggestion
    raise Undetectable(f"no {name!r} check in anomaly_checks, so nothing could find it; add {suggestion}")


def spike(by_check: dict, params: dict, wanted: dict) -> dict:
    factor = _need(by_check, "volume_profile", wanted).get("factor", 3)
    multiplier = params.get("multiplier")
    if multiplier is None:
        return {**params, "multiplier": max(4, factor + 1)}
    if multiplier <= factor:
        raise Undetectable(f"multiplier {multiplier:g} does not exceed the volume check's factor {factor:g}")
    return params


def gap(by_check: dict, stream, params: dict, wanted: dict) -> dict:
    limit = _need(by_check, "timestamp_continuity", wanted).get("max_gap_minutes", 30)
    low, high = stream.window
    quiet_before = stream.length.total_seconds() / 60 - high  # the tail of the batch before, which has no events anyway
    minutes = params.get("gap_minutes")
    if minutes is None:
        minutes = 40 if 40 + quiet_before > limit else int(limit - quiet_before) + 5
    if minutes + quiet_before <= limit:
        raise Undetectable(f"a gap of {minutes:g} minutes is within the {limit:g} the continuity check allows")
    if minutes >= high:
        raise Undetectable(f"a gap of {minutes:g} minutes leaves no room: events end at minute {high:g} of a batch")
    return {**params, "gap_minutes": minutes}


def shift(by_check: dict, entity, target: dict, wanted: dict) -> dict:
    names = {f.name: f for f in entity.fields}
    field = target.get("field")
    if field is not None and field not in names:
        raise Undetectable(f"target.field {field!r} is not a field of {entity.name}")
    suggestion = field or next((f.name for f in entity.fields if f.type == "decimal"), None)
    setting = _need(by_check, "distribution_drift", wanted, field=suggestion)
    watched = setting.get("field")
    field = field or watched
    if field != watched:
        raise Undetectable(f"the distribution_drift check watches {watched!r}, not {field!r}")
    if field not in names or names[field].type not in ("integer", "decimal"):
        raise Undetectable(f"only a numeric field has a drift check, {field!r} is not one")
    return {**target, "field": field}


def lateness(stream) -> None:
    if "allowed_lateness_minutes" not in stream.settings:
        raise Undetectable("pipeline.allowed_lateness_minutes is not set, so no event counts as late")


def outlier(by_check: dict, entity: str, field, wanted: dict) -> None:
    if not OUTLIERS_VALIDATED:
        raise Undetectable("the pipeline validator does not run outlier checks yet, so a stream outlier would be "
                           "reported as missed")
    if not any(s.get("entity") == entity and s.get("field") == field for s in by_check.get("outlier", [])):
        suggestion = {"check": "outlier", "entity": entity, "field": field, "k": 3}
        wanted[f"outlier {field}"] = suggestion
        raise Undetectable(f"no outlier check on {entity}.{field}; add {suggestion}")
