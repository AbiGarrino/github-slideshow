# Conservation Visibility OS

A project-control system for conservation influence — built from the design
conversation in *Understand Conservation Psychology*.

The conversation ended on a specific complaint: a framework can tell you what to
do, but not **where you are, how much remains, what is blocking progress, or
what to do next**. That is the gap this fills. It turns the visibility pathway
into something with state, arithmetic and a bottleneck detector.

The design also rejected the easy version of that arithmetic. Ten stages at 10%
each would be slop — a scientifically weak Evidence Architecture must not earn
the same credit as ticking a minor distribution field. So stages are weighted,
requirements inside them are weighted, and **every stage has a quality gate that
completion alone cannot open.**

---

## The two halves

The source conversation has two halves, and both are implemented here.

**The method** — an eleven-stage pathway from evidence to legacy, with weighted
requirements, quality gates, evidence propagation and output contracts. That is
the engine.

**The psychology** — five failure modes the conversation identified as the
likelier cause of failure than any shortage of care or rigour. Those are not
decoration; they are encoded as behavioural rules in the GPT instructions and as
mechanics in the engine:

| Risk from the conversation | Where it lives in the tool |
|---|---|
| Perfectionistic paralysis | Quality gates are *finite and enumerated*. A stage passes when its criteria pass, not when certainty is complete. The reversibility test is a required field in Evidence Architecture. |
| Caring about more than you can carry | Stage 0 requires an **explicit refusal boundary** and an outcome you accept accountability for. `dashboard` puts the whole portfolio in one view so attention can be allocated deliberately. |
| Identity fused to outcomes | Completion measures *process you control* — evidence produced, decisions mapped, capacity built — never whether the forest survived. |
| Expecting people to be rational | Audience Psychology is a weighted stage with a gate that **rejects any audience described only as needing to understand the science**. |
| Becoming indispensable | Legacy / Compounding requires a single-point-of-failure audit, a named successor, and someone else who can operate the method. The state record lives in a file, not in your head. |

---

## Install

No dependencies. Python 3.8+.

```bash
cd visibility-os
python3 visos.py --help
```

Optionally, so it reads the way the conversation designed it:

```bash
alias visos='python3 /path/to/visibility-os/visos.py'
```

---

## The six commands

The conversation deliberately avoided pretending these were native slash
commands — they are standardised phrases. Both forms work:

```bash
visos "START VISIBILITY OS" "Aglipay Forest Conservation"
visos STATUS
visos CONTINUE
visos "UPDATE PROJECT" --note "Found another population in Quirino"
visos GENERATE decision_brief
visos AUDIT "conference presentation"
visos DASHBOARD
```

### START VISIBILITY OS

Creates the project, calculates starting completion, names the first bottleneck.

```
$ visos start "Aglipay Forest Conservation"

AGLIPAY FOREST CONSERVATION — 0%
░░░░░░░░░░░░░░░░░░░░ 0%

Current stage:     0 — Project Intake
Bottleneck:        [0 Project Intake] Project identity and geographic boundary defined
Next action:       What exactly is this project, and where does it start and stop on a map?
```

### STATUS

What you read after three weeks away.

```
AGLIPAY FOREST CONSERVATION — 69%
██████████████░░░░░░ 69%

Build    ██████████░░  83.8%
Impact   █░░░░░░░░░░░   7.8%

Current stage:     5 — Message Architecture
Bottleneck:        [3 Decision Architecture] Evidence is sufficient for at least one
                   named decision (FAILED quality gate)
Evidence updates:  none pending
Architecture:      STRONG
Version:           Visibility Architecture v1.0

STATUS
   0 Project Intake         100.0%  COMPLETE
   1 Evidence Architecture  100.0%  COMPLETE
   2 Conservation Meaning   100.0%  COMPLETE
   3 Decision Architecture   95.0%  READY FOR REVIEW  · GATE 3/4
   4 Audience Psychology    100.0%  COMPLETE
   5 Message Architecture    71.2%  IN PROGRESS
   6 Visibility Assets       21.6%  IN PROGRESS
   ...
```

