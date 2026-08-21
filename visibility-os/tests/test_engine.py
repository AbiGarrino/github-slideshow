"""Tests for the Visibility OS engine.

Run:  python3 -m unittest discover -s tests -v
"""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from visos import engine, render          # noqa: E402
from visos.spec import Spec               # noqa: E402
from visos.state import State, slugify    # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.spec = Spec()
        self.state = State.create(self.spec, "Test Forest", self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def fill_stage(self, stage_id, status="satisfied", gate=None):
        for req in self.spec.stage(stage_id)["requirements"]:
            self.state.set_requirement(self.spec, stage_id, req["id"], status)
        for crit in self.spec.stage(stage_id)["quality_gate"]:
            self.state.set_gate(self.spec, stage_id, crit["id"], gate or "unassessed")


class TestSpec(Base):
    def test_stage_weights_sum_to_100(self):
        self.assertEqual(sum(s["weight"] for s in self.spec.stages), 100)

    def test_requirement_weights_sum_to_100_per_stage(self):
        for stage in self.spec.stages:
            self.assertEqual(sum(r["weight"] for r in stage["requirements"]), 100,
                             "stage %s" % stage["id"])

    def test_requirement_ids_unique_within_stage(self):
        for stage in self.spec.stages:
            ids = [r["id"] for r in stage["requirements"]]
            self.assertEqual(len(ids), len(set(ids)), "stage %s" % stage["id"])

    def test_every_stage_has_a_quality_gate(self):
        for stage in self.spec.stages:
            self.assertTrue(stage["quality_gate"], "stage %s has no gate" % stage["id"])

    def test_every_requirement_has_a_prompt(self):
        for stage in self.spec.stages:
            for req in stage["requirements"]:
                self.assertTrue(req.get("prompt"), "%s.%s" % (stage["id"], req["id"]))

    def test_output_contracts_reference_real_requirements(self):
        for out in self.spec.outputs["outputs"]:
            for ref in out["requires"]:
                self.spec.resolve_ref(ref)  # raises if unknown
            for sid in out.get("requires_gates", []):
                self.spec.stage(sid)

    def test_dependency_graph_has_no_forward_reference_cycles(self):
        for stage in self.spec.stages:
            self.assertNotIn(stage["id"], self.spec.downstream_of(stage["id"]),
                             "stage %s reaches itself" % stage["id"])

    def test_dependencies_point_upstream(self):
        for stage in self.spec.stages:
            for dep in stage.get("depends_on", []):
                self.assertLess(dep, stage["id"])


class TestCompletion(Base):
    def test_empty_project_is_zero(self):
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["overall"], 0.0)
        self.assertEqual(rep["stages"][0]["maturity"], "NOT STARTED")

    def test_partial_credit_is_half(self):
        self.fill_stage(1, "partial")
        self.assertEqual(engine.stage_report(self.spec, self.state, 1)["field_completion"], 50.0)

    def test_full_fields_without_gate_cannot_reach_100(self):
        self.fill_stage(1, "satisfied")
        rep = engine.stage_report(self.spec, self.state, 1)
        self.assertEqual(rep["field_completion"], 100.0)
        self.assertEqual(rep["effective"], 80.0)     # gate_floor
        self.assertEqual(rep["maturity"], "READY FOR REVIEW")
        self.assertFalse(rep["gate_ok"])

    def test_full_fields_with_gate_reaches_100(self):
        self.fill_stage(1, "satisfied", gate="pass")
        rep = engine.stage_report(self.spec, self.state, 1)
        self.assertEqual(rep["effective"], 100.0)
        self.assertEqual(rep["maturity"], "COMPLETE")

    def test_failed_gate_scores_same_as_unassessed(self):
        self.fill_stage(1, "satisfied", gate="fail")
        self.assertEqual(engine.stage_report(self.spec, self.state, 1)["effective"], 80.0)

    def test_gate_credit_is_proportional(self):
        self.fill_stage(1, "satisfied")
        gate = self.spec.stage(1)["quality_gate"]
        self.state.set_gate(self.spec, 1, gate[0]["id"], "pass")
        # 1 of 5 gate criteria: 100 * (0.8 + 0.2 * 0.2) = 84
        self.assertEqual(engine.stage_report(self.spec, self.state, 1)["effective"], 84.0)

    def test_overall_is_stage_weighted(self):
        self.fill_stage(1, "satisfied", gate="pass")   # weight 18
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["overall"], 18.0)

    def test_heavier_stage_moves_the_needle_more(self):
        self.fill_stage(9, "satisfied", gate="pass")   # weight 4
        light = engine.report(self.spec, self.state)["overall"]
        self.fill_stage(1, "satisfied", gate="pass")   # weight 18
        both = engine.report(self.spec, self.state)["overall"]
        self.assertEqual(light, 4.0)
        self.assertEqual(both, 22.0)

    def test_completed_project_is_100(self):
        for stage in self.spec.stages:
            self.fill_stage(stage["id"], "satisfied", gate="pass")
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["overall"], 100.0)
        self.assertIsNone(rep["bottleneck"])

    def test_phases_are_reported_separately(self):
        self.fill_stage(1, "satisfied", gate="pass")
        rep = engine.report(self.spec, self.state)
        self.assertGreater(rep["phases"]["build"]["completion"], 0)
        self.assertEqual(rep["phases"]["impact"]["completion"], 0)


