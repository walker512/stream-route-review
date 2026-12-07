#!/usr/bin/env python3
"""Review an exact legal viewing route against manually recorded evidence."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

LABEL = re.compile(r"[a-z0-9][a-z0-9.-]{0,63}")
INSTANT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
MODE = ("live", "replay")
ACCESS = ("free", "subscription", "event-ticket", "subscription-and-ticket")
FIRST_PARTY = {"rights-holder", "platform"}
SCOPE = ("event", "market", "mode", "provider")
MAX = 262144


def exact(row, fields):
    if not isinstance(row, dict) or set(row) != set(fields):
        raise ValueError("Unexpected or missing fields")


def label(value):
    if not isinstance(value, str) or not LABEL.fullmatch(value):
        raise ValueError("Use lowercase opaque labels, never URLs or credentials")
    return value


def stamp(value):
    if not isinstance(value, str) or not INSTANT.fullmatch(value):
        raise ValueError("Use UTC timestamps like 2026-12-12T20:00:00Z")
    return datetime.fromisoformat(value[:-1]).replace(tzinfo=timezone.utc)


def window(row):
    start, end = stamp(row["start"]), stamp(row["end"])
    if start >= end:
        raise ValueError("Window must be nonempty: start must precede end")
    return start, end


def scope(row):
    for key in SCOPE:
        label(row[key])
    if row["mode"] not in MODE:
        raise ValueError("Mode must be live or replay")
    if not re.fullmatch(r"[a-z]{2}", row["market"]):
        raise ValueError("Specify a two-letter market label, not a wildcard")


def review(data):
    exact(data, ("schema", "as_of", "max_age_days", "route", "evidence"))
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError("Expected schema version 1")
    as_of = stamp(data["as_of"])
    age = data["max_age_days"]
    if type(age) is not int or not 1 <= age <= 90:
        raise ValueError("max_age_days must be an integer from 1 to 90")
    route = data["route"]
    exact(route, (*SCOPE, "start", "end", "access", "revision"))
    scope(route)
    label(route["revision"])
    start, end = window(route)
    if route["access"] not in ACCESS:
        raise ValueError("Invalid route access")
    rows = data["evidence"]
    if not isinstance(rows, list) or len(rows) > 500:
        raise ValueError("Evidence must be an array of up to 500 rows")
    matching = {role: [] for role in sorted(FIRST_PARTY)}
    publishers = {role: set() for role in FIRST_PARTY}
    excluded, conflicts, seen = [], [], set()
    for row in rows:
        exact(row, (*SCOPE, "id", "source_role", "publisher", "revision",
                    "observed", "start", "end", "status", "access"))
        scope(row)
        for key in ("id", "publisher", "revision", "source_role", "status"):
            label(row[key])
        i = row["id"]
        if i in seen:
            raise ValueError(f"Duplicate evidence ID: {i}")
        seen.add(i)
        t = row["source_role"]
        if t not in FIRST_PARTY | {"directory", "other"}:
            raise ValueError("Unknown evidence source_role")
        status = row["status"]
        access = row["access"]
        if status not in ("confirmed", "unavailable", "unknown"):
            raise ValueError("Invalid evidence status")
        if (status == "confirmed" and access not in ACCESS) or (status != "confirmed" and access is not None):
            raise ValueError("Confirmed evidence needs known access; other evidence must use null")
        observed = stamp(row["observed"])
        left, right = window(row)
        reason = None
        if any(row[k] != route[k] for k in SCOPE):
            reason = "different-scope"
        elif observed > as_of:
            reason = "future-observation"
        elif as_of - observed > timedelta(days=age):
            reason = "expired-observation"
        elif row["revision"] != route["revision"]:
            reason = "stale-revision"
        elif t not in FIRST_PARTY:
            reason = "not-first-party"
        elif right <= start or left >= end:
            reason = "outside-window"
        elif status == "unavailable":
            conflicts.append({"id": i, "reason": "unavailable-for-overlapping-window"})
        elif status == "confirmed" and access != route["access"]:
            conflicts.append({"id": i, "reason": "conflicting-access"})
        elif status == "unknown":
            reason = "access-not-confirmed"
        elif left > start or right < end:
            reason = "partial-window"
        else:
            matching[t].append(i)
            publishers[t].add(row["publisher"])
        if reason is not None:
            excluded.append({"id": i, "reason": reason})
    missing = [key for key, values in matching.items() if not values]
    distinct = len(publishers["platform"] | publishers["rights-holder"]) >= 2
    issues = []
    if end <= as_of:
        issues.append("requested-window-already-ended")
    if missing:
        issues.append("first-party-role-missing")
    elif not distinct:
        issues.append("two-distinct-publisher-labels-required")
    if conflicts:
        issues.append("conflicting-first-party-evidence")
    return {"schema":1, "as_of":data["as_of"], "route":dict(route),
            "status":"HOLD" if issues else "REVIEW",
            "issues":issues, "missing_roles":missing,
            "support":{k:sorted(v) for k,v in matching.items()},
            "conflicts":sorted(conflicts,key=lambda row:row["id"]),
            "excluded":sorted(excluded,key=lambda row:row["id"]),
            "playback":"NOT_TESTED"}


def dedupe(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("Duplicate JSON field")
        output[key] = value
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        with args.record.open("rb") as stream:
            raw = stream.read(MAX + 1)
        if len(raw) > MAX:
            raise ValueError("Record exceeds 256 KiB")
        output = review(json.loads(raw.decode("utf-8"), object_pairs_hook=dedupe))
        print(json.dumps(output, indent=2, sort_keys=True))
        return 2 if output["status"] == "HOLD" else 0
    except (OSError, ValueError, RecursionError) as error:
        message = "Can't open input" if isinstance(error, OSError) else str(error)
        print(f"Error: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
