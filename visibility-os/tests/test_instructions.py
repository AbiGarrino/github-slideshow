"""The generated GPT instructions must never drift from the architecture spec."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from build_gpt_instructions import build      # noqa: E402
from visos.spec import Spec                   # noqa: E402


class TestInstructions(unittest.TestCase):
    def setUp(self):
        self.spec = Spec()
        self.path = os.path.join(ROOT, "GPT_INSTRUCTIONS.md")
        with open(self.path, encoding="utf-8") as fh:
            self.committed = fh.read()

    def test_committed_file_matches_the_spec(self):
        self.assertEqual(
            build(self.spec), self.committed,
            "GPT_INSTRUCTIONS.md is stale — run: python3 tools/build_gpt_instructions.py")

    def test_every_stage_is_documented(self):
        for stage in self.spec.stages:
            self.assertIn("Stage %d — %s" % (stage["id"], stage["name"]), self.committed)

    def test_every_requirement_is_documented(self):
        for stage in self.spec.stages:
            for req in stage["requirements"]:
                self.assertIn(req["label"], self.committed,
                              "%s.%s missing" % (stage["id"], req["id"]))

    def test_every_gate_criterion_is_documented(self):
        for stage in self.spec.stages:
            for crit in stage["quality_gate"]:
                self.assertIn(crit["label"], self.committed)

    def test_every_command_phrase_is_documented(self):
        for phrase in ("START VISIBILITY OS", "STATUS", "CONTINUE", "UPDATE PROJECT",
                       "GENERATE", "AUDIT", "DASHBOARD"):
            self.assertIn("### %s" % phrase, self.committed)

    def test_the_gate_floor_is_stated_numerically(self):
        self.assertIn("%.2f" % self.spec.gate_floor, self.committed)

    def test_the_five_psychological_rules_are_present(self):
        for marker in ("Diminishing returns on certainty", "Attention is scarcer than funding",
                       "Judge the process", "the evidence is obvious",
                       "become unnecessary"):
            self.assertIn(marker, self.committed)

    def test_provenance_of_the_five_brain_test_is_disclosed(self):
        self.assertIn("Note on provenance", self.committed)


if __name__ == "__main__":
    unittest.main()
