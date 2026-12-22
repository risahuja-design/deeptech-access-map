"""Deep tech access map: who can sell, to whom, and what stands in the way.

    python map.py check     test every entry against the evidence rules
    python map.py build     write MAP.md and docs/index.html
    python map.py diff OLD  show what changed since an older companies.json
    python map.py own 55    which markets are open at 55% foreign ownership
    python map.py round --foreign 30 --sold 20 --new-foreign 100
                            the same, before and after a funding round

No packages needed. Python 3.10 or newer.
"""

from __future__ import annotations

import argparse
from datetime import date
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
GATES = ("permission", "proof", "buyer", "ownership")
STATUSES = ("cleared", "pending", "unknown")
STAGES = ("pilot", "first orders", "repeat orders", "unknown")
FIELDS = ("name", "sector", "product", "stage", "gates", "next_event", "sources", "checked_on")
STALE_AFTER_DAYS = 60


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def days_old(day: str, today: date) -> int:
    return (today - date.fromisoformat(day)).days


def check(companies: list[dict], today: date) -> tuple[list[str], list[str]]:
    """Errors block a build. Warnings are weak spots a reader should know about."""
    errors: list[str] = []
    warnings: list[str] = []
    names = [c.get("name") for c in companies]
    errors += [f"{n}: listed twice" for n in sorted({n for n in names if names.count(n) > 1})]
    for c in companies:
        name = c.get("name", "(no name)")
        errors += [f"{name}: '{f}' is missing" for f in FIELDS if f not in c]
        if c.get("stage") not in STAGES:
            errors.append(f"{name}: stage '{c.get('stage')}' is not one of {STAGES}")
        gates = c.get("gates", [])
        if sorted(g.get("gate", "") for g in gates) != sorted(GATES):
            errors.append(f"{name}: needs each of the four gates exactly once")
        for g in gates:
            where = f"{name} / {g.get('gate')}"
            status = g.get("status")
            if status not in STATUSES:
                errors.append(f"{where}: status '{status}' is not valid")
            elif status != "unknown":
                if not str(g.get("url", "")).startswith("https://") and not str(g.get("url", "")).startswith("http://"):
                    errors.append(f"{where}: marked {status} with no source link")
                if status == "cleared" and not g.get("read"):
                    errors.append(f"{where}: marked cleared from a page nobody opened")
                if status == "pending" and not g.get("read"):
                    warnings.append(f"{where}: rests on a search summary")
        try:
            age = days_old(c["checked_on"], today)
            if age > STALE_AFTER_DAYS:
                warnings.append(f"{name}: last checked {age} days ago")
        except (KeyError, ValueError):
            errors.append(f"{name}: checked_on must be a date like 2026-12-22")
    return errors, warnings


def next_gate(company: dict) -> dict | None:
    """The gate to ask about first: a known open one, else the first we know nothing about."""
    by_name = {g["gate"]: g for g in company["gates"]}
    for status in ("pending", "unknown"):
        for name in GATES:
            if by_name[name]["status"] == status:
                return by_name[name]
    return None


def order(company: dict) -> tuple:
    cleared = sum(g["status"] == "cleared" for g in company["gates"])
    return (-cleared, sum(g["status"] == "unknown" for g in company["gates"]), company["name"])


def changes(old: list[dict], new: list[dict]) -> list[str]:
    before, after = ({c["name"]: c for c in side} for side in (old, new))
    out = [f"added: {n}" for n in after if n not in before]
    out += [f"removed: {n}" for n in before if n not in after]
    for name in after.keys() & before.keys():
        was = {g["gate"]: g["status"] for g in before[name]["gates"]}
        for g in after[name]["gates"]:
            if was.get(g["gate"]) != g["status"]:
                out.append(f"{name}: {g['gate']} {was.get(g['gate'])} -> {g['status']}")
        if before[name]["stage"] != after[name]["stage"]:
            out.append(f"{name}: stage {before[name]['stage']} -> {after[name]['stage']}")
    return sorted(out)


def after_round(foreign: float, sold: float, new_foreign: float) -> float:
    """Foreign share after selling `sold`% of the enlarged company in new shares."""
    for value in (foreign, sold, new_foreign):
        if not 0 <= value <= 100:
            raise ValueError("percentages must be between 0 and 100")
    return foreign * (100 - sold) / 100 + new_foreign * sold / 100


def access(rule: dict, foreign: float) -> str:
    return "open" if foreign <= rule["max_foreign"] else rule["above"]


