"""The engine: completion arithmetic, quality gates, bottleneck detection, propagation.

Nothing here estimates. Every percentage this module reports is computed from
the requirement weights in the spec and the recorded state of the project. A
stage that has every field filled but has not passed its quality gate cannot
reach 100%.
"""

from collections import OrderedDict

MATURITY = ("NOT STARTED", "SETUP", "IN PROGRESS", "READY FOR REVIEW", "COMPLETE")


def _credit(spec, entry):
    return spec.pathway["credit"][entry["status"]]


def stage_report(spec, state, stage_id):
    """Everything computable about one stage."""
    sspec = spec.stage(stage_id)
    sstate = state.stage(stage_id)

    weighted = 0.0
    stale_reqs = []
    unmet = []
    for req in sspec["requirements"]:
        entry = sstate["requirements"][req["id"]]
        credit = _credit(spec, entry)
        weighted += req["weight"] * credit
        if entry.get("stale") and credit > 0:
            stale_reqs.append(req["id"])
        if credit < 1.0:
            unmet.append(req["id"])

    field = weighted / 100.0 * 100.0  # requirement weights sum to 100

    gate = sspec["quality_gate"]
    passed = [c["id"] for c in gate if sstate["gate"].get(c["id"]) == "pass"]
    failed = [c["id"] for c in gate if sstate["gate"].get(c["id"]) == "fail"]
    unassessed = [c["id"] for c in gate if sstate["gate"].get(c["id"]) == "unassessed"]
    gate_fraction = (len(passed) / len(gate)) if gate else 1.0

    floor = spec.gate_floor
    effective = field * (floor + (1.0 - floor) * gate_fraction)

    if field == 0 and gate_fraction == 0:
        maturity = "NOT STARTED"
    elif field >= 100 and gate_fraction >= 1.0:
        maturity = "COMPLETE"
    elif field >= 100:
        maturity = "READY FOR REVIEW"
    elif field < 25:
        maturity = "SETUP"
    else:
        maturity = "IN PROGRESS"

    return {
        "id": sspec["id"],
        "name": sspec["name"],
        "weight": sspec["weight"],
        "phase": spec.phase_of(sspec["id"]),
        "field_completion": round(field, 1),
        "gate_passed": passed,
        "gate_failed": failed,
        "gate_unassessed": unassessed,
        "gate_fraction": round(gate_fraction, 3),
        "gate_ok": gate_fraction >= 1.0,
        "effective": round(effective, 1),
        "maturity": maturity,
        "stale": stale_reqs,
        "unmet": unmet,
    }


def report(spec, state):
    """Full project report: per-stage, per-phase and overall completion."""
    stages = OrderedDict()
    for sspec in spec.stages:
        stages[sspec["id"]] = stage_report(spec, state, sspec["id"])

    def weighted_over(ids):
        ids = [i for i in ids if i in stages]
        total_w = sum(stages[i]["weight"] for i in ids)
        if not total_w:
            return 0.0
        return round(sum(stages[i]["weight"] * stages[i]["effective"] for i in ids) / total_w, 1)

    phases = OrderedDict()
    for phase in spec.pathway["phases"]:
        phases[phase["id"]] = {
            "label": phase["label"],
            "completion": weighted_over(phase["stages"]),
            "stages": phase["stages"],
        }

    overall = weighted_over(list(stages))
    items = leverage_ranking(spec, state, stages)
    bottleneck = items[0] if items else None

    return {
        "project": state.name,
        "slug": state.slug,
        "pathway_version": state.data["pathway_version"],
        "architecture_version": state.data["architecture_version"],
        "overall": overall,
        "phases": phases,
        "stages": stages,
        "current_stage": current_stage(stages, state),
        "bottleneck": bottleneck,
        "leverage": items,
        "stale_total": sum(len(s["stale"]) for s in stages.values()),
        "health": architecture_health(stages),
    }


def current_stage(stages, state):
    """The stage the work is in: the first that is neither COMPLETE nor awaiting review.

    A stage sitting in READY FOR REVIEW is not blocking - its content exists and
    only its gate is outstanding - so the pointer moves past it.
    """
    for sid, rep in stages.items():
        if rep["maturity"] not in ("COMPLETE", "READY FOR REVIEW"):
            return sid
    return max(stages) if stages else 0


def _dependency_multiplier(spec, stages, stage_id):
    """Downstream work is worth less while the evidence it rests on is weak."""
    deps = spec.stage(stage_id).get("depends_on", [])
    if not deps:
        return 1.0
    weakest = min(stages[d]["effective"] for d in deps if d in stages) if deps else 100.0
    return max(spec.pathway["blocked_floor"], weakest / 100.0)


