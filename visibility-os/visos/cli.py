"""Command line interface.

Supports both flag form (``visos status aglipay``) and the standardised command
phrases from the design conversation (``visos "START VISIBILITY OS"``,
``visos STATUS``, ``visos CONTINUE``, ``visos "UPDATE PROJECT" ...``).
"""

import argparse
import os
import sys

from . import engine, render
from .spec import Spec
from .state import PROJECT_DIR, State

PHRASES = {
    "START VISIBILITY OS": "start",
    "START": "start",
    "STATUS": "status",
    "CONTINUE": "continue",
    "UPDATE PROJECT": "update",
    "UPDATE": "update",
    "GENERATE": "generate",
    "AUDIT": "audit",
    "DASHBOARD": "dashboard",
}


def _resolve(args, project_dir):
    """Load a project by name, or the only one that exists."""
    name = getattr(args, "project", None)
    if not name:
        found = State.list_all(project_dir)
        if len(found) == 1:
            name = found[0]
        elif not found:
            raise SystemExit("No projects yet. Run: visos start \"<project name>\"")
        else:
            raise SystemExit("Several projects exist (%s). Name one." % ", ".join(found))
    return State.load(name, project_dir)


# -- commands --------------------------------------------------------------

def cmd_start(spec, args, project_dir):
    state = State.create(spec, args.name, project_dir)
    state.save()
    rep = engine.report(spec, state)
    print("Created project '%s' -> %s\n" % (state.name, os.path.relpath(state.path)))
    print(render.status(rep, spec))
    print("\nThe OS asks only structurally necessary questions. Start here:\n")
    for item in rep["leverage"][:5]:
        print("  [%d.%s] %s" % (item["stage"], item["id"], item["action"]))
    print("\nRecord an answer with:\n  visos set %s <stage>.<requirement> satisfied --note \"...\"" % state.slug)
    return 0


def cmd_status(spec, args, project_dir):
    state = _resolve(args, project_dir)
    print(render.status(engine.report(spec, state), spec, verbose=args.verbose))
    return 0


def cmd_continue(spec, args, project_dir):
    state = _resolve(args, project_dir)
    rep = engine.report(spec, state)
    bn = rep["bottleneck"]
    if not bn:
        print("Every stage is complete. Nothing to continue.")
        return 0
    state.data["current_stage"] = rep["current_stage"]
    state.save()
    cur = rep["stages"][rep["current_stage"]]
    print("CONTINUE — %s" % state.name)
    print("  Current stage:                %d — %s" % (cur["id"], cur["name"]))
    print("  Highest-leverage unfinished:  [%d %s] %s"
          % (bn["stage"], bn["stage_name"], bn["label"]))
    deps = spec.stage(bn["stage"]).get("depends_on", [])
    if deps:
        thin = [d for d in deps if rep["stages"][d]["effective"] < 50]
        print("  Required inputs:              %s" % (
            "available" if not thin else "WEAK — %s still thin (%s)" % (
                ", ".join("stage %d" % d for d in thin),
                ", ".join("%.0f%%" % rep["stages"][d]["effective"] for d in thin))))
    print("  Recommendation:               %s\n" % bn["action"])
    print("Next items after this one:")
    for item in rep["leverage"][1:5]:
        print("  %5.2f  [%d.%s] %s" % (item["leverage"], item["stage"], item["id"], item["label"]))
    return 0


