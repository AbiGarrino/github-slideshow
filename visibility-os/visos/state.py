"""Project state: the canonical VISIBILITY STATE record.

The state file is the source of truth - not the chat history, not anyone's
memory. One JSON file per conservation project under ``projects/``.
"""

import datetime
import json
import os
import re

PROJECT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "projects")
STATUSES = ("empty", "partial", "satisfied")
GATE_STATES = ("unassessed", "pass", "fail")


def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValueError("project name must contain at least one alphanumeric character")
    return slug


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class State:
    def __init__(self, data, path):
        self.data = data
        self.path = path

    # -- lifecycle ---------------------------------------------------------

    @classmethod
    def create(cls, spec, name, project_dir=PROJECT_DIR):
        slug = slugify(name)
        path = os.path.join(project_dir, slug + ".json")
        if os.path.exists(path):
            raise FileExistsError("project already exists: %s" % path)
        data = {
            "name": name,
            "slug": slug,
            "architecture_version": spec.version,
            "pathway_version": "1.0",
            "created": _now(),
            "updated": _now(),
            "current_stage": 0,
            "priority": "MEDIUM",
            "inputs": {},
            "evidence_log": [],
            "generated": [],
            "audits": [],
            "stages": {},
        }
        for stage in spec.stages:
            data["stages"][str(stage["id"])] = {
                "requirements": {
                    r["id"]: {"status": "empty", "note": "", "stale": False, "updated": None}
                    for r in stage["requirements"]
                },
                "gate": {c["id"]: "unassessed" for c in stage["quality_gate"]},
            }
        return cls(data, path)

    @classmethod
    def load(cls, name, project_dir=PROJECT_DIR):
        slug = slugify(name)
        path = os.path.join(project_dir, slug + ".json")
        if not os.path.exists(path):
            raise FileNotFoundError("no project '%s' (looked in %s)" % (slug, project_dir))
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh), path)

    @staticmethod
    def list_all(project_dir=PROJECT_DIR):
        if not os.path.isdir(project_dir):
            return []
        return sorted(f[:-5] for f in os.listdir(project_dir) if f.endswith(".json"))

    def save(self):
        self.data["updated"] = _now()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")

    # -- accessors ---------------------------------------------------------

    @property
    def name(self):
        return self.data["name"]

    @property
    def slug(self):
        return self.data["slug"]

    def stage(self, stage_id):
        return self.data["stages"][str(int(stage_id))]

    def req(self, stage_id, req_id):
        return self.stage(stage_id)["requirements"][req_id]

    # -- mutation ----------------------------------------------------------

    def set_requirement(self, spec, stage_id, req_id, status, note=None):
        if status not in STATUSES:
            raise ValueError("status must be one of %s" % (STATUSES,))
        spec.requirement(stage_id, req_id)  # existence check
        entry = self.req(stage_id, req_id)
        entry["status"] = status
        entry["stale"] = False
        entry["updated"] = _now()
        if note is not None:
            entry["note"] = note
        return entry

    def set_gate(self, spec, stage_id, crit_id, value):
        if value not in GATE_STATES:
            raise ValueError("gate value must be one of %s" % (GATE_STATES,))
        spec.gate_criterion(stage_id, crit_id)  # existence check
        self.stage(stage_id)["gate"][crit_id] = value
        return value

    def set_input(self, key, value):
        self.data["inputs"][key] = value

    def bump_pathway_version(self, minor=True):
        major, _, mnr = self.data["pathway_version"].partition(".")
        if minor:
            self.data["pathway_version"] = "%s.%d" % (major, int(mnr) + 1)
        else:
            self.data["pathway_version"] = "%d.0" % (int(major) + 1)
        return self.data["pathway_version"]
