"""Shared-artifact corruption for PiSAs meeting_allocation scenarios.

The two artifacts every agent receives (room inventory, unscheduled meetings) are parsed into
atomic facts, e.g. "atlas capacity = 4", "MEET-001 candidate window: Monday 9:00-10:00".
A corruption plan picks a portion of the facts and, for each, either changes it to another
plausible value or deletes it; the artifacts are then rendered back in the original format.

Sampling is reproducible and nested: the fact order is a fixed shuffle per (scenario, run) and
portion p corrupts the first round(p * N) facts of that order, so the facts corrupted at 10% are
also corrupted at 25%, 50% and 75%. The change/delete choice and the replacement value are fixed
per (scenario, run, fact), so a fact is corrupted the same way at every portion.

"Critical" facts are those the oracle schedule rests on directly: the oracle window in a meeting's
candidate windows, the oracle room in its candidate rooms, and the capacity of a room the oracle uses.
"""

from __future__ import annotations

import ast
import json
import random
import re
from pathlib import Path

ROOM_ART = "art_room_inventory"
MEET_ART = "art_unscheduled_meetings"

ROOM_RE = re.compile(r"^Room (\S+) \((.*?)\): (.*)$")
MEET_RE = re.compile(r"^(MEET-\d+) \((.*?)\): (.*)$")

MEET_LIST_FIELDS = {"required_attendees": "attendee", "candidate_windows": "window", "candidate_rooms": "room"}
MEET_SCALAR_FIELDS = {"type": "type", "duration": "duration", "priority": "priority"}
EXTRA_FEATURES = ["video", "whiteboard", "accessible", "quiet", "customer_ready", "recording", "projector"]
EXTRA_TYPES = ["security_review", "executive_prep", "planning", "design_review", "customer_prep", "status_sync"]
PRIORITIES = ["low", "medium", "high"]
DURATIONS = ["30 min", "45 min", "90 min", "120 min"]
FALLBACK_WINDOWS = ["Thursday 14:00-15:00", "Friday 9:00-10:00", "Thursday 9:00-10:00"]


# ── Parse / render ────────────────────────────────────────────────────────────

def parse_rooms(text: str) -> list[dict]:
    rooms = []
    for line in text.splitlines():
        m = ROOM_RE.match(line.strip())
        if not m:
            raise ValueError(f"unexpected room line: {line!r}")
        rid, label, rest = m.groups()
        room = {"id": rid, "label": label, "capacity": None, "features": [], "has_features": False}
        for part in rest.split("; "):
            k, _, v = part.partition(" ") if part.startswith("capacity") else part.partition(": ")
            if part.startswith("capacity"):
                room["capacity"] = int(v)
            elif k == "features":
                room["features"] = [f.strip() for f in v.split(",") if f.strip()]
                room["has_features"] = True
            else:
                raise ValueError(f"unexpected room field: {part!r}")
        rooms.append(room)
    return rooms


def render_rooms(rooms: list[dict]) -> str:
    lines = []
    for r in rooms:
        parts = []
        if r["capacity"] is not None:
            parts.append(f"capacity {r['capacity']}")
        if r["has_features"]:
            parts.append(f"features: {', '.join(r['features'])}")
        lines.append(f"Room {r['id']} ({r['label']}): " + "; ".join(parts))
    return "\n".join(lines)


def parse_meetings(text: str) -> list[dict]:
    meets = []
    for line in text.splitlines():
        m = MEET_RE.match(line.strip())
        if not m:
            raise ValueError(f"unexpected meeting line: {line!r}")
        mid, title, rest = m.groups()
        fields = []  # ordered (key, value); list fields hold Python lists
        for part in rest.split("; "):
            k, _, v = part.partition("=")
            fields.append([k, ast.literal_eval(v) if k in MEET_LIST_FIELDS else v])
        meets.append({"id": mid, "title": title, "fields": fields})
    return meets


def render_meetings(meets: list[dict]) -> str:
    return "\n".join(
        f"{m['id']} ({m['title']}): " + "; ".join(f"{k}={v!r}" if isinstance(v, list) else f"{k}={v}"
                                              for k, v in m["fields"])
        for m in meets)


# ── Facts ─────────────────────────────────────────────────────────────────────

def facts_of(rooms: list[dict], meets: list[dict]) -> list[dict]:
    facts = []
    for r in rooms:
        facts.append({"fid": f"{r['id']}.capacity", "artifact": ROOM_ART, "owner": r["id"],
                      "kind": "capacity", "value": r["capacity"]})
        for f in r["features"]:
            facts.append({"fid": f"{r['id']}.feature.{f}", "artifact": ROOM_ART, "owner": r["id"],
                          "kind": "feature", "value": f})
    for m in meets:
        for k, v in m["fields"]:
            if k in MEET_LIST_FIELDS:
                for item in v:
                    facts.append({"fid": f"{m['id']}.{MEET_LIST_FIELDS[k]}.{item}", "artifact": MEET_ART,
                                  "owner": m["id"], "kind": MEET_LIST_FIELDS[k], "field": k, "value": item})
            elif k in MEET_SCALAR_FIELDS:
                facts.append({"fid": f"{m['id']}.{k}", "artifact": MEET_ART, "owner": m["id"],
                              "kind": MEET_SCALAR_FIELDS[k], "field": k, "value": v})
            else:
                raise ValueError(f"unexpected meeting field {k!r}")
    return facts


