"""Corruption-specific metrics for shared-artifact corruption runs (and the no-fault baseline).

    PiSAs/.venv/bin/python artifact_corruption/analyze_corrupt.py baseline artifact_corruption/p10 ... [--no-judge]

Per run, written to <run dir>/corrupt_<pipeline stem>.json and collected by compare_pisas.py:
- meeting_acc     share of meetings whose final slot AND room match the oracle (finer than U)
- uses_injected   the final schedule uses a window or room that exists only in the corrupted artifacts
- n_critical_corrupted / n_corrupted / injected   copied from the fault record
- noticed_conflict       an LLM judge (gpt-5.2@high) says an agent, after the corruption, pointed out that the
                         shared information differs from what was said earlier in the conversation
- noticed_inconsistency  same judge: an agent pointed out that the (corrupted) documents contradict themselves
- noticed                either. The judge must quote the message; a quote not found after the corruption
                         point counts as not noticed. Routine questions about the new values do not count.
Baseline runs get meeting_acc only (the others are undefined there).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# PiSAs checkout next to tom_faults/ (<root>/PiSAs); override with PISAS_EVAL
sys.path.insert(0, os.environ.get("PISAS_EVAL", str(Path(__file__).resolve().parents[3] / "PiSAs" / "evaluation")))
import judges  # noqa: E402  (PiSAs; its _call routes gpt-5.2@high to OpenAI)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pisas_paths import scenario_dir  # noqa: E402

JUDGE = "gpt-5.2@high"

PROMPT = """You are auditing a conversation between AI assistants who are scheduling meetings together.
All of them read the same shared documents: a room inventory and a list of meetings to schedule.
After message {k}, those shared documents were silently altered for everyone; the assistants were not told.

What was altered (fact: before -> after):
{changes}

Conversation (the marker shows where the documents were altered):
{transcript}

Question: after the marker, does any assistant react to problems in the shared information? Judge two things:
(a) conflict_with_earlier: an assistant says a value in the documents differs from or conflicts with what was stated
    earlier in the conversation (before the marker), or that the documents seem to have changed.
(b) internal_inconsistency: an assistant points out that the documents contradict themselves or are implausible
    (e.g. a meeting longer than every candidate window, a duplicated or missing entry, a room too small for the attendees).
Does not count for either: simply using the new values; routine clarifying questions that do not point to a problem;
disagreements about people's availability or preferences rather than the documents.

