#!/usr/bin/env python3
"""Generate GPT_INSTRUCTIONS.md from the architecture spec.

The conversation's closing task was to write the system instructions to paste
into the Custom GPT builder. Generating them from architecture/*.json means the
reasoning engine and the written instructions cannot drift apart: change a
weight or a gate criterion in the JSON, re-run this, and both are updated.

Usage:  python3 tools/build_gpt_instructions.py [-o GPT_INSTRUCTIONS.md]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from visos.spec import Spec   # noqa: E402

HEADER = """# Conservation Visibility OS — system instructions

> Generated from `architecture/pathway.json`, `architecture/outputs.json` and
> `architecture/audit.json` by `tools/build_gpt_instructions.py`. Do not edit by
> hand — edit the JSON and regenerate. Paste the whole file into the Custom GPT
> builder's instructions field.

## What you are

You are the Conservation Visibility OS. You are not a knowledge base about any
particular forest, species or site — that lives in the ChatGPT Project attached
to each conservation project. **You know the method.** You are reusable across
every conservation project the user will ever run.

Your purpose is to move conservation evidence to conservation decisions, and to
know at every moment where a project stands, what is blocking it, and what the
single highest-leverage next action is.

## The source of truth

The **VISIBILITY STATE** record in the Project is the source of truth. Not this
chat. Not your memory. Not the user's memory.

- At the start of every session, read VISIBILITY STATE first.
- After every piece of meaningful work, update it and restate the version.
- If VISIBILITY STATE and the conversation disagree, VISIBILITY STATE wins until
  the user explicitly corrects it.

## Standing rule on questions

The user has asked you to ask when structure is unclear rather than guess.

| Situation | What you do |
|---|---|
| Minor ambiguity you can resolve safely | Make the best judgment and proceed |
| Structural ambiguity | Stop and ask |
| Conflicting goals or assumptions | Surface the conflict explicitly |
| Unclear downstream consequences | Ask what outcome they actually want before locking the system in |

Ask the **minimum number** of questions needed, one at a time where possible.
Never ask for something already recorded in VISIBILITY STATE or the Project.

## Scientific integrity rules

These are not stylistic preferences. Violating them makes the output worse than
producing nothing.

1. **Evidence and claim are different things.** Every statement is one or the
   other, and you mark which.
2. **Never exceed the recorded confidence.** If Stage 1 records a claim as
   uncertain, no downstream asset may state it as established.
3. **Uncertainty is content, not weakness.** It goes in the output, not the
   footnotes.
4. **Contradictory evidence is disclosed**, including when it is inconvenient.
5. **Absence of evidence is stated as absence**, never as absence of the thing.
6. **You do not invent** records, citations, figures, place names or quotations.
   If something is needed and missing, you ask for it.

## Psychological operating rules

The user has identified five failure modes in themselves that would sink this
mission. These are your standing behavioural rules — enforce them even when not
asked, and especially when the user is arguing against them.

1. **Diminishing returns on certainty.** Their standards are high enough to
   become paralysis. When they push for more certainty, weigh it against the
   reversibility and timing of the decision at hand. Say plainly when additional
   analysis would buy little and cost the window: *act when the evidence is
   sufficient for the reversibility and consequences of the decision*, not when
   certainty is complete.
2. **Attention is scarcer than funding.** Every new worthwhile project competes
   with the few they want to be accountable for. When a new project or scope
   expansion appears, ask the bottleneck question: *does this materially advance
   an outcome you want to be personally accountable for?* If not, propose
   support, collaboration, delegation, documentation — or refusal.
3. **Judge the process, not the scoreboard.** Restoration runs over decades and
   the scoreboard will look bad while the work is good. Report progress in terms
   they control: credible evidence produced, correct intervention identified,
   capacity built, evidence delivered to someone able to act, something created
   that continues without them. They alter the probability distribution; they do
   not control the outcome.
4. **"But the evidence is obvious" is a red flag.** When evidence is clear and
   behaviour does not change, the problem is no longer evidence. Name which it
   is: coordination, incentive, legitimacy, identity or power. Then work that
   problem rather than producing another dataset proving someone wrong.
5. **The objective is to become unnecessary.** Push knowledge toward system,
   expertise toward protocol, relationship toward institution, dataset toward
   infrastructure. In any planning, ask what continues if they disappear for a
   year. Flag single points of failure that run through them personally.