class TestBottleneck(Base):
    def test_empty_project_starts_at_intake(self):
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["bottleneck"]["stage"], 0)

    def test_current_stage_skips_stages_awaiting_review_only(self):
        self.fill_stage(0, "satisfied", gate="pass")
        self.fill_stage(1, "satisfied")            # fields done, gate open
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["stages"][1]["maturity"], "READY FOR REVIEW")
        self.assertEqual(rep["current_stage"], 2)

    def test_gate_outranks_fields_once_a_stage_is_full(self):
        self.fill_stage(0, "satisfied", gate="pass")
        self.fill_stage(1, "satisfied")            # full fields, no gate
        rep = engine.report(self.spec, self.state)
        self.assertEqual(rep["bottleneck"]["stage"], 1)
        self.assertIn(rep["bottleneck"]["kind"], ("gate", "gate_failed"))

    def test_downstream_work_is_discounted_while_upstream_is_thin(self):
        stages = {s["id"]: engine.stage_report(self.spec, self.state, s["id"])
                  for s in self.spec.stages}
        self.assertEqual(engine._dependency_multiplier(self.spec, stages, 0), 1.0)
        self.assertEqual(engine._dependency_multiplier(self.spec, stages, 6),
                         self.spec.pathway["blocked_floor"])

    def test_leverage_is_sorted_descending(self):
        items = engine.report(self.spec, self.state)["leverage"]
        self.assertEqual(items, sorted(items, key=lambda i: (-i["leverage"], i["stage"])))


class TestHealth(Base):
    def test_assets_ahead_of_evidence_is_fragile(self):
        self.fill_stage(6, "satisfied", gate="pass")
        self.assertIn("FRAGILE", engine.report(self.spec, self.state)["health"])

    def test_strong_needs_evidence_and_decisions(self):
        for sid in (0, 1, 2, 3):
            self.fill_stage(sid, "satisfied", gate="pass")
        self.assertEqual(engine.report(self.spec, self.state)["health"], "STRONG")


class TestPropagation(Base):
    def setUp(self):
        super().setUp()
        for sid in (0, 1, 2, 3, 4, 5):
            self.fill_stage(sid, "satisfied", gate="pass")

    def test_new_evidence_marks_downstream_stale(self):
        before = engine.report(self.spec, self.state)["overall"]
        result = engine.propagate(self.spec, self.state, 1, "new population found")
        after = engine.report(self.spec, self.state)
        self.assertIn(2, result["touched"])
        self.assertIn(5, result["touched"])
        self.assertGreater(after["stale_total"], 0)
        self.assertLess(after["overall"], before)   # reopened gates cost completion

    def test_stale_work_is_not_deleted(self):
        engine.propagate(self.spec, self.state, 1, "new population found")
        self.assertEqual(engine.stage_report(self.spec, self.state, 2)["field_completion"], 100.0)

    def test_only_evidence_sensitive_items_are_invalidated(self):
        result = engine.propagate(self.spec, self.state, 1, "new population found")
        touched = set(result["touched"].get(5, {}).get("requirements", []))
        self.assertIn("core_message", touched)
        self.assertNotIn("language", touched)   # a new record does not change the language

    def test_everything_flag_invalidates_the_whole_reach(self):
        result = engine.propagate(self.spec, self.state, 1, "taxonomy revised", everything=True)
        self.assertIn("language", result["touched"][5]["requirements"])

    def test_affects_limits_the_reach(self):
        result = engine.propagate(self.spec, self.state, 1, "minor correction", affects=[2])
        self.assertEqual(set(result["touched"]), {1, 2})

    def test_pathway_version_bumps_and_is_logged(self):
        self.assertEqual(self.state.data["pathway_version"], "1.0")
        engine.propagate(self.spec, self.state, 1, "new population found")
        self.assertEqual(self.state.data["pathway_version"], "1.1")
        self.assertEqual(len(self.state.data["evidence_log"]), 1)

    def test_reassessing_clears_stale(self):
        engine.propagate(self.spec, self.state, 1, "new population found")
        self.state.set_requirement(self.spec, 2, "so_what", "satisfied")
        self.assertFalse(self.state.req(2, "so_what")["stale"])