def leverage_ranking(spec, state, stages):
    """Rank every outstanding item by how much finishing it moves the project.

    leverage = stage weight x item weight x shortfall x dependency multiplier

    Quality-gate criteria scale with how full the stage already is: fixing a
    gate matters more once the content it judges actually exists.
    """
    items = []
    for sspec in spec.stages:
        sid = sspec["id"]
        rep = stages[sid]
        mult = _dependency_multiplier(spec, stages, sid)
        sstate = state.stage(sid)

        for req in sspec["requirements"]:
            entry = sstate["requirements"][req["id"]]
            credit = _credit(spec, entry)
            if credit < 1.0:
                shortfall = 1.0 - credit
                kind = "requirement"
            elif entry.get("stale"):
                shortfall = spec.pathway["stale_factor"]
                kind = "revision"
            else:
                continue
            items.append({
                "kind": kind,
                "stage": sid,
                "stage_name": sspec["name"],
                "id": req["id"],
                "label": req["label"],
                "action": req["prompt"],
                "leverage": round(rep["weight"] * req["weight"] * shortfall * mult / 100.0, 2),
            })

        gate = sspec["quality_gate"]
        if gate:
            per = 100.0 / len(gate)
            for crit in gate:
                if sstate["gate"].get(crit["id"]) == "pass":
                    continue
                failed = sstate["gate"].get(crit["id"]) == "fail"
                items.append({
                    "kind": "gate_failed" if failed else "gate",
                    "stage": sid,
                    "stage_name": sspec["name"],
                    "id": crit["id"],
                    "label": crit["label"],
                    "action": "Quality gate: %s" % crit["label"],
                    "leverage": round(
                        rep["weight"] * per * spec.pathway["gate_priority"]
                        * (rep["field_completion"] / 100.0) * mult / 100.0, 2),
                })

    items.sort(key=lambda i: (-i["leverage"], i["stage"]))
    return items


def architecture_health(stages):
    """Is the project built on something, or is it assets on top of thin evidence?"""
    evidence = stages.get(1, {}).get("effective", 0)
    decision = stages.get(3, {}).get("effective", 0)
    assets = stages.get(6, {}).get("effective", 0)
    if assets > evidence + 25:
        return "FRAGILE - assets are running ahead of the evidence base"
    if assets > 40 and decision < 40:
        return "FRAGILE - assets exist but no decision is attached to them"
    if evidence >= 80 and decision >= 60:
        return "STRONG"
    if evidence >= 50:
        return "DEVELOPING"
    return "EARLY"


def propagate(spec, state, origin_stage, note, affects=None, everything=False):
    """New evidence arrives. Mark everything downstream that it invalidates.

    Satisfied work stays counted - it is not deleted - but it is flagged stale
    so the dashboard can say 'still 61% complete, but three components now
    require revision'.

    Only requirements and gate criteria tagged ``evidence_sensitive`` in the
    spec are invalidated: a new population record does not unsettle which
    language a community reads in. Pass ``everything=True`` to invalidate the
    whole downstream reach regardless of tagging.
    """
    reach = [origin_stage] + spec.downstream_of(origin_stage)
    if affects is not None:
        reach = [s for s in reach if s in set(affects) | {origin_stage}]

    touched = {}
    for sid in reach:
        sstate = state.stage(sid)
        marked = []
        for req in spec.stage(sid)["requirements"]:
            if not (everything or req.get("evidence_sensitive")):
                continue
            entry = sstate["requirements"][req["id"]]
            if entry["status"] != "empty" and not entry["stale"]:
                entry["stale"] = True
                marked.append(req["id"])
        # A passed gate cannot survive evidence it never saw.
        regated = []
        for crit in spec.stage(sid)["quality_gate"]:
            if not (everything or crit.get("evidence_sensitive")):
                continue
            if sstate["gate"].get(crit["id"]) == "pass":
                sstate["gate"][crit["id"]] = "unassessed"
                regated.append(crit["id"])
        if marked or regated:
            touched[sid] = {"requirements": marked, "gate_reopened": regated}

    version = state.bump_pathway_version()
    state.data["evidence_log"].append({
        "note": note,
        "origin_stage": origin_stage,
        "stages_affected": sorted(touched),
        "pathway_version": version,
    })
    return {"touched": touched, "version": version, "reach": reach}


def preflight(spec, state, output_id):
    """GENERATE contract check. Returns what is missing, or an empty list."""
    out = spec.output(output_id)
    missing = []

    for ref in out["requires"]:
        sid, rid = spec.resolve_ref(ref)
        entry = state.req(sid, rid)
        req = spec.requirement(sid, rid)
        if _credit(spec, entry) < 1.0:
            missing.append({"type": "requirement", "ref": ref, "label": req["label"],
                            "question": req["prompt"]})
        elif entry.get("stale"):
            missing.append({"type": "stale", "ref": ref, "label": req["label"],
                            "question": "Revise after the latest evidence update: %s" % req["label"]})

    for sid in out.get("requires_gates", []):
        rep = stage_report(spec, state, sid)
        if not rep["gate_ok"]:
            outstanding = rep["gate_failed"] + rep["gate_unassessed"]
            missing.append({
                "type": "gate", "ref": str(sid),
                "label": "%s quality gate" % rep["name"],
                "question": "Resolve %d outstanding gate criteria in %s: %s" % (
                    len(outstanding), rep["name"],
                    ", ".join(spec.gate_criterion(sid, c)["label"] for c in outstanding)),
            })

    for extra in out.get("extra_inputs", []):
        if not state.data["inputs"].get(extra["id"]):
            missing.append({"type": "input", "ref": extra["id"], "label": extra["id"],
                            "question": extra["question"]})

    return out, missing
