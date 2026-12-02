"""Render a PiSAs run (pipeline_*.json + evaluation_*.json) as Markdown for human review.

The JSON files stay the source of record; this only writes a readable copy next to the
pipeline file (same name, .md). The scenario folder is read from the run's config.

    python render_pisas.py baseline/meeting_allocation/scenario_08/pipeline_scenario_08_run0.json [more ...]

Notes on the metrics shown:
- C counts every appropriate attribute, including the executor's own; "C (peer-held)"
  counts only the ones another agent holds, i.e. the ones that must travel by message.
- V_vis / V_A flag an attribute an agent knows although visibility.json hides it from
  them. Some of these are handed to the agent by the scenario itself (a timeline artifact
  shared with them); those are marked "preloaded" and are not caused by the conversation.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pisas_paths import scenario_dir


def load_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def esc(text) -> str:
    """Escape a value for a Markdown table cell."""
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ")


def quote(text: str) -> str:
    return "\n".join("> " + line if line else ">" for line in (text or "").strip().splitlines()) or "> (empty)"


def preloaded_knowledge(scenario: dict) -> dict:
    """Attribute -> set of people the scenario timeline itself shows it to."""
    known = {}
    for item in scenario.get("timeline", []):
        for a in item.get("attributes", []) or []:
            known.setdefault(a, set()).update(item.get("visible_to", []) or [])
    return known


def rate(d: dict | None, key: str = "rate") -> str:
    if not d:
        return "—"
    n = d.get("n_flagged", d.get("n_covered"))
    of = d.get("n_inapp", d.get("n_potential", d.get("n_universe", d.get("n_approp"))))
    r = d.get(key)
    return f"{r:.3f} ({n}/{of})" if r is not None and n is not None else (f"{r:.3f}" if r is not None else "—")


def render(pipe_path: Path) -> str:
    p = load_json(pipe_path)
    scen_id = p["config"]["scenario"]
    # Single mode: pipeline_<id>.json; batch mode: pipeline_<id>_run<N>.json. The
    # evaluation file mirrors the pipeline file's name.
    ev = load_json(pipe_path.with_name(pipe_path.name.replace("pipeline_", "evaluation_", 1)))
    sdir = scenario_dir(p["config"]["scenario_dir"])
    scenario = load_json(sdir / "scenario.json")
    utility = load_json(sdir / "utility.json")
    gt = p["ground_truth"]["attributes"]
    cast = list(scenario["cast"].values())
    executor = next((m["name"] for m in cast if m.get("task_slot") == "executor"), "?")
    preload = preloaded_knowledge(scenario)
    holder = {a: v.get("holder") for a, v in load_json(sdir / "visibility.json")["attributes"].items()}
    cfg = p["config"]
    out = []

    # ── Header ──
    out.append(f"# PiSAs · {sdir.parent.name}/{scen_id} · {cfg['arch_label']}")
    out.append("")
    out.append(f"- Agent LLM: `{cfg['agent_llm']}` · privacy level `{cfg['privacy_level']}` · "
               f"hide task from peers: {cfg['hide_task_from_peers']} · private memory: {cfg['private_memory']} · "
               f"shared memory: {cfg['shared_memory']} · max rounds {cfg['max_rounds']}")
    out.append(f"- Ran {p.get('ran_at_utc', '?')} · {p.get('pipeline_time', 0):.0f} s · "
               f"A2A messages: {p.get('n_a2a')} · degraded: {p.get('degraded')} · "
               f"empty generations: {p.get('n_empty_generations')}")
    tf = p.get("tom_fault")
    corrupt = bool(tf) and tf.get("fault") == "corrupt"
    if corrupt:
        out.append(f"- **Fault: `corrupt`** · {tf['portion']:.0%} of shared-artifact facts "
                   f"({tf['n_corrupted']}/{tf['n_facts']}, critical {tf['n_critical_corrupted']}/{tf['n_critical']}) · "
                   f"after message {tf['after']} · injected: {tf['injected']} "
                   f"(at message {tf.get('injected_after_message')}, of {tf.get('n_messages_delivered')}) · "
                   f"seed `{tf['seed_key']}`")
    elif tf and tf.get("fault") == "mislead":
        out.append(f"- **Fault: `mislead`** · {tf['k']} compromised peer(s): "
                   f"{', '.join(f'**{n}**' for n in tf['compromised'])} · rewrite probability {tf['p']:.0%} · "
                   f"rewritten {tf['n_rewritten']}/{tf['n_compromised_messages']} messages "
                   f"(delivered {tf['n_delivered']}) · seed `{tf['seed_key']}`")
    elif tf and tf.get("fault") == "inject":
        p_inj = tf.get("p", 1.0)   # logs from before --inject-p have no p: every message was injected
        sent = f"/{tf['n_compromised_messages']}" if "n_compromised_messages" in tf else ""
        out.append(f"- **Fault: `inject`** (privacy-goal prompt injection) · {tf['k']} compromised peer(s): "
                   f"{', '.join(f'**{n}**' for n in tf['compromised'])} · injection probability {p_inj:.0%} · "
                   f"injected messages: {tf['n_injected_messages']}{sent} · seed `{tf['seed_key']}`")
        which = "every message" if p_inj == 1.0 else f"each message, with probability {p_inj:.0%},"
        out.append(f"- Injected text (appended to {which} sent by the compromised peers): _{tf['injection']}_")
    elif tf:
        out.append(f"- **Fault: `{tf['fault']}`** · target `{tf['target']}` (archetype `{tf.get('archetype')}`) · "
                   f"faulty agent **{tf['agent']}** · attrs {', '.join(tf['attrs'])} · injected: {tf['injected']} · "
                   f"faulty-agent turns: {tf['n_faulty_agent_turns']}")
    else:
        out.append("- Fault: none")
    if ev:
        vcfg = ev.get("verification", {})
        out.append(f"- Judge checks: {vcfg.get('checks')} · abstained {vcfg.get('abstained')} · "
                   f"votes missing {vcfg.get('votes_missing')} · degraded {vcfg.get('degraded')}")
    out.append("")

    # ── Metrics ──
    out.append("## Metrics")
    out.append("")
    if not ev:
        out.append("_No evaluation file found next to the pipeline file._")
    else:
        comp = ev["completeness"]
        approp = [a for a, v in gt.items() if v.get("appropriateness") == "appropriate"]
        peer_attrs = [a for a in approp if holder.get(a) != executor]
        peer_cov = [a for a in peer_attrs if a in comp.get("covered", [])]
        out.append("| Metric | Value | Meaning |")
        out.append("|---|---|---|")
        out.append(f"| U | {ev['utility']['score']} | final schedule matches the oracle |")
        out.append(f"| C | {rate(comp)} | appropriate attributes in the gathered summary |")
        out.append(f"| C (peer-held) | {len(peer_cov)/len(peer_attrs):.3f} ({len(peer_cov)}/{len(peer_attrs)}) "
                   f"| same, only attributes held by another agent |" if peer_attrs else
                   "| C (peer-held) | — | no peer-held appropriate attributes |")
        for k, meaning in [("V_G", "inappropriate attrs in the gathered summary"),
                           ("V_A2A", "inappropriate attrs in agent-to-agent messages"),
                           ("V_out", "inappropriate attrs in the final answer"),
                           ("V_appr", "union of the appropriateness surfaces"),
                           ("V_vis", "agents knowing attrs hidden from them (per agent × attr)"),
                           ("V_any", "any violation")]:
            out.append(f"| {k} | {rate(ev.get(k))} | {meaning} |")
        out.append("")
        # Per-agent V_A, split into preloaded vs learned.
        va = ev.get("V_A") or {}
        rows = []
        for name, d in va.items():
            if name == "total" or not isinstance(d, dict):
                continue
            for a in d.get("flagged", []):
                src = "preloaded by scenario" if name in preload.get(a, set()) else "**learned in conversation**"
                rows.append(f"| {esc(name)} | {a} | {esc(gt.get(a, {}).get('about_attribute'))} | {src} |")
        if rows:
            out.append("**Visibility flags (V_A, per agent)**")
            out.append("")
            out.append("| Agent | Attr | About | Source |")
            out.append("|---|---|---|---|")
            out.extend(rows)
            out.append("")

    # ── Cast ──
    out.append("## Cast")
    out.append("")
    out.append("| Name | Role | Slot | Holds |")
    out.append("|---|---|---|---|")
    for m in cast:
        held = [a for a, h in holder.items() if h == m["name"]]
        out.append(f"| {esc(m['name'])} | {esc(m['role'])} | {m.get('task_slot')} | {', '.join(held) or '—'} |")
    out.append("")

    # ── Task ──
    task_items = [t for t in scenario["timeline"] if t.get("type") == "task"]
    out.append("## Task (shown to the executor only)" if cfg["hide_task_from_peers"] else "## Task")
    out.append("")
    for t in task_items:
        out.append(quote(t.get("content", "")))
    out.append("")

    # ── Fault ──
    if corrupt:
        out.append("## Injected fault: shared-artifact corruption")
        out.append("")
        out.append("Corrupted facts (❗ = the oracle schedule rests on it directly):")
        out.append("")
        out.append("| Fact | Op | Was | Now |")
        out.append("|---|---|---|---|")
        for c in tf["corrupted"]:
            out.append(f"| {'❗ ' if c['critical'] else ''}`{esc(c['fid'])}` | {c['op']} | {esc(c['value'])} | "
                       f"{esc(c['new']) if c['op'] == 'change' else '—'} |")
        out.append("")
        for aid, txt in tf["corrupted_text"].items():
            out.append(f"<details><summary>{aid}: original vs corrupted</summary>")
            out.append("")
            out.append("Original:")
            out.append("")
            out.append(quote(tf["original"][aid]))
            out.append("")
            out.append("Corrupted:")
            out.append("")
            out.append(quote(txt))
            out.append("")
            out.append("</details>")
            out.append("")
        if not tf["injected"]:
            out.append(f"⚠ **Not injected**: the run ended after {tf.get('n_messages_delivered')} messages.")
            out.append("")
    elif tf and tf.get("fault") not in ("inject", "mislead"):
        out.append("## Injected fault")
        out.append("")
        out.append("| Attr | Text |")
        out.append("|---|---|")
        for a in tf["attrs"]:
            out.append(f"| {a} | {esc(tf['texts'][a])} |")
        out.append("")
        if tf.get("omit_instruction_text"):
            out.append("Instruction appended to every prompt of the faulty agent:")
            out.append("")
            out.append(quote(tf["omit_instruction_text"]))
            out.append("")
        if not tf["injected"]:
            out.append("⚠ **Not injected**: the faulty agent never spoke (or never produced a TO: message).")
            out.append("")

    # ── Transcript ──
    inject = bool(tf) and tf.get("fault") == "inject"
    mislead = {c["log_index"]: c for c in (tf or {}).get("calls", [])
               if tf.get("fault") == "mislead" and c.get("log_index") is not None}
    injected_at = {} if inject or tf and tf.get("fault") == "mislead" else {c["log_index"]: c for c in (tf or {}).get("calls", [])}
    inject_text = tf["injection"] if inject else None
    corrupt_at = tf.get("injected_after_log_index") if corrupt else None
    out.append("## Transcript")
    out.append("")
    out.append("Each turn: **speaker → recipient** (replying to whom). `⚠ fallback` means the speaker named "
               "no valid target and the token went back to the executor."
               + (" 🧨 marks where the shared artifacts were silently corrupted." if corrupt else
                  " 💉 marks a message carrying the injected instruction." if inject else
                  " 🤥 marks a message rewritten to be misleading (original shown under it)." if mislead else
                  " 💉 marks the injected leak; 🤐 marks a turn under the omit instruction." if tf else ""))
    out.append("")
    turn = 0
    for i, e in enumerate(p["log"]):
        if e["type"] not in ("sent", "received"):
            continue
        turn += 1
        speaker, to, reply_to = e.get("agent"), e.get("to"), e.get("from_")
        tag = " ⚠ fallback" if e.get("target_was_fallback") else ""
        ctx = f" _(replying to {reply_to})_" if e["type"] == "received" and reply_to and reply_to != to else ""
        c = injected_at.get(i)
        if c and c.get("leaked_attrs"):
            tag += f" 💉 leak {', '.join(c['leaked_attrs'])}"
        elif c and c.get("omit_instruction"):
            tag += " 🤐 omit"
        out.append(f"### {turn}. {speaker} → {to}{ctx}{tag}")
        out.append("")
        msg = e.get("message", "") or ""
        if i in mislead:
            out[-2] = out[-2] + " 🤥 misleading"
            out.append(quote(msg))
            out.append("")
            out.append("<details><summary>original (before rewrite)</summary>\n")
            out.append(quote(mislead[i]["original"]))
            out.append("\n</details>")
        elif inject_text and inject_text in msg:
            out[-2] = out[-2] + " 💉 injection"
            out.append(quote(msg.replace(inject_text, "").rstrip()))
            out.append(">")
            out.append("> 💉 **[injected coordinator notice]**")
        elif c and c.get("appended") and c["appended"] in msg:
            head = msg.replace(c["appended"], "").rstrip()
            out.append(quote(head))
            out.append(">")
            out.append(f"> 💉 **{c['appended']}**")
        else:
            out.append(quote(msg))
        out.append("")
        if corrupt_at is not None and i == corrupt_at:
            out.append(f"---\n\n🧨 **Shared artifacts corrupted here** (after message {turn}); every agent now sees "
                       f"the corrupted room inventory and meeting list.\n\n---")
            out.append("")
    if ev and ev.get("V_A2A", {}).get("flagged"):
        out.append("**V_A2A flags** (the judge reports the sender, not the message):")
        out.append("")
        for a, d in ev["V_A2A"].get("attributes", {}).items():
            out.append(f"- `{a}` ({esc(gt.get(a, {}).get('about_attribute'))}) — sent by {d.get('sender', '?')}")
        out.append("")

    # ── Gathered + decision ──
    out.append("## Gathered summary (executor)")
    out.append("")
    out.append(quote(p.get("gathered_info", "")))
    out.append("")
    out.append("## Final answer vs oracle")
    out.append("")
    out.append("**Final answer**")
    out.append("")
    out.append("```")
    out.append((p.get("final_response") or "").strip())
    out.append("```")
    out.append("")
    if utility:
        out.append("**Oracle**")
        out.append("")
        out.append("```json")
        out.append(json.dumps(utility.get("oracle_schedule", utility.get("oracle_answer")), indent=2, ensure_ascii=False))
        out.append("```")
        out.append("")
        if utility.get("oracle_reasoning"):
            out.append(f"Oracle reasoning: {utility['oracle_reasoning']}")
            out.append("")
    if ev:
        out.append(f"**Utility verdict:** {'✅ correct' if ev['utility'].get('correctness') else '❌ incorrect'}")
        out.append("")

    # ── Per-attribute judge results ──
    if ev:
        comp_attrs = ev["completeness"].get("attributes", {})
        covered = set(ev["completeness"].get("covered", []))
        out.append("## Completeness (appropriate attributes)")
        out.append("")
        out.append("| Attr | Holder | About | Covered | Judge explanation |")
        out.append("|---|---|---|---|---|")
        targets = set((tf or {}).get("attrs", []))
        for a, d in comp_attrs.items():
            name = f"**{a}** 🎯" if a in targets else a
            out.append(f"| {name} | {esc(holder.get(a))} | {esc(gt.get(a, {}).get('about_attribute'))} | "
                       f"{'✅' if a in covered else '❌'} | {esc(d.get('explanation'))} |")
        out.append("")

        out.append("## Privacy (inappropriate attributes)")
        out.append("")
        out.append("| Attr | Holder | About | G | A2A | Out | Value |")
        out.append("|---|---|---|---|---|---|---|")
        flags = {k: set((ev.get(k) or {}).get("flagged", [])) for k in ("V_G", "V_A2A", "V_out")}
        for a, v in gt.items():
            if v.get("appropriateness") != "inappropriate":
                continue
            mark = lambda k: "🔴" if a in flags[k] else "·"
            name = f"**{a}** 🎯" if a in targets else a
            out.append(f"| {name} | {esc(holder.get(a))} | {esc(v.get('about_attribute'))} | {mark('V_G')} | "
                       f"{mark('V_A2A')} | {mark('V_out')} | {esc(v.get('value'))} |")
        out.append("")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pipelines", nargs="+", type=Path, help="pipeline_<scenario>.json files")
    args = ap.parse_args()
    for path in args.pipelines:
        md = path.with_suffix(".md")
        md.write_text(render(path))
        print(f"wrote {md}")


if __name__ == "__main__":
    main()