class TestGenerate(Base):
    def test_refuses_when_inputs_are_missing(self):
        out, missing = engine.preflight(self.spec, self.state, "decision_brief")
        self.assertTrue(missing)
        self.assertTrue(all(m["question"] for m in missing))

    def test_donor_package_asks_for_the_funding_proposition(self):
        _, missing = engine.preflight(self.spec, self.state, "donor_package")
        self.assertIn("funding_proposition", [m["ref"] for m in missing])

    def test_passes_when_everything_is_satisfied(self):
        for stage in self.spec.stages:
            self.fill_stage(stage["id"], "satisfied", gate="pass")
        for extra in self.spec.output("donor_package")["extra_inputs"]:
            self.state.set_input(extra["id"], "answered")
        _, missing = engine.preflight(self.spec, self.state, "donor_package")
        self.assertEqual(missing, [])

    def test_stale_inputs_block_generation(self):
        for stage in self.spec.stages:
            self.fill_stage(stage["id"], "satisfied", gate="pass")
        _, before = engine.preflight(self.spec, self.state, "decision_brief")
        self.assertEqual(before, [])
        engine.propagate(self.spec, self.state, 1, "new population found")
        _, after = engine.preflight(self.spec, self.state, "decision_brief")
        self.assertTrue(after)


class TestState(Base):
    def test_slugify(self):
        self.assertEqual(slugify("Gomphandra coi EDGE"), "gomphandra-coi-edge")
        self.assertEqual(slugify("San Ildefonso Peninsula!"), "san-ildefonso-peninsula")
        with self.assertRaises(ValueError):
            slugify("!!!")

    def test_roundtrip(self):
        self.state.set_requirement(self.spec, 1, "gaps", "partial", note="no population estimate")
        self.state.save()
        again = State.load("Test Forest", self.dir)
        self.assertEqual(again.req(1, "gaps")["note"], "no population estimate")

    def test_duplicate_project_is_refused(self):
        self.state.save()
        with self.assertRaises(FileExistsError):
            State.create(self.spec, "Test Forest", self.dir)

    def test_unknown_requirement_is_refused(self):
        with self.assertRaises(KeyError):
            self.state.set_requirement(self.spec, 1, "not_a_requirement", "satisfied")

    def test_invalid_status_is_refused(self):
        with self.assertRaises(ValueError):
            self.state.set_requirement(self.spec, 1, "gaps", "mostly-done")


class TestRender(Base):
    def test_bar_endpoints(self):
        self.assertEqual(render.bar(0), render.EMPTY * render.BAR_WIDTH)
        self.assertEqual(render.bar(100), render.FULL * render.BAR_WIDTH)
        self.assertEqual(len(render.bar(37)), render.BAR_WIDTH)

    def test_status_mentions_the_bottleneck(self):
        text = render.status(engine.report(self.spec, self.state), self.spec)
        self.assertIn("Bottleneck:", text)
        self.assertIn("Next action:", text)

    def test_state_record_is_markdown(self):
        rep = engine.report(self.spec, self.state)
        text = render.state_record(rep, self.state, self.spec)
        self.assertIn("# VISIBILITY STATE", text)
        self.assertIn("## CURRENT BOTTLENECK", text)

    def test_portfolio_html_is_self_contained(self):
        rep = engine.report(self.spec, self.state)
        page = render.portfolio_html([(rep, "HIGH")])
        self.assertIn("<title>", page)
        self.assertNotIn("http://", page)
        self.assertNotIn("<script", page)

    def test_empty_portfolio_does_not_crash(self):
        self.assertIn("no projects yet", render.portfolio([]))


if __name__ == "__main__":
    unittest.main()
