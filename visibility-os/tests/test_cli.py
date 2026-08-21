"""End-to-end tests for the command line surface."""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from visos.cli import _translate_phrases, main   # noqa: E402


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["--projects", self.dir] + list(argv))
        return code, buf.getvalue()

    def start(self, name="Aglipay Forest"):
        self.run_cli("start", name)
        return name

    # -- phrase translation ------------------------------------------------

    def test_phrases_translate_to_subcommands(self):
        self.assertEqual(_translate_phrases(["START", "VISIBILITY", "OS", "X"]), ["start", "X"])
        self.assertEqual(_translate_phrases(["STATUS"]), ["status"])
        self.assertEqual(_translate_phrases(["UPDATE", "PROJECT"]), ["update"])
        self.assertEqual(_translate_phrases(["status"]), ["status"])

    def test_longest_phrase_wins(self):
        # "UPDATE PROJECT" must not be shortened to "UPDATE" plus a stray arg
        self.assertEqual(_translate_phrases(["UPDATE", "PROJECT", "--note", "x"]),
                         ["update", "--note", "x"])

    # -- commands ----------------------------------------------------------

    def test_start_then_status(self):
        self.start()
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("AGLIPAY FOREST — 0%", out)

    def test_status_resolves_the_only_project_without_naming_it(self):
        self.start()
        self.assertEqual(self.run_cli("status")[0], 0)

    def test_status_refuses_to_guess_between_projects(self):
        self.start("One Forest")
        self.start("Two Forest")
        with self.assertRaises(SystemExit):
            self.run_cli("status")

    def test_status_with_no_projects_explains_itself(self):
        with self.assertRaises(SystemExit) as ctx:
            self.run_cli("status")
        self.assertIn("visos start", str(ctx.exception))

    def test_set_and_show(self):
        self.start()
        self.run_cli("set", "1.gaps", "satisfied", "--note", "no population estimate")
        code, out = self.run_cli("show", "1")
        self.assertEqual(code, 0)
        self.assertIn("[x]", out)
        self.assertIn("no population estimate", out)

    def test_set_rejects_an_unknown_requirement(self):
        self.start()
        with self.assertRaises(SystemExit):
            self.run_cli("set", "1.not_real", "satisfied")

    def test_gate_reports_the_failed_gate_line(self):
        self.start()
        for rid in ("indicators", "baseline", "evidence_of_use", "attribution",
                    "negative_results", "review_cadence"):
            self.run_cli("set", "9.%s" % rid, "satisfied")
        code, out = self.run_cli("gate", "9", "indicators_predefined", "fail")
        self.assertEqual(code, 0)
        self.assertIn("Quality gate: FAILED", out)

    def test_continue_names_the_next_action(self):
        self.start()
        code, out = self.run_cli("continue")
        self.assertEqual(code, 0)
        self.assertIn("Recommendation:", out)

    def test_generate_exits_nonzero_when_it_refuses(self):
        self.start()
        code, out = self.run_cli("generate", "decision_brief")
        self.assertEqual(code, 1)
        self.assertIn("Cannot responsibly finalize", out)
        self.assertIn("question", out)

    def test_update_reports_propagation(self):
        self.start()
        self.run_cli("set", "2.so_what", "satisfied")
        code, out = self.run_cli("update", "--note", "new population in Quirino", "--stage", "1")
        self.assertEqual(code, 0)
        self.assertIn("Architecture version updated: v1.1", out)
        self.assertIn("Conservation Meaning", out)

    def test_audit_lists_every_dimension_and_the_five_brains(self):
        self.start()
        code, out = self.run_cli("audit", "conference talk")
        self.assertEqual(code, 0)
        self.assertIn("EVIDENCE INTEGRITY", out)
        self.assertIn("FIVE-BRAIN TEST", out)
        self.assertIn("Decision-maker brain", out)

    def test_dashboard_lists_projects(self):
        self.start("One Forest")
        self.start("Two Forest")
        code, out = self.run_cli("dashboard")
        self.assertEqual(code, 0)
        self.assertIn("CONSERVATION PORTFOLIO", out)
        self.assertIn("One Forest", out)
        self.assertIn("Two Forest", out)

    def test_dashboard_html_is_written(self):
        self.start()
        path = os.path.join(self.dir, "board.html")
        self.assertEqual(self.run_cli("dashboard", "--html", path)[0], 0)
        with open(path, encoding="utf-8") as fh:
            page = fh.read()
        self.assertIn("Conservation Portfolio", page)

    def test_export_writes_the_state_record(self):
        self.start()
        path = os.path.join(self.dir, "STATE.md")
        self.assertEqual(self.run_cli("export", "-o", path)[0], 0)
        with open(path, encoding="utf-8") as fh:
            self.assertIn("# VISIBILITY STATE", fh.read())

    def test_priority_is_recorded_and_shown(self):
        self.start()
        self.run_cli("priority", "high")
        self.assertIn("HIGH", self.run_cli("dashboard")[1])

    def test_ask_satisfies_an_extra_input(self):
        self.start()
        self.run_cli("ask", "funding_proposition", "Two years of monitoring staff")
        out = self.run_cli("generate", "donor_package")[1]
        self.assertNotIn("What specifically would new funding enable", out)


if __name__ == "__main__":
    unittest.main()