def cmd_update(spec, args, project_dir):
    state = _resolve(args, project_dir)
    before = engine.report(spec, state)
    result = engine.propagate(spec, state, args.stage, args.note,
                              affects=args.affects, everything=args.all)
    state.save()
    after = engine.report(spec, state)
    print("UPDATE PROJECT — %s" % state.name)
    print("  New information: %s" % args.note)
    print("  Entered at stage %d — %s\n" % (args.stage, spec.stage(args.stage)["name"]))
    if result["touched"]:
        print("  Propagates to:")
        for sid, detail in sorted(result["touched"].items()):
            bits = []
            n = len(detail["requirements"])
            if n:
                bits.append("%d component%s require%s revision" % (n, "" if n == 1 else "s",
                                                                  "s" if n == 1 else ""))
            g = len(detail["gate_reopened"])
            if g:
                bits.append("%d gate criteri%s reopened" % (g, "on" if g == 1 else "a"))
            print("    %2d %-22s %s" % (sid, spec.stage(sid)["name"], "; ".join(bits)))
    else:
        print("  Nothing downstream had been completed yet — no revisions triggered.")
    print("\n  Completion remains %.0f%% (was %.0f%%), but %d components now require revision."
          % (after["overall"], before["overall"], after["stale_total"]))
    print("  Architecture version updated: v%s" % result["version"])
    return 0


def cmd_generate(spec, args, project_dir):
    state = _resolve(args, project_dir)
    out, missing = engine.preflight(spec, state, args.output)
    print("GENERATE — %s" % out["label"])
    print("  %s\n" % out["produces"])
    if not missing:
        print("  Preflight: PASSED")
        for ref in out["requires"]:
            sid, rid = spec.resolve_ref(ref)
            print("    ok  %s" % spec.requirement(sid, rid)["label"])
        for sid in out.get("requires_gates", []):
            print("    ok  %s quality gate" % spec.stage(sid)["name"])
        state.data["generated"].append({"output": out["id"],
                                        "pathway_version": state.data["pathway_version"]})
        state.save()
        print("\n  Cleared for production. Hand this contract to your writing environment:")
        print("    Produce the %s for %s using the project evidence base." % (out["label"], state.name))
        print("    Required inputs are satisfied at Visibility Architecture v%s."
              % state.data["pathway_version"])
        return 0
    print("  Cannot responsibly finalize %s." % out["label"])
    print("  Missing: %s\n" % ", ".join(m["label"] for m in missing))
    print("  %d question%s required:" % (len(missing), "" if len(missing) == 1 else "s"))
    for m in missing:
        print("    - %s" % m["question"])
    return 1


def cmd_audit(spec, args, project_dir):
    state = _resolve(args, project_dir)
    rep = engine.report(spec, state)
    print("AUDIT — %s" % (args.artefact or "current visibility package"))
    print("  Project: %s (v%s)\n" % (state.name, state.data["pathway_version"]))
    print("  Evaluate the artefact against each dimension. The OS supplies the")
    print("  project's own recorded position so the audit is not done from memory.\n")
    for dim in spec.audit["dimensions"]:
        print("  %s  (weight %d%%)" % (dim["label"].upper(), dim["weight"]))
        for check in dim["checks"]:
            print("    [ ] %s" % check)
        if dim["id"] == "five_brain_test":
            for brain in spec.brains:
                print("        %-22s %s" % (brain["label"] + ":", brain["question"]))
        print("")
    print("  PROJECT POSITION AT AUDIT TIME")
    for sid in (1, 2, 3, 4, 5):
        s = rep["stages"][sid]
        print("    %-24s %5.1f%%  gate %d/%d  %s" % (
            s["name"], s["effective"], len(s["gate_passed"]),
            len(s["gate_passed"]) + len(s["gate_failed"]) + len(s["gate_unassessed"]),
            s["maturity"]))
    if rep["stale_total"]:
        print("\n    WARNING: %d components are stale — the artefact may predate the"
              " current evidence base." % rep["stale_total"])
    state.data["audits"].append({"artefact": args.artefact,
                                 "pathway_version": state.data["pathway_version"]})
    state.save()
    return 0


def cmd_dashboard(spec, args, project_dir):
    reports = []
    for slug in State.list_all(project_dir):
        st = State.load(slug, project_dir)
        reports.append((engine.report(spec, st), st.data.get("priority", "MEDIUM")))
    reports.sort(key=lambda r: -r[0]["overall"])
    if args.html:
        path = os.path.abspath(args.html)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(render.portfolio_html(reports))
        print("Wrote %s" % path)
        return 0
    print(render.portfolio(reports))
    return 0


