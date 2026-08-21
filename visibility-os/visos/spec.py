"""Loads and indexes the architecture specification.

The spec is data, not code: everything the engine knows about stages, weights,
requirements, quality gates, output contracts and the audit rubric lives in
``architecture/*.json``. Editing those files changes the OS without touching
the engine.
"""

import json
import os

ARCH_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "architecture")


class Spec:
    def __init__(self, arch_dir=ARCH_DIR):
        self.arch_dir = arch_dir
        self.pathway = self._load("pathway.json")
        self.outputs = self._load("outputs.json")
        self.audit = self._load("audit.json")
        self._validate()

    def _load(self, name):
        with open(os.path.join(self.arch_dir, name), encoding="utf-8") as fh:
            return json.load(fh)

    def _validate(self):
        total = sum(s["weight"] for s in self.stages)
        if total != 100:
            raise ValueError("stage weights must sum to 100, got %s" % total)
        for stage in self.stages:
            rw = sum(r["weight"] for r in stage["requirements"])
            if rw != 100:
                raise ValueError(
                    "requirement weights in stage %s must sum to 100, got %s" % (stage["id"], rw)
                )

    # -- accessors ---------------------------------------------------------

    @property
    def stages(self):
        return self.pathway["stages"]

    @property
    def version(self):
        return self.pathway["architecture_version"]

    @property
    def gate_floor(self):
        return self.pathway["gate_floor"]

    def stage(self, stage_id):
        for stage in self.stages:
            if stage["id"] == int(stage_id):
                return stage
        raise KeyError("no stage %s" % stage_id)

    def requirement(self, stage_id, req_id):
        for req in self.stage(stage_id)["requirements"]:
            if req["id"] == req_id:
                return req
        raise KeyError("no requirement %s in stage %s" % (req_id, stage_id))

    def gate_criterion(self, stage_id, crit_id):
        for crit in self.stage(stage_id)["quality_gate"]:
            if crit["id"] == crit_id:
                return crit
        raise KeyError("no gate criterion %s in stage %s" % (crit_id, stage_id))

    def phase_of(self, stage_id):
        for phase in self.pathway["phases"]:
            if int(stage_id) in phase["stages"]:
                return phase["id"]
        return None

    def output(self, output_id):
        for out in self.outputs["outputs"]:
            if out["id"] == output_id:
                return out
        raise KeyError("no output %s" % output_id)

    @property
    def brains(self):
        return self.pathway["five_brain_test"]["brains"]

    def downstream_of(self, stage_id, _seen=None):
        """Transitive closure of propagates_to - the stages new evidence reaches."""
        seen = set() if _seen is None else _seen
        for nxt in self.stage(stage_id).get("propagates_to", []):
            if nxt not in seen:
                seen.add(nxt)
                self.downstream_of(nxt, seen)
        return sorted(seen)

    def resolve_ref(self, ref):
        """'3.decision_owner' -> (3, 'decision_owner'). Raises if unknown."""
        stage_part, _, req_part = str(ref).partition(".")
        stage_id = int(stage_part)
        self.requirement(stage_id, req_part)
        return stage_id, req_part
