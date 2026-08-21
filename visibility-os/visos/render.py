"""Rendering: STATUS dashboards, the VISIBILITY STATE record, portfolio views."""

import html

BAR_WIDTH = 20
FULL, EMPTY = "█", "░"


def bar(pct, width=BAR_WIDTH):
    filled = int(round(pct / 100.0 * width))
    return FULL * filled + EMPTY * (width - filled)


def _clip(text, width):
    """Truncate on a word boundary where possible, so names stay readable."""
    if len(text) <= width:
        return text
    cut = text[:width - 1]
    if " " in cut[width // 2:]:
        cut = cut[:cut.rindex(" ")]
    return cut + "\u2026"


def _stage_line(rep):
    flag = ""
    if rep["stale"]:
        flag = "  · %d NEED REVISION" % len(rep["stale"])
    elif rep["maturity"] == "READY FOR REVIEW":
        flag = "  · GATE %d/%d" % (len(rep["gate_passed"]),
                                        len(rep["gate_passed"]) + len(rep["gate_failed"]) + len(rep["gate_unassessed"]))
    return ("%2d %-22s %5.1f%%  %-16s%s" % (
        rep["id"], rep["name"], rep["effective"], rep["maturity"], flag)).rstrip()


def status(rep, spec, verbose=False):
    """The STATUS dashboard - what you read after three weeks away."""
    out = []
    out.append("%s — %.0f%%" % (rep["project"].upper(), rep["overall"]))
    out.append("%s %.0f%%" % (bar(rep["overall"]), rep["overall"]))
    out.append("")
    for phase in rep["phases"].values():
        out.append("%-8s %s %5.1f%%" % (phase["label"], bar(phase["completion"], 12), phase["completion"]))
    out.append("")

    cur = rep["stages"][rep["current_stage"]]
    out.append("Current stage:     %d — %s" % (cur["id"], cur["name"]))
    bn = rep["bottleneck"]
    if bn:
        kind = {"gate": "quality gate", "gate_failed": "FAILED quality gate",
                "revision": "revision", "requirement": "requirement"}[bn["kind"]]
        out.append("Bottleneck:        [%d %s] %s (%s)" % (bn["stage"], bn["stage_name"], bn["label"], kind))
        out.append("Next action:       %s" % bn["action"])
    else:
        out.append("Bottleneck:        none — every stage is complete")
        out.append("Next action:       run AUDIT on the finished package")
    out.append("Evidence updates:  %s" % ("none pending" if not rep["stale_total"]
                                          else "%d components require revision" % rep["stale_total"]))
    out.append("Architecture:      %s" % rep["health"])
    out.append("Version:           Visibility Architecture v%s (engine spec v%s)"
               % (rep["pathway_version"], rep["architecture_version"]))
    out.append("")
    out.append("STATUS")
    for srep in rep["stages"].values():
        out.append("  " + _stage_line(srep))

    if verbose:
        out.append("")
        out.append("HIGHEST-LEVERAGE OUTSTANDING ITEMS")
        for item in rep["leverage"][:10]:
            out.append("  %5.2f  [%d %s] %s" % (item["leverage"], item["stage"],
                                                item["stage_name"], item["label"]))
    return "\n".join(out)


def state_record(rep, state, spec):
    """The canonical VISIBILITY STATE record, as markdown."""
    out = ["# VISIBILITY STATE", "", "**PROJECT**  ", state.name, "",
           "**VISIBILITY PATHWAY**  ",
           "Overall Completion: %.0f%%  " % rep["overall"]]
    for phase in rep["phases"].values():
        out.append("%s phase: %.0f%%  " % (phase["label"], phase["completion"]))
    cur = rep["stages"][rep["current_stage"]]
    out += ["", "Current Stage:  ", "%d — %s" % (cur["id"], cur["name"]), "",
            "```", bar(rep["overall"]) + " %.0f%%" % rep["overall"], "```", "",
            "## STATUS", "", "| # | Stage | Weight | Field | Gate | Effective | State |",
            "|---|-------|--------|-------|------|-----------|-------|"]
    for s in rep["stages"].values():
        gate_total = len(s["gate_passed"]) + len(s["gate_failed"]) + len(s["gate_unassessed"])
        out.append("| %d | %s | %d%% | %.0f%% | %d/%d | **%.0f%%** | %s%s |" % (
            s["id"], s["name"], s["weight"], s["field_completion"],
            len(s["gate_passed"]), gate_total, s["effective"], s["maturity"],
            " · revision needed" if s["stale"] else ""))

    bn = rep["bottleneck"]
    out += ["", "## CURRENT BOTTLENECK", ""]
    if bn:
        out.append("[Stage %d — %s] %s" % (bn["stage"], bn["stage_name"], bn["label"]))
        out += ["", "## NEXT HIGHEST-LEVERAGE ACTION", "", bn["action"]]
    else:
        out.append("None — every stage is complete.")

    out += ["", "## EVIDENCE UPDATES", ""]
    if state.data["evidence_log"]:
        for ev in state.data["evidence_log"][-5:]:
            out.append("- v%s — %s _(stages %s)_" % (
                ev["pathway_version"], ev["note"],
                ", ".join(str(s) for s in ev["stages_affected"]) or "none"))
    else:
        out.append("None pending.")

    out += ["", "## ARCHITECTURE HEALTH", "", rep["health"],
            "", "## VERSION", "",
            "Visibility Architecture v%s (engine spec v%s)" % (
                rep["pathway_version"], rep["architecture_version"]),
            "", "---", "",
            "_Generated by Conservation Visibility OS. This file is derived output — "
            "edit the project state, not this record._", ""]
    return "\n".join(out)


def portfolio(reports):
    """The cross-project command centre."""
    out = ["CONSERVATION PORTFOLIO", ""]
    if not reports:
        return "\n".join(out + ["  (no projects yet — run: visos start \"<project name>\")"])
    out.append("%-30s %6s  %-22s %-34s %s"
               % ("PROJECT", "%", "STAGE", "BOTTLENECK", "PRIORITY"))
    out.append("-" * 100)
    for rep, priority in reports:
        cur = rep["stages"][rep["current_stage"]]
        bn = rep["bottleneck"]
        label = bn["label"] if bn else "complete"
        out.append(("%-30s %5.0f%%  %-22s %-34s %s" % (
            _clip(rep["project"], 30), rep["overall"],
            _clip("%d %s" % (cur["id"], cur["name"]), 22),
            _clip(label, 34), priority)).rstrip())
    out.append("-" * 100)
    out.append("%-30s %5.0f%%  (portfolio mean of %d projects)" % (
        "ALL", sum(r["overall"] for r, _ in reports) / len(reports), len(reports)))
    return "\n".join(out)


# -- HTML dashboard --------------------------------------------------------

_CSS = """
:root{--bg:#fbfaf7;--fg:#1c1f1a;--muted:#5f6b5a;--line:#dfe0d6;--card:#fff;
--accent:#2f6b3f;--accent-soft:#e6efe6;--warn:#a8621b;--bad:#8f3120}
:root:not([data-theme="light"]){}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#12140f;--fg:#e9ece4;
--muted:#9aa693;--line:#2c3128;--card:#191c15;--accent:#7fb98c;--accent-soft:#1e2a1f;
--warn:#d99a55;--bad:#d98070}}
:root[data-theme="dark"]{--bg:#12140f;--fg:#e9ece4;--muted:#9aa693;--line:#2c3128;
--card:#191c15;--accent:#7fb98c;--accent-soft:#1e2a1f;--warn:#d99a55;--bad:#d98070}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);margin:0;padding:2.5rem 1.25rem 4rem;
font:16px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1000px;margin:0 auto}
h1{font-size:1.45rem;letter-spacing:-.01em;margin:0 0 .15rem}
.sub{color:var(--muted);font-size:.9rem;margin-bottom:2rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:1.1rem 1.25rem;margin-bottom:1rem}
.pname{font-weight:600;font-size:1.05rem}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:1rem;flex-wrap:wrap}
.pct{font-variant-numeric:tabular-nums;font-weight:600;font-size:1.35rem;color:var(--accent)}
.track{height:9px;background:var(--accent-soft);border-radius:99px;overflow:hidden;margin:.7rem 0 .9rem}
.fill{height:100%;background:var(--accent);border-radius:99px}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.55rem 1.4rem;
font-size:.875rem}
.meta div span{color:var(--muted);display:block;font-size:.75rem;text-transform:uppercase;
letter-spacing:.06em;margin-bottom:.1rem}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:.83rem;margin-top:1rem;min-width:560px}
th,td{text-align:left;padding:.42rem .6rem;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--muted);font-weight:500;font-size:.72rem;text-transform:uppercase;letter-spacing:.06em}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.tag{font-size:.68rem;padding:.1rem .45rem;border-radius:99px;border:1px solid var(--line);
color:var(--muted)}
.tag.ok{color:var(--accent);border-color:var(--accent)}
.tag.warn{color:var(--warn);border-color:var(--warn)}
.tag.bad{color:var(--bad);border-color:var(--bad)}
footer{color:var(--muted);font-size:.78rem;margin-top:2.5rem;border-top:1px solid var(--line);
padding-top:1rem}
"""


def _tag(maturity):
    cls = {"COMPLETE": "ok", "READY FOR REVIEW": "warn", "IN PROGRESS": "",
           "SETUP": "", "NOT STARTED": "bad"}.get(maturity, "")
    return '<span class="tag %s">%s</span>' % (cls, html.escape(maturity))


def portfolio_html(reports, title="Conservation Portfolio"):
    e = html.escape
    parts = ["<title>%s</title>" % e(title), "<style>%s</style>" % _CSS,
             '<div class="wrap">', "<h1>%s</h1>" % e(title),
             '<div class="sub">Conservation Visibility OS · completion is computed from '
             'requirement weights and quality gates, not estimated.</div>']
    for rep, priority in reports:
        cur = rep["stages"][rep["current_stage"]]
        bn = rep["bottleneck"]
        parts.append('<div class="card">')
        parts.append('<div class="row"><div class="pname">%s</div>'
                     '<div class="pct">%.0f%%</div></div>' % (e(rep["project"]), rep["overall"]))
        parts.append('<div class="track"><div class="fill" style="width:%.1f%%"></div></div>'
                     % rep["overall"])
        parts.append('<div class="meta">'
                     '<div><span>Current stage</span>%d — %s</div>'
                     '<div><span>Bottleneck</span>%s</div>'
                     '<div><span>Architecture health</span>%s</div>'
                     '<div><span>Priority</span>%s</div>'
                     '<div><span>Pending revisions</span>%s</div>'
                     '<div><span>Version</span>v%s</div></div>'
                     % (cur["id"], e(cur["name"]),
                        e(bn["label"]) if bn else "none",
                        e(rep["health"]), e(priority),
                        rep["stale_total"] or "none", e(rep["pathway_version"])))
        parts.append('<div class="scroll"><table><thead><tr><th>#</th><th>Stage</th>'
                     '<th>Weight</th><th>Field</th><th>Gate</th><th>Effective</th>'
                     '<th>State</th></tr></thead><tbody>')
        for s in rep["stages"].values():
            gt = len(s["gate_passed"]) + len(s["gate_failed"]) + len(s["gate_unassessed"])
            parts.append("<tr><td class='n'>%d</td><td>%s</td><td class='n'>%d%%</td>"
                         "<td class='n'>%.0f%%</td><td class='n'>%d/%d</td>"
                         "<td class='n'><strong>%.0f%%</strong></td><td>%s</td></tr>"
                         % (s["id"], e(s["name"]), s["weight"], s["field_completion"],
                            len(s["gate_passed"]), gt, s["effective"], _tag(s["maturity"])))
        parts.append("</tbody></table></div></div>")
    parts.append("<footer>Generated by Conservation Visibility OS. "
                 "A stage cannot reach 100% until its quality gate passes.</footer></div>")
    return "\n".join(parts)
