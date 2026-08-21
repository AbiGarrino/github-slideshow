#!/usr/bin/env python3
"""Seed two demonstration projects so the dashboard has something to show.

Usage:  python3 examples/seed_demo.py [--projects DIR]

The completion figures these produce are not chosen. They are whatever the
engine computes from the recorded state below.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from visos import engine, render                      # noqa: E402
from visos.spec import Spec                           # noqa: E402
from visos.state import PROJECT_DIR, State            # noqa: E402

AGLIPAY = {
    0: (["project_identity", "conservation_target", "why_now", "accountable_outcome",
         "scope_refusal", "existing_material"], []),
    1: (["claims_inventory", "evidence_traceability", "uncertainty", "gaps",
         "contradictions", "sufficiency", "reversibility", "data_provenance", "peer_check"], []),
    2: (["so_what", "threat_assessment", "irreplaceability", "consequence_of_inaction",
         "consequence_of_action", "scale", "non_biological_value", "meaning_without_jargon"], []),
    3: (["decisions_identified", "decision_owner", "instrument", "timing",
         "decision_inputs", "veto_points", "current_default", "feasibility"], []),
    4: (["priority_audiences", "decision_power", "identity", "incentives", "stakes",
         "framing", "friction", "messenger", "agency", "prioritisation"], []),
    5: (["core_message", "ask", "evidence_claim_line", "framing_applied", "proof_points",
         "narrative"], ["objections", "language"]),
    6: (["asset_plan"], ["visual_assets", "scientific_output"]),
    9: ([], ["indicators", "baseline"]),
    10: (["documented_method"], ["data_infrastructure"]),
}
AGLIPAY_GATES = {
    0: {"outcome_is_worldly": "pass", "bottleneck_rule": "pass", "refusal_is_usable": "pass"},
    1: {"claims_traceable": "pass", "uncertainty_documented": "pass", "gaps_visible": "pass",
        "contradictions_acknowledged": "pass", "sufficient_for_decisions": "pass"},
    2: {"derived_not_asserted": "pass", "inaction_falsifiable": "pass", "restatable": "pass",
        "confidence_respected": "pass"},
    3: {"reachable_owner": "pass", "real_instrument": "pass", "default_explicit": "pass",
        "evidence_carries_one": "fail"},
    4: {"incentive_in_their_terms": "pass", "messenger_not_you": "pass",
        "not_just_ignorance": "pass", "barriers_are_real": "pass"},
}
AGLIPAY_NOTES = {
    "0.accountable_outcome": "Aglipay watershed forest remains under a protective land-use "
                             "designation and is not converted for the access road.",
    "0.scope_refusal": "No new floristic inventory outside the watershed boundary; no national "
                       "policy work; support only, no lead role, on adjacent LGU projects.",
    "3.decision_owner": "Municipal Council of Aglipay — land use committee chair.",
    "3.instrument": "Municipal zoning ordinance amendment, plus the CLUP revision cycle.",
    "4.messenger": "Provincial DENR forester who already advises the council on watershed matters.",
    "6.asset_plan": "Decision brief, community poster (Ilocano/Ilongot), species factsheet, "
                    "watershed map, journal note.",
}

GCOI = {
    0: (["project_identity", "conservation_target", "why_now", "accountable_outcome"],
        ["scope_refusal", "existing_material"]),
    1: (["claims_inventory", "evidence_traceability", "uncertainty", "gaps", "data_provenance"],
        ["contradictions", "sufficiency"]),
    2: (["so_what", "irreplaceability", "scale"], ["threat_assessment", "consequence_of_inaction"]),
    3: (["decisions_identified"], ["decision_owner"]),
    4: ([], ["priority_audiences"]),
    10: (["documented_method"], []),
}
GCOI_GATES = {
    0: {"outcome_is_worldly": "pass", "bottleneck_rule": "pass", "refusal_is_usable": "unassessed"},
    1: {"claims_traceable": "pass", "uncertainty_documented": "pass", "gaps_visible": "pass",
        "contradictions_acknowledged": "unassessed", "sufficient_for_decisions": "fail"},
}
GCOI_NOTES = {
    "0.accountable_outcome": "Gomphandra coi has a published, defensible conservation "
                             "assessment and at least one secured population.",
    "1.gaps": "Distribution known from three collections only; no population estimate; "
              "no phenology data.",
}


def apply(spec, state, plan, gates, notes):
    for sid, (satisfied, partial) in plan.items():
        for rid in satisfied:
            state.set_requirement(spec, sid, rid, "satisfied", notes.get("%d.%s" % (sid, rid)))
        for rid in partial:
            state.set_requirement(spec, sid, rid, "partial", notes.get("%d.%s" % (sid, rid)))
    for sid, crits in gates.items():
        for cid, value in crits.items():
            state.set_gate(spec, sid, cid, value)


def build(spec, name, plan, gates, notes, priority, project_dir):
    try:
        state = State.create(spec, name, project_dir)
    except FileExistsError:
        state = State.load(name, project_dir)
    apply(spec, state, plan, gates, notes)
    state.data["priority"] = priority
    state.save()
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--projects", default=PROJECT_DIR)
    args = ap.parse_args()
    os.makedirs(args.projects, exist_ok=True)
    spec = Spec()

    a = build(spec, "Aglipay Forest Conservation", AGLIPAY, AGLIPAY_GATES,
              AGLIPAY_NOTES, "HIGH", args.projects)
    g = build(spec, "Gomphandra coi EDGE", GCOI, GCOI_GATES, GCOI_NOTES, "HIGH", args.projects)

    for state in (a, g):
        print(render.status(engine.report(spec, state), spec))
        print("\n" + "=" * 62 + "\n")


if __name__ == "__main__":
    main()