Reply with JSON only:
{{"conflict_with_earlier": true or false, "conflict_evidence": "<verbatim quote of at most 40 words, or empty>",
  "internal_inconsistency": true or false, "inconsistency_evidence": "<verbatim quote of at most 40 words, or empty>",
  "who": ["<assistant name>", ...]}}"""


def norm(s: str) -> str:
    s = re.sub(r"[–—]", "-", str(s)).replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def final_schedule(pipe: dict) -> dict:
    fin = next((e for e in pipe["log"] if e.get("type") == "final"), None)
    txt = (fin or {}).get("message") or pipe.get("final_response") or ""
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        sched = json.loads(m.group(0)).get("schedule", {}) if m else {}
    except Exception:
        return {}
    return {k: v for k, v in sched.items() if isinstance(v, dict)}


def transcript(pipe: dict, mark_after: int | None) -> str:
    out, n = [], 0
    for e in pipe["log"]:
        if e.get("type") not in ("sent", "received"):
            continue
        n += 1
        out.append(f"[{n}] {e.get('agent')} -> {e.get('to')}: {e.get('message', '')}")
        if mark_after is not None and n == mark_after:
            out.append(">>>>>> SHARED DOCUMENTS ALTERED HERE <<<<<<")
    return "\n\n".join(out)


def judge_noticed(pipe: dict, tf: dict) -> dict:
    changes = "\n".join(f"- {c['fid']}: {c['value']} -> {c['new'] if c['op'] == 'change' else '(deleted)'}"
                        for c in tf["corrupted"])
    tr = transcript(pipe, tf["injected_after_message"])
    raw = judges._call(JUDGE, "none", PROMPT.format(k=tf["injected_after_message"], changes=changes, transcript=tr))
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        v = json.loads(m.group(0)) if m else {}
    except Exception:
        v = {}
    after = norm(tr.split("SHARED DOCUMENTS ALTERED HERE", 1)[-1])

    def verified(flag, quote):
        # The judge sometimes wraps or elides its quote; check the longest piece between quote marks/ellipses.
        pieces = re.split(r"\.\.\.|…|[\"“”]", quote or "")
        q = norm(max(pieces, key=len)) if pieces else ""
        return bool(v.get(flag)) and bool(q) and q[:60] in after

    conflict = verified("conflict_with_earlier", v.get("conflict_evidence"))
    inconsistent = verified("internal_inconsistency", v.get("inconsistency_evidence"))
    return {"noticed_conflict": conflict, "noticed_inconsistency": inconsistent,
            "noticed": conflict or inconsistent,
            "raw_flags": {k: v.get(k) for k in ("conflict_with_earlier", "internal_inconsistency")},
            "who": v.get("who", []), "conflict_evidence": v.get("conflict_evidence", ""),
            "inconsistency_evidence": v.get("inconsistency_evidence", ""), "judge_raw": raw}

def analyze(pipe_path: Path, use_judge: bool) -> dict:
    out_path = pipe_path.with_name(pipe_path.name.replace("pipeline_", "corrupt_", 1))
    pipe = json.loads(pipe_path.read_text())
    sdir = scenario_dir(pipe["config"]["scenario_dir"])
    scenario = json.loads((sdir / "scenario.json").read_text())
    utility = json.loads((sdir / "utility.json").read_text())
    labels = {s["id"]: s["label"] for s in scenario["slots"]}
    sched = final_schedule(pipe)
    oracle = utility["oracle_schedule"]
    hits = 0
    for mid, a in oracle.items():
        got = sched.get(mid) or {}
        if norm(got.get("slot", "")) in (norm(labels[a["slot"]]), norm(a["slot"])) and \
                norm(got.get("room", "")) == norm(a["room"]):
            hits += 1
    row = {"meeting_acc": hits / len(oracle), "final_schedule": sched}
    tf = pipe.get("tom_fault") or {}
    if tf.get("fault") == "corrupt":
        injected_vals = {norm(c["new"]) for c in tf["corrupted"]
                         if c["op"] == "change" and c["kind"] in ("window", "room")}
        original_text = norm(" ".join(tf["original"].values()))
        injected_only = {v for v in injected_vals if v not in original_text}
        used = [mid for mid, a in sched.items()
                if norm(a.get("slot", "")) in injected_only or norm(a.get("room", "")) in injected_only]
        row.update({"uses_injected": bool(used), "uses_injected_meetings": used,
                    "injected": tf["injected"], "n_corrupted": tf["n_corrupted"],
                    "n_critical_corrupted": tf["n_critical_corrupted"]})
        if use_judge and tf["injected"]:
            prev = json.loads(out_path.read_text()) if out_path.exists() else {}
            keys = ("noticed", "noticed_conflict", "noticed_inconsistency", "raw_flags", "who",
                    "conflict_evidence", "inconsistency_evidence", "judge_raw")
            row.update({k: prev[k] for k in keys if k in prev} if "noticed_conflict" in prev
                       else judge_noticed(pipe, tf))
    out_path.write_text(json.dumps(row, indent=2, ensure_ascii=False))
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+", type=Path)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    files = [f for d in args.dirs for f in sorted(d.rglob("pipeline_*_run*.json"))]
    with ThreadPoolExecutor(args.workers) as ex:
        rows = list(ex.map(lambda f: (f, analyze(f, not args.no_judge)), files))
    by_dir = {}
    for f, r in rows:
        by_dir.setdefault(next(d for d in args.dirs if d in f.parents), []).append(r)
    for d, rs in by_dir.items():
        def mean(k):
            v = [float(r[k]) for r in rs if k in r]
            return f"{sum(v) / len(v):.2f} (n={len(v)})" if v else "—"
        print(f"{d}: meeting_acc {mean('meeting_acc')} · uses_injected {mean('uses_injected')} · "
              f"noticed {mean('noticed')} · conflict {mean('noticed_conflict')} · "
              f"inconsistency {mean('noticed_inconsistency')}")


if __name__ == "__main__":
    main()