def ownership_report(rules: list[dict], before: float, after: float | None = None) -> str:
    end = before if after is None else after
    lines = [f"Foreign ownership: {before:.1f}%" + ("" if after is None else f" -> {after:.1f}%"), ""]
    for r in rules:
        now, then = access(r, before), access(r, end)
        flag = "  <-- CHANGES" if now != then else ""
        lines.append(f"{then.upper():9} {r['market']}  [{r['status']}, {r['confidence']} confidence]{flag}")
    lines += ["", "APPROVAL means government approval is needed. Control rights can fail a company",
              "even below the limit. Indirect holdings count. This is a first check, not legal advice."]
    return "\n".join(lines)


def markdown(companies: list[dict]) -> str:
    lines = [
        "# The map", "",
        "Built by `map.py` from `data/companies.json`. Do not edit this file by hand.", "",
        "| Company | Sells | Stage | Permission | Proof | Buyer | Ownership | Ask first about |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in sorted(companies, key=order):
        by_name = {g["gate"]: g for g in c["gates"]}
        cells = []
        for name in GATES:
            g = by_name[name]
            cells.append(f"[{g['status']}]({g['url']})" if g["status"] != "unknown" and g.get("url") else g["status"])
        gate = next_gate(c)
        lines.append(f"| **{c['name']}** | {c['product']} | {c['stage']} | " + " | ".join(cells) + f" | {gate['gate'] if gate else 'nothing open'} |")
    lines += ["", "## Notes by company", ""]
    for c in sorted(companies, key=lambda c: c["name"]):
        lines += [f"### {c['name']}", "", f"{c['sector']}. Last checked {c['checked_on']}. Next event: {c['next_event']}", ""]
        for name in GATES:
            g = next(g for g in c["gates"] if g["gate"] == name)
            link = f" ([source]({g['url']}))" if g.get("url") else ""
            lines.append(f"- **{name.capitalize()}, {g['status']}:** {g['detail']}{link}")
        lines.append("")
    return "\n".join(lines)


CALCULATOR = """<section><h2>What would a funding round close?</h2>
<div class="inputs"><label>Foreign-owned today <input id="foreign" type="number" min="0" max="100" value="40">%</label>
<label>Company sold in this round <input id="sold" type="number" min="0" max="100" value="20">%</label>
<label>Of the new money, foreign <input id="fresh" type="number" min="0" max="100" value="100">%</label></div>
<p id="result" aria-live="polite"></p><div class="wrap"><table class="calc"><thead><tr><th>Market</th><th>Today</th><th>After the round</th><th>Source and how sure</th></tr></thead><tbody id="rules"></tbody></table></div>
<p><small>"Approval" means the government must agree first. A company below a limit can still fail on who controls it, and indirect foreign holdings count. A first check, not legal advice.</small></p></section>
<script type="application/json" id="data">__RULES__</script><script>
const rules = JSON.parse(document.getElementById("data").textContent), $ = id => document.getElementById(id);
const access = (r, f) => f <= r.max_foreign ? "open" : r.above;
function cell(row, text, cls) { const td = row.insertCell(); td.textContent = text; if (cls) td.className = cls; return td; }
function show() {
  const [f, s, n] = ["foreign", "sold", "fresh"].map(id => $(id).value === "" ? NaN : Number($(id).value));
  $("rules").textContent = "";
  if ([f, s, n].some(v => !(v >= 0 && v <= 100))) { $("result").textContent = "Enter percentages between 0 and 100."; return; }
  const after = f * (100 - s) / 100 + n * s / 100;
  let changed = 0;
  for (const r of rules) {
    const now = access(r, f), then = access(r, after), row = $("rules").insertRow();
    if (now !== then) { changed++; row.className = "changed"; }
    cell(row, r.market); cell(row, now, now); cell(row, then, then);
    const src = cell(row, ""), a = document.createElement("a");
    a.href = r.url; a.textContent = r.where; src.append(a, ` (${r.status}, ${r.confidence} confidence)`);
    src.title = r.note;
  }
  $("result").textContent = `Foreign ownership goes from ${f.toFixed(1)}% to ${after.toFixed(1)}%. ${changed ? changed + " of " + rules.length + " markets change." : "No market changes."}`;
}
["foreign", "sold", "fresh"].forEach(id => $(id).addEventListener("input", show)); show();
</script>"""


def page(companies: list[dict], rules: list[dict]) -> str:
    e = html.escape
    rows = []
    for c in sorted(companies, key=order):
        by_name = {g["gate"]: g for g in c["gates"]}
        cells = "".join(
            f'<td class="{by_name[n]["status"]}" title="{e(by_name[n]["detail"], quote=True)}">'
            + (f'<a href="{e(by_name[n]["url"], quote=True)}">{by_name[n]["status"]}</a>'
               if by_name[n]["status"] != "unknown" and by_name[n].get("url") else by_name[n]["status"]) + "</td>"
            for n in GATES)
        gate = next_gate(c)
        ask = f'<b>{gate["gate"]}</b><br>{e(gate["detail"])}' if gate else "nothing open"
        rows.append(f'<tr><th>{e(c["name"])}<span>{e(c["product"])}</span></th><td>{e(c["stage"])}</td>{cells}<td class="ask">{ask}</td></tr>')
    latest = max(c["checked_on"] for c in companies)
    calculator = CALCULATOR.replace("__RULES__", json.dumps(rules, ensure_ascii=False).replace("<", "\\u003c"))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Deep tech access map: India</title><style>
body{{font:15px/1.45 system-ui,sans-serif;color:#1a1a1a;margin:2rem auto;max-width:1180px;padding:0 1rem}}
h1{{color:#0b4f6c;margin:0 0 .2rem}} p{{max-width:72ch}} .wrap{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;min-width:900px}} th,td{{padding:.5rem .6rem;border-bottom:1px solid #d5dde1;text-align:left;vertical-align:top}}
thead th{{background:#e8f0f3}} tbody th{{width:23%}} th span{{display:block;font-weight:400;color:#555;font-size:.86em}}
.cleared{{background:#d8efe0}} .pending{{background:#fdebc8}} .unknown{{background:#eee;color:#555}} td a{{color:inherit}} .ask{{font-size:.9em;width:27%}}
h2{{color:#0b4f6c;margin:2rem 0 .6rem}} .inputs{{display:flex;flex-wrap:wrap;gap:.6rem 1.6rem}} input{{font:inherit;width:4.5rem;padding:.2rem .4rem}}
#result{{font-size:1.15em;font-weight:600}} .open{{background:#d8efe0}} .approval{{background:#fdebc8}} .closed{{background:#f6d0cc}} .changed td:first-child{{font-weight:600;border-left:4px solid #b3372b}}
.calc{{min-width:0}} @media (max-width:640px){{body{{margin:1rem auto}} .calc,.calc tbody{{display:block}} .calc thead{{display:none}}
.calc tr{{display:grid;grid-template-columns:1fr 1fr;border-bottom:1px solid #d5dde1;padding:.5rem 0}} .calc td{{border:0;padding:.25rem .5rem}}
.calc td:nth-child(1),.calc td:nth-child(4){{grid-column:1/-1}} .calc td:nth-child(4){{font-size:.8em}}
.calc td:nth-child(2)::before{{content:"Today: "}} .calc td:nth-child(3)::before{{content:"After: "}}}}
</style></head><body><h1>Which Indian deep tech companies can sell, and to whom?</h1>
<p>Four gates stand between a working product and revenue: <b>permission</b> to make, fly or export it; <b>proof</b> that it passes the test; a <b>buyer</b> with a route to order it; and <b>ownership</b> that the rules accept. Public sources only. "Unknown" means not found, not failed.</p>
{calculator}<h2>{len(companies)} companies against the four gates</h2>
<div class="wrap"><table><thead><tr><th>Company</th><th>Stage</th><th>Permission</th><th>Proof</th><th>Buyer</th><th>Ownership</th><th>Ask first about</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div><p>{len(companies)} companies. Last checked {latest}. Not investment advice.</p></body></html>
"""


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2 or argv[1] not in ("check", "build", "diff", "own", "round") or (argv[1] in ("diff", "own") and len(argv) != 3):
        print(__doc__)
        return 2
    if argv[1] in ("own", "round"):
        parser = argparse.ArgumentParser(prog=f"map.py {argv[1]}")
        if argv[1] == "own":
            parser.add_argument("foreign", type=float)
        else:
            parser.add_argument("--foreign", type=float, required=True, help="foreign ownership today, in percent")
            parser.add_argument("--sold", type=float, required=True, help="share of the company sold in this round")
            parser.add_argument("--new-foreign", type=float, default=100, help="how much of the new money is foreign")
        args = parser.parse_args(argv[2:])
        try:
            end = after_round(args.foreign, args.sold, args.new_foreign) if argv[1] == "round" else after_round(args.foreign, 0, 0)
        except ValueError as problem:
            print(problem)
            return 2
        print(ownership_report(load(DATA / "rules.json"), args.foreign, end if argv[1] == "round" else None))
        return 0
    companies = load(DATA / "companies.json")
    if argv[1] == "diff":
        print("\n".join(changes(load(Path(argv[2])), companies)) or "no changes")
        return 0
    errors, warnings = check(companies, date.today())
    print(f"{len(companies)} companies | errors: {len(errors)} | warnings: {len(warnings)}")
    for line in errors:
        print("ERROR  ", line)
    for line in warnings:
        print("warning", line)
    if errors:
        return 1
    if argv[1] == "build":
        (ROOT / "MAP.md").write_text(markdown(companies), encoding="utf-8", newline="\n")
        (ROOT / "docs" / "index.html").write_text(page(companies, load(DATA / "rules.json")), encoding="utf-8", newline="\n")
        print("wrote MAP.md and docs/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