Note what the engine did there. The project has a decision brief outstanding,
but it ranked a *failed quality gate* higher: the evidence has not been shown
sufficient for any named decision. Writing the brief first would be building on
sand. Add `-v` to see the full leverage ranking.

### CONTINUE

You should not have to remember what you were doing.

```
$ visos continue

CONTINUE — Aglipay Forest Conservation
  Current stage:                3 — Decision Architecture
  Highest-leverage unfinished:  Evidence is sufficient for at least one named decision
  Required inputs:              available
  Recommendation:               Quality gate: Evidence is sufficient for at least one named decision
```

### UPDATE PROJECT

The propagation function — the part of the design most likely to earn its keep.
New evidence does not simply get appended; it invalidates what was derived from
the old evidence.

```
$ visos update --note "Found another population of the species in Quirino." --stage 1

UPDATE PROJECT — Aglipay Forest Conservation
  Propagates to:
     1 Evidence Architecture  9 components require revision; 5 gate criteria reopened
     2 Conservation Meaning   7 components require revision; 3 gate criteria reopened
     3 Decision Architecture  4 components require revision
     4 Audience Psychology    2 components require revision
     5 Message Architecture   5 components require revision
     6 Visibility Assets      2 components require revision
    10 Legacy / Compounding   1 component requires revision

  Completion remains 63% (was 69%), but 30 components now require revision.
  Architecture version updated: v1.1
```

Invalidated work is **flagged, not deleted**, and still counts toward
completion — hence "remains 63%, but 30 components require revision".

Propagation is surgical. Only requirements and gate criteria tagged
`evidence_sensitive` in the spec are touched: a new population record changes
the threat assessment and the core message, but not which language a community
reads in. Use `--all` to force the blunt version, `--affects 2 3` to narrow it.

### GENERATE

Refuses to write until the inputs exist.

```
$ visos generate donor_package

GENERATE — Donor package
  Cannot responsibly finalize Donor package.
  Missing: funding_proposition, funding_amount

  2 questions required:
    - What specifically would new funding enable that is not currently possible?
    - What amount is being requested, and over what period?
```

Answer with `visos ask funding_proposition "..."`. Eight output contracts ship:
`decision_brief`, `donor_package`, `policy_note`, `conference_presentation`,
`community_material`, `scientific_paper`, `influence_tracker`, `legacy_pack`.

### AUDIT

Scores an existing artefact against eight dimensions and the Five-Brain Test,
and supplies the project's own recorded position so the audit is not done from
memory. Warns when the artefact predates the current evidence base.

### DASHBOARD

The portfolio command centre — your brain should not have to retain it.

```
$ visos dashboard

CONSERVATION PORTFOLIO

PROJECT                             %  STAGE                  BOTTLENECK                  PRIORITY
Aglipay Forest Conservation       63%  5 Message Architecture Major claims are traceable  HIGH
Gomphandra coi EDGE               25%  0 Project Intake       Contradictory evidence is…  HIGH
ALL                               44%  (portfolio mean of 2 projects)
```

`visos dashboard --html board.html` writes a self-contained, theme-aware HTML
version.

---

## How completion is calculated

Nothing here is estimated.

```
credit           satisfied = 1.0   partial = 0.5   empty = 0.0

field_completion = Σ(requirement_weight × credit) / Σ(requirement_weight)
gate_fraction    = gate criteria passed / gate criteria total
effective        = field_completion × (0.80 + 0.20 × gate_fraction)

overall          = Σ(stage_weight × effective) / Σ(stage_weight)
```

A stage with every field filled and no gate criteria passed scores **80%, not
100%**. You cannot fill every box with garbage and receive 100% 🎉:

```
Field completion: 100%
Quality gate:     FAILED
Stage status:     80% — READY FOR REVIEW
```

### The bottleneck

```
leverage = stage_weight × item_weight × shortfall × dependency_multiplier
```