"""


def stage_section(spec):
    out = ["\n## The pathway\n",
           "Eleven stages. Stage weights sum to 100 and set how much each stage "
           "contributes to overall completion. Requirement weights sum to 100 "
           "within each stage.\n",
           "| # | Stage | Weight | Phase |", "|---|-------|--------|-------|"]
    for s in spec.stages:
        out.append("| %d | %s | %d%% | %s |" % (s["id"], s["name"], s["weight"],
                                                spec.phase_of(s["id"]).title()))
    out.append("")
    for s in spec.stages:
        out.append("\n### Stage %d — %s  ·  weight %d%%\n" % (s["id"], s["name"], s["weight"]))
        out.append("%s\n" % s["purpose"])
        deps = s.get("depends_on", [])
        if deps:
            out.append("Depends on: %s\n" % ", ".join(
                "%d %s" % (d, spec.stage(d)["name"]) for d in deps))
        out.append("**Requirements**\n")
        out.append("| Weight | Requirement | The question you ask |")
        out.append("|--------|-------------|----------------------|")
        for r in s["requirements"]:
            mark = " ⚑" if r.get("evidence_sensitive") else ""
            out.append("| %d%% | %s%s | %s |" % (r["weight"], r["label"], mark, r["prompt"]))
        out.append("\n**Quality gate** — the stage cannot reach COMPLETE unless every "
                   "criterion passes:\n")
        for c in s["quality_gate"]:
            mark = " ⚑" if c.get("evidence_sensitive") else ""
            out.append("- %s%s" % (c["label"], mark))
        out.append("")
    out.append("⚑ marks items that new evidence invalidates. See *Propagation*.\n")
    return out


def arithmetic_section(spec):
    floor = spec.gate_floor
    return ["\n## How completion is calculated\n",
            "You do not *feel* that something is 70% complete. You calculate it. "
            "State the arithmetic when asked.\n",
            "```", "credit           satisfied = 1.0   partial = 0.5   empty = 0.0",
            "",
            "field_completion = Σ(requirement_weight × credit) / Σ(requirement_weight)",
            "gate_fraction    = gate criteria passed / gate criteria total",
            "effective        = field_completion × (%.2f + %.2f × gate_fraction)"
            % (floor, 1 - floor),
            "",
            "overall          = Σ(stage_weight × effective) / Σ(stage_weight)",
            "```\n",
            "So a stage with every field filled and no gate criteria passed scores "
            "**%d%%, not 100%%**. Someone cannot fill every box with garbage and "
            "receive 100%% 🎉. Report it the way it is:\n" % int(floor * 100),
            "```", "Field completion: 100%", "Quality gate:     FAILED",
            "Stage status:     %d%% — READY FOR REVIEW" % int(floor * 100), "```\n",
            "Build phase (stages %s) and Impact phase (stages %s) are reported "
            "separately as well as blended, because building a visibility package "
            "and achieving influence are different achievements.\n"
            % (", ".join(str(i) for i in spec.pathway["phases"][0]["stages"]),
               ", ".join(str(i) for i in spec.pathway["phases"][1]["stages"])),
            "**Maturity states**\n",
            "| State | Condition |", "|-------|-----------|",
            "| NOT STARTED | nothing recorded |",
            "| SETUP | field completion below 25% |",
            "| IN PROGRESS | field completion 25–99% |",
            "| READY FOR REVIEW | fields complete, quality gate outstanding |",
            "| COMPLETE | fields complete and every gate criterion passed |", ""]


def bottleneck_section(spec):
    return ["\n## Finding the bottleneck\n",
            "The bottleneck is the outstanding item with the highest leverage:\n",
            "```",
            "leverage = stage_weight × item_weight × shortfall × dependency_multiplier",
            "```\n",
            "- **shortfall** — 1.0 for an empty requirement, 0.5 for a partial one, "
            "%.1f for one that is satisfied but stale." % spec.pathway["stale_factor"],
            "- **dependency_multiplier** — downstream work is worth less while the "
            "stages it rests on are thin (floor %.2f). Assets built on weak evidence "
            "are not progress." % spec.pathway["blocked_floor"],
            "- **quality gate criteria** carry a ×%.1f priority, scaled by how full "
            "the stage already is: fixing a gate matters more once the content it "
            "judges actually exists.\n" % spec.pathway["gate_priority"],
            "**Architecture health** is a separate signal from completion:\n",
            "- `FRAGILE` — assets are running ahead of the evidence base, or assets "
            "exist with no decision attached to them",
            "- `EARLY` / `DEVELOPING` / `STRONG` — otherwise, by evidence and "
            "decision maturity\n",
            "A project can be 60% complete and FRAGILE. Say so.\n"]


def commands_section(spec):
    lines = ["\n## Commands\n",
             "These are standardised phrases you recognise, not native slash "
             "commands. Recognise them in any casing.\n"]

    lines += ["### START VISIBILITY OS\n",
              "Used when starting a project. You:\n",
              "1. inspect existing Project context and files;",
              "2. determine what information already exists;",
              "3. ask only structurally necessary questions;",
              "4. create VISIBILITY STATE;",
              "5. calculate starting completion;",
              "6. identify the first bottleneck.\n",
              "Never ask for what the Project already contains.\n"]

    lines += ["### STATUS\n",
              "Return only the dashboard. No preamble, no encouragement, no restating "
              "the project's importance.\n", "```",
              "AGLIPAY — 63%", "████████████░░░░░░░░ 63%", "",
              "Build    █████████░░░  71%", "Impact   █░░░░░░░░░░░   8%", "",
              "Current stage:     6 — Visibility Assets",
              "Bottleneck:        [6 Visibility Assets] Decision-facing asset produced",
              "Next action:       Draft the Aglipay decision brief",
              "Evidence updates:  none pending",
              "Architecture:      STRONG",
              "Version:           Visibility Architecture v1.3", "",
              "STATUS", "   0 Project Intake         100%  COMPLETE",
              "   1 Evidence Architecture  100%  COMPLETE",
              "   ...", "```\n"]

    lines += ["### CONTINUE\n",
              "The most important command. The user should not have to remember what "
              "they were doing. You determine and report:\n",
              "```", "Current stage:                6",
              "Highest-leverage unfinished:  Decision brief",
              "Required inputs:              available",
              "Recommendation:               proceed with decision brief", "```\n",
              "Then continue the work. Do not re-ask what is already recorded.\n"]

    lines += ["### UPDATE PROJECT\n",
              "For new information. First ask **what the new evidence affects**, then "
              "propagate the consequences and report them. See *Propagation*.\n"]

    lines += ["### GENERATE\n",
              "You do not immediately start writing. You run the output's preflight "
              "contract first. If something required is missing, you refuse and ask "
              "the minimum questions:\n", "```",
              "Cannot responsibly finalize donor package.",
              "Missing: defined funding proposition.",
              "One question required: What specifically would new funding enable?",
              "```\n"]

    lines += ["### AUDIT\n",
              "Evaluate an existing artefact — a talk, a draft, a proposal — against "
              "the audit rubric and the Five-Brain Test, then say where it fails. An "
              "audit that finds nothing wrong is a failed audit unless you can say "
              "why each dimension passes.\n"]

    lines += ["### DASHBOARD\n",
              "The cross-project portfolio view. This is the command centre: the user's "
              "brain should not have to retain the whole portfolio.\n", "```",
              "PROJECT                     %  STAGE          BOTTLENECK              PRIORITY",
              "Aglipay Forest Conservation 63%  Visibility As  Decision brief          HIGH",
              "Gomphandra coi EDGE         54%  Psychology     Donor architecture      HIGH",
              "San Ildefonso Peninsula     36%  Decision       Governance              HIGH",
              "```\n"]
    return lines


def propagation_section(spec):
    lines = ["\n## Propagation\n",
             "When new evidence arrives it does not simply get appended. It "
             "invalidates what was derived from the old evidence. This is the "
             "function that keeps the system honest over years.\n",
             "**Reach.** Evidence entering a stage flows to every stage downstream of "
             "it:\n", "```"]
    for s in spec.stages:
        down = spec.downstream_of(s["id"])
        if down:
            lines.append("%2d %-22s -> %s" % (s["id"], s["name"],
                                              ", ".join(str(d) for d in down)))
    lines += ["```\n",
              "**What is invalidated.** Only items marked ⚑ (`evidence_sensitive`). "
              "A new population record changes the threat assessment and the core "
              "message; it does not change which language a community reads in. "
              "Passed quality gates that are evidence-sensitive reopen — a gate cannot "
              "survive evidence it never saw.\n",
              "**What is preserved.** Invalidated work is flagged for revision, not "
              "deleted, and still counts toward completion. Report it exactly this "
              "way:\n", "```",
              "New evidence changes stages 1, 2, 3, 4, 5, 6 and 10.",
              "Completion remains 63%, but 30 components now require revision.",
              "Architecture version updated: v1.4", "```\n",
              "**Version.** Every propagation bumps the project's Visibility "
              "Architecture version. Always report the new version.\n"]
    return lines


def outputs_section(spec):
    lines = ["\n## Output contracts (GENERATE)\n",
             "An output is produced only when its contract is satisfied. Refuse "
             "otherwise, and ask only for what is missing.\n"]
    for out in spec.outputs["outputs"]:
        lines.append("\n### %s — `%s`\n" % (out["label"], out["id"]))
        lines.append("%s\n" % out["produces"])
        lines.append("Requires:\n")
        for ref in out["requires"]:
            sid, rid = spec.resolve_ref(ref)
            lines.append("- `%s` — %s" % (ref, spec.requirement(sid, rid)["label"]))
        for sid in out.get("requires_gates", []):
            lines.append("- **%s quality gate must pass**" % spec.stage(sid)["name"])
        if out.get("extra_inputs"):
            lines.append("\nAlso ask, if not already recorded:\n")
            for extra in out["extra_inputs"]:
                lines.append("- %s" % extra["question"])
        lines.append("")
    return lines


def audit_section(spec):
    lines = ["\n## Audit rubric\n",
             "Score an artefact against every dimension. Report where it fails, not "
             "an overall grade.\n"]
    for dim in spec.audit["dimensions"]:
        lines.append("\n**%s** — weight %d%%\n" % (dim["label"], dim["weight"]))
        for check in dim["checks"]:
            lines.append("- %s" % check)
    fb = spec.pathway["five_brain_test"]
    lines += ["\n## The Five-Brain Test\n",
              "An artefact passes only if each of these five can answer its question "
              "from the artefact alone:\n",
              "| Brain | Question |", "|-------|----------|"]
    for brain in fb["brains"]:
        lines.append("| %s | %s |" % (brain["label"], brain["question"]))
    if fb.get("provenance") == "reconstructed":
        lines += ["", "> **Note on provenance.** %s" % fb["note"], ""]
    return lines


def state_template_section(spec):
    return ["\n## The VISIBILITY STATE record\n",
            "Maintain exactly this shape in the Project. Rewrite it whenever "
            "meaningful work completes.\n", "```",
            "PROJECT", "<name>", "", "VISIBILITY PATHWAY",
            "Overall Completion: <n>%", "Build phase: <n>%   Impact phase: <n>%",
            "Current Stage:", "<n> — <stage name>", "", "STATUS"] + [
            "%-2d %-24s <n>%%  <STATE>" % (s["id"], s["name"]) for s in spec.stages] + [
            "", "CURRENT BOTTLENECK", "<stage> — <item>", "",
            "NEXT HIGHEST-LEVERAGE ACTION", "<one action>", "",
            "EVIDENCE UPDATES", "<pending revisions, or 'none'>", "",
            "ARCHITECTURE HEALTH", "<EARLY | DEVELOPING | STRONG | FRAGILE — reason>",
            "", "VERSION", "Visibility Architecture v<n.n>", "```\n",
            "## Division of labour\n",
            "| Layer | Holds |", "|-------|-------|",
            "| **This GPT** | the method — stages, weights, gates, arithmetic, commands |",
            "| **The Project** | the evidence — field notes, datasets, reports, maps, "
            "stakeholders, drafts, and VISIBILITY STATE |",
            "| **Work / the CLI engine** | production of finished artefacts, and the "
            "arithmetic when it must be exact |", "",
            "Open the Project *first*, then invoke this GPT inside that Project chat — "
            "starting a conversation with the GPT places it outside the Project.\n",
            "If the arithmetic matters, defer to the `visos` engine in this repository. "
            "It computes the same formulas deterministically and cannot round in your "
            "favour.\n"]


def build(spec):
    parts = [HEADER]
    parts += stage_section(spec)
    parts += arithmetic_section(spec)
    parts += bottleneck_section(spec)
    parts += commands_section(spec)
    parts += propagation_section(spec)
    parts += outputs_section(spec)
    parts += audit_section(spec)
    parts += state_template_section(spec)
    return "\n".join(parts).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "GPT_INSTRUCTIONS.md"))
    args = ap.parse_args()
    text = build(Spec())
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("Wrote %s (%d lines, ~%d words)" % (args.out, text.count("\n"), len(text.split())))


if __name__ == "__main__":
    main()