def cmd_set(spec, args, project_dir):
    state = _resolve(args, project_dir)
    sid, rid = spec.resolve_ref(args.ref)
    state.set_requirement(spec, sid, rid, args.status, args.note)
    state.save()
    rep = engine.report(spec, state)
    s = rep["stages"][sid]
    print("%s.%s = %s" % (sid, rid, args.status))
    print("  %-24s field %.0f%%  gate %d/%d  effective %.0f%%  %s" % (
        s["name"], s["field_completion"], len(s["gate_passed"]),
        len(s["gate_passed"]) + len(s["gate_failed"]) + len(s["gate_unassessed"]),
        s["effective"], s["maturity"]))
    print("  Project overall: %.0f%%" % rep["overall"])
    return 0


def cmd_gate(spec, args, project_dir):
    state = _resolve(args, project_dir)
    sid = int(args.stage)
    state.set_gate(spec, sid, args.criterion, args.value)
    state.save()
    rep = engine.report(spec, state)
    s = rep["stages"][sid]
    print("gate %d.%s = %s" % (sid, args.criterion, args.value))
    print("  %-24s effective %.0f%%  %s" % (s["name"], s["effective"], s["maturity"]))
    if s["field_completion"] >= 100 and not s["gate_ok"]:
        print("  Field completion: 100%%  |  Quality gate: FAILED  |  Stage status: %.0f%% — %s"
              % (s["effective"], s["maturity"]))
    return 0


def cmd_ask(spec, args, project_dir):
    state = _resolve(args, project_dir)
    state.set_input(args.key, args.value)
    state.save()
    print("input %s recorded" % args.key)
    return 0


def cmd_show(spec, args, project_dir):
    state = _resolve(args, project_dir)
    sid = int(args.stage)
    sspec = spec.stage(sid)
    rep = engine.stage_report(spec, state, sid)
    print("STAGE %d — %s   (weight %d%%)" % (sid, sspec["name"], sspec["weight"]))
    print("%s\n" % sspec["purpose"])
    print("REQUIREMENTS")
    for req in sspec["requirements"]:
        entry = state.req(sid, req["id"])
        mark = {"satisfied": "[x]", "partial": "[~]", "empty": "[ ]"}[entry["status"]]
        stale = " (STALE)" if entry.get("stale") else ""
        print("  %s %3d%%  %-22s %s%s" % (mark, req["weight"], req["id"], req["label"], stale))
        if entry["note"]:
            print("          note: %s" % entry["note"])
        elif entry["status"] == "empty":
            print("          %s" % req["prompt"])
    print("\nQUALITY GATE")
    for crit in sspec["quality_gate"]:
        val = state.stage(sid)["gate"][crit["id"]]
        mark = {"pass": "[x]", "fail": "[!]", "unassessed": "[ ]"}[val]
        print("  %s %-28s %s" % (mark, crit["id"], crit["label"]))
    print("\nField completion %.0f%%  ·  gate %d/%d  ·  effective %.0f%%  ·  %s" % (
        rep["field_completion"], len(rep["gate_passed"]),
        len(rep["gate_passed"]) + len(rep["gate_failed"]) + len(rep["gate_unassessed"]),
        rep["effective"], rep["maturity"]))
    return 0


def cmd_export(spec, args, project_dir):
    state = _resolve(args, project_dir)
    rep = engine.report(spec, state)
    text = render.state_record(rep, state, spec)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("Wrote %s" % os.path.abspath(args.out))
    else:
        print(text)
    return 0


def cmd_priority(spec, args, project_dir):
    state = _resolve(args, project_dir)
    state.data["priority"] = args.level.upper()
    state.save()
    print("%s priority = %s" % (state.name, state.data["priority"]))
    return 0