Downstream work is discounted while the stages it rests on are thin (floor
0.25) — assets built on weak evidence are not progress. Quality gate criteria
carry a ×1.5 priority scaled by how full the stage already is: fixing a gate
matters more once the content it judges actually exists.

**Architecture health** is reported separately from completion, because they are
different questions. A project can be 60% complete and `FRAGILE` — assets
running ahead of the evidence base, or assets with no decision attached.

### The stages

| # | Stage | Weight | Phase |
|---|-------|--------|-------|
| 0 | Project Intake | 4% | Build |
| 1 | Evidence Architecture | 18% | Build |
| 2 | Conservation Meaning | 12% | Build |
| 3 | Decision Architecture | 14% | Build |
| 4 | Audience Psychology | 10% | Build |
| 5 | Message Architecture | 10% | Build |
| 6 | Visibility Assets | 12% | Build |
| 7 | Distribution Strategy | 6% | Impact |
| 8 | Conversion / Action | 6% | Impact |
| 9 | Influence Tracking | 4% | Impact |
| 10 | Legacy / Compounding | 4% | Impact |

Build and Impact are reported separately as well as blended: building a
visibility package and achieving influence are different achievements.

`visos show 4` prints any stage in full — every requirement, its weight, its
question, and the gate.

---

## The Custom GPT

[`GPT_INSTRUCTIONS.md`](GPT_INSTRUCTIONS.md) is the system specification to paste
into the Custom GPT builder — the concrete task the conversation ended on.

It is **generated** from the same JSON the engine reads:

```bash
python3 tools/build_gpt_instructions.py
```

so the GPT and the engine cannot drift. A test fails if the committed file is
stale. The intended division of labour is unchanged from the design:

| Layer | Holds |
|---|---|
| **Custom GPT** | the method — stages, gates, commands, integrity rules |
| **ChatGPT Project** | the evidence — field notes, datasets, maps, stakeholders, drafts |
| **This engine** | the arithmetic, deterministically, and the state record |

Open the Project *first*, then invoke the GPT inside that Project chat — a
conversation begun with the GPT starts outside the Project.

---

## Editing the method

Everything the engine knows is data, in `architecture/`:

- `pathway.json` — stages, weights, requirements, quality gates, propagation
  graph, the Five-Brain Test
- `outputs.json` — GENERATE preflight contracts
- `audit.json` — the AUDIT rubric

Change a weight, add a requirement, tighten a gate, then regenerate the GPT
instructions. The tests enforce that stage weights sum to 100, that requirement
weights sum to 100 within every stage, that every output contract references a
requirement that exists, and that dependencies point upstream.

### One caveat, stated plainly

The **Five-Brain Test** is referenced in the source conversation but its
definition fell on pages that exported blank from the PDF. The five lenses in
`pathway.json` are a reconstruction consistent with the rest of the
architecture, and they are flagged `"provenance": "reconstructed"` there and in
the generated instructions. Replace that block with the original wording when it
is recovered — nothing else depends on the specific phrasing.

---

## Tests

```bash
python3 -m unittest discover -s tests -v
```

72 tests covering the spec's internal consistency, the completion arithmetic,
gate behaviour, bottleneck ranking, propagation, output preflight, the CLI, and
instruction drift.

## Try it

```bash
python3 examples/seed_demo.py --projects /tmp/demo
python3 visos.py --projects /tmp/demo dashboard
python3 visos.py --projects /tmp/demo status aglipay-forest-conservation -v
```

## Files

```
visibility-os/
├── visos.py                     entry point
├── visos/
│   ├── spec.py                  loads and validates architecture/
│   ├── state.py                 the VISIBILITY STATE record
│   ├── engine.py                completion, gates, bottleneck, propagation
│   ├── render.py                dashboards, state record, HTML portfolio
│   └── cli.py                   commands and phrase translation
├── architecture/                the method, as data
├── tools/build_gpt_instructions.py
├── GPT_INSTRUCTIONS.md          generated — paste into the GPT builder
├── examples/seed_demo.py
├── projects/                    one JSON per conservation project
└── tests/
```