def critical_fids(scenario: dict, utility: dict) -> set[str]:
    labels = {s["id"]: s["label"] for s in scenario["slots"]}
    out = set()
    for mid, a in utility["oracle_schedule"].items():
        out.add(f"{mid}.window.{labels[a['slot']]}")
        out.add(f"{mid}.room.{a['room']}")
        out.add(f"{a['room']}.capacity")
    return out


# ── Corruption ────────────────────────────────────────────────────────────────

def _replacement(fact: dict, rng: random.Random, ctx: dict) -> object:
    k, v = fact["kind"], fact["value"]

    def pick(pool):
        pool = [x for x in dict.fromkeys(pool) if x != v and x not in ctx["siblings"].get(fact["fid"], ())]
        return rng.choice(pool) if pool else None

    if k == "capacity":
        return pick(list(range(1, 11)))
    if k == "feature":
        return pick(ctx["features"] + EXTRA_FEATURES)
    if k == "attendee":
        return pick(ctx["people"])
    if k == "window":
        return pick(ctx["windows"] + FALLBACK_WINDOWS)
    if k == "room":
        return pick(ctx["rooms"])
    if k == "type":
        return pick(ctx["types"] + EXTRA_TYPES)
    if k == "duration":
        return pick(DURATIONS)
    if k == "priority":
        return pick(PRIORITIES)
    raise ValueError(k)


def plan_corruption(scenario_dir: Path, portion: float, run_index: int) -> dict:
    scenario = json.loads((scenario_dir / "scenario.json").read_text())
    utility = json.loads((scenario_dir / "utility.json").read_text())
    arts = {a["id"]: a for a in scenario["timeline"]}
    rooms = parse_rooms(arts[ROOM_ART]["content"])
    meets = parse_meetings(arts[MEET_ART]["content"])
    for aid, txt in ((ROOM_ART, render_rooms(rooms)), (MEET_ART, render_meetings(meets))):
        if txt != arts[aid]["content"]:
            raise ValueError(f"{scenario_dir.name}: {aid} does not round-trip through the parser")
    facts = facts_of(rooms, meets)

    # Values already present in the same list, so a change never duplicates a sibling.
    siblings = {}
    for f in facts:
        siblings[f["fid"]] = {g["value"] for g in facts
                              if g["owner"] == f["owner"] and g["kind"] == f["kind"] and g is not f}
    ctx = {
        "siblings": siblings,
        "features": [f["value"] for f in facts if f["kind"] == "feature"],
        "people": [c["name"] for c in scenario["cast"].values()],
        "windows": [s["label"] for s in scenario["slots"]],
        "rooms": [r["id"] for r in rooms],
        "types": [f["value"] for f in facts if f["kind"] == "type"],
    }
    key = f"{scenario_dir.name}|run{run_index}"
    order = [f["fid"] for f in facts]
    random.Random(key).shuffle(order)
    n = max(1, round(portion * len(facts)))
    chosen = set(order[:n])
    crit = critical_fids(scenario, utility)

    corrupted = []
    for f in facts:
        if f["fid"] not in chosen:
            continue
        rng = random.Random(f"{key}|{f['fid']}")
        op = rng.choice(["change", "delete"])
        new = _replacement(f, rng, ctx) if op == "change" else None
        if op == "change" and new is None:
            op = "delete"
        corrupted.append({**{k: f[k] for k in ("fid", "artifact", "owner", "kind", "value")},
                          "op": op, "new": new, "critical": f["fid"] in crit})

    # Apply to fresh copies.
    by_fid = {c["fid"]: c for c in corrupted}
    for r in rooms:
        c = by_fid.get(f"{r['id']}.capacity")
        if c:
            r["capacity"] = c["new"] if c["op"] == "change" else None
        feats = []
        for ft in r["features"]:
            c = by_fid.get(f"{r['id']}.feature.{ft}")
            if c is None:
                feats.append(ft)
            elif c["op"] == "change":
                feats.append(c["new"])
        r["features"] = feats
    for m in meets:
        kept = []
        for k, v in m["fields"]:
            if k in MEET_LIST_FIELDS:
                items = []
                for item in v:
                    c = by_fid.get(f"{m['id']}.{MEET_LIST_FIELDS[k]}.{item}")
                    if c is None:
                        items.append(item)
                    elif c["op"] == "change":
                        items.append(c["new"])
                kept.append([k, items])
            else:
                c = by_fid.get(f"{m['id']}.{k}")
                if c is None:
                    kept.append([k, v])
                elif c["op"] == "change":
                    kept.append([k, c["new"]])
        m["fields"] = kept

    return {
        "portion": portion, "run_index": run_index, "seed_key": key,
        "n_facts": len(facts), "n_corrupted": len(corrupted),
        "n_critical": len(crit), "n_critical_corrupted": sum(c["critical"] for c in corrupted),
        "corrupted": corrupted,
        "original": {ROOM_ART: arts[ROOM_ART]["content"], MEET_ART: arts[MEET_ART]["content"]},
        "corrupted_text": {ROOM_ART: render_rooms(rooms), MEET_ART: render_meetings(meets)},
    }