# -- parser ----------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(
        prog="visos", description="Conservation Visibility OS — project-control system "
                                  "for conservation influence.")
    p.add_argument("--projects", default=PROJECT_DIR, help="project state directory")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("start", help="START VISIBILITY OS — create a project")
    sp.add_argument("name")
    sp.set_defaults(func=cmd_start)

    sp = sub.add_parser("status", help="STATUS — the dashboard")
    sp.add_argument("project", nargs="?")
    sp.add_argument("-v", "--verbose", action="store_true", help="show leverage ranking")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("continue", help="CONTINUE — resume at the highest-leverage item")
    sp.add_argument("project", nargs="?")
    sp.set_defaults(func=cmd_continue)

    sp = sub.add_parser("update", help="UPDATE PROJECT — new evidence, with propagation")
    sp.add_argument("project", nargs="?")
    sp.add_argument("--note", required=True, help="what the new information is")
    sp.add_argument("--stage", type=int, default=1, help="stage the information enters at")
    sp.add_argument("--affects", type=int, nargs="*", default=None,
                    help="limit propagation to these stages")
    sp.add_argument("--all", action="store_true",
                    help="invalidate everything downstream, not only evidence-sensitive items")
    sp.set_defaults(func=cmd_update)

    sp = sub.add_parser("generate", help="GENERATE — preflight an output, then produce it")
    sp.add_argument("output")
    sp.add_argument("project", nargs="?")
    sp.set_defaults(func=cmd_generate)

    sp = sub.add_parser("audit", help="AUDIT — score an artefact against the rubric")
    sp.add_argument("artefact", nargs="?")
    sp.add_argument("--project", help="project the artefact belongs to")
    sp.set_defaults(func=cmd_audit)

    sp = sub.add_parser("dashboard", help="DASHBOARD — the portfolio view")
    sp.add_argument("--html", metavar="PATH", help="write a self-contained HTML dashboard")
    sp.set_defaults(func=cmd_dashboard)

    sp = sub.add_parser("set", help="record a requirement")
    sp.add_argument("ref", help="e.g. 3.decision_owner")
    sp.add_argument("status", choices=("satisfied", "partial", "empty"))
    sp.add_argument("--project")
    sp.add_argument("--note")
    sp.set_defaults(func=cmd_set)

    sp = sub.add_parser("gate", help="assess a quality gate criterion")
    sp.add_argument("stage", type=int)
    sp.add_argument("criterion")
    sp.add_argument("value", choices=("pass", "fail", "unassessed"))
    sp.add_argument("--project")
    sp.set_defaults(func=cmd_gate)

    sp = sub.add_parser("show", help="show one stage in full")
    sp.add_argument("stage", type=int)
    sp.add_argument("--project")
    sp.set_defaults(func=cmd_show)

    sp = sub.add_parser("ask", help="record an extra input a GENERATE contract needs")
    sp.add_argument("key")
    sp.add_argument("value")
    sp.add_argument("--project")
    sp.set_defaults(func=cmd_ask)

    sp = sub.add_parser("export", help="write the VISIBILITY STATE record as markdown")
    sp.add_argument("project", nargs="?")
    sp.add_argument("-o", "--out")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("priority", help="set portfolio priority")
    sp.add_argument("level", choices=("high", "medium", "med", "low", "long-term"))
    sp.add_argument("--project")
    sp.set_defaults(func=cmd_priority)

    return p


def _translate_phrases(argv):
    """Let the standardised command phrases work as entered."""
    if not argv:
        return argv
    for phrase in sorted(PHRASES, key=len, reverse=True):
        words = phrase.split()
        if [a.upper() for a in argv[:len(words)]] == words:
            return [PHRASES[phrase]] + argv[len(words):]
    return argv


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv = _translate_phrases(argv)
    args = build_parser().parse_args(argv)
    spec = Spec()
    try:
        return args.func(spec, args, args.projects)
    except (FileNotFoundError, FileExistsError, KeyError, ValueError) as exc:
        raise SystemExit("error: %s" % exc)
