"""Offline release quality gate with budgets, baseline and machine-readable reports."""
import argparse
from collections import Counter
import html
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from static_checks import audit

DEFAULT = {"max_html_bytes": 150_000, "max_asset_bytes": 1_000_000, "max_total_bytes": 8_000_000}
ASSETS = {".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".woff2", ".avif", ".gif"}

def validate_config(config):
    if not isinstance(config, dict) or set(config) != set(DEFAULT):
        raise ValueError("Budget config must contain exactly the documented keys")
    if any(type(v) is not int or v < 1 for v in config.values()):
        raise ValueError("Budgets must be positive integers")
    return config

def run(root, config, baseline=None):
    root = Path(root).resolve()
    config = validate_config(config)
    old = Counter()
    if baseline is not None:
        if not isinstance(baseline, dict) or not isinstance(baseline.get("findings"), list):
            raise ValueError("Invalid baseline")
        for item in baseline["findings"]:
            if not isinstance(item, dict) or any(not isinstance(item.get(k), str) for k in ("path","rule","message")):
                raise ValueError("Invalid baseline finding")
            old[(item["path"], item["rule"], item["message"])] += 1
    findings = []
    def add(path, rule, message):
        findings.append({"path": path, "rule": rule, "message": message})
    result = audit(root)
    for issue in result["issues"]:
        add(issue["file"], "static-html", issue["issue"])
    if not result["pages"]:
        add(".", "empty-site", "No HTML pages")
    total = 0
    files = 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(directory)/d).is_symlink())
        for name in sorted(names):
            path = Path(directory)/name
            if path.is_symlink() or not path.is_file():
                continue
            suffix = path.suffix.lower()
            if suffix not in ASSETS | {".html"}:
                continue
            size = path.stat().st_size
            total += size
            files += 1
            limit = config["max_html_bytes"] if suffix == ".html" else config["max_asset_bytes"]
            if size > limit:
                add(path.relative_to(root).as_posix(), "file-budget", f"File exceeds {limit} bytes")
    if total > config["max_total_bytes"]:
        add(".", "total-budget", f"Site exceeds {config['max_total_bytes']} bytes")
    findings.sort(key=lambda f:(f["path"], f["rule"], f["message"]))
    for f in findings:
        key = (f["path"], f["rule"], f["message"])
        f["regression"] = old[key] <= 0
        if old[key] > 0:
            old[key] -= 1
    return {"schema": 1, "pages": result["pages"], "files": files, "bytes": total,
            "findings": findings, "new": sum(f["regression"] for f in findings), "resolved": sum(old.values())}

def junit(report):
    suite = ET.Element("testsuite", name="sentinel-qa", tests=str(max(1,len(report["findings"]))), failures=str(report["new"]))
    if not report["findings"]:
        ET.SubElement(suite,"testcase",name="site-quality")
    for f in report["findings"]:
        case = ET.SubElement(suite,"testcase",name=f"{f['path']} — {f['rule']}")
        if f["regression"]:
            ET.SubElement(case,"failure",message=f["message"]).text=f["message"]
        else:
            ET.SubElement(case,"system-out").text="Existing baseline finding: "+f["message"]
    return ET.tostring(suite, encoding="unicode")

def dashboard(report):
    escape = html.escape
    rows = "".join(f"<tr><td>{escape(f['path'])}</td><td>{escape(f['rule'])}</td><td>{escape(f['message'])}</td><td>{'New' if f['regression'] else 'Baseline'}</td></tr>" for f in report["findings"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Sentinel QA report</title><style>
    *{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 system-ui;background:#f4f5f7;color:#20263a}}main{{max-width:1000px;margin:auto;padding:32px 16px}}h1{{font-size:2.5rem;letter-spacing:-.06em}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px}}.metric{{background:white;border:1px solid #d7dbe2;padding:18px;border-radius:8px}}strong{{display:block;font-size:1.8rem}}.table{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;background:white}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #d7dbe2}}th{{background:#292f43;color:white}}
    </style></head><body><main><h1>Sentinel QA</h1><p>Offline release gate · static analysis, not a browser or accessibility audit</p><div class="metrics">
    <div class="metric">Pages<strong>{report['pages']}</strong></div><div class="metric">Bytes<strong>{report['bytes']:,}</strong></div>
    <div class="metric">New findings<strong>{report['new']}</strong></div><div class="metric">Resolved<strong>{report['resolved']}</strong></div></div>
    <h2>Findings</h2><div class="table"><table><thead><tr><th scope="col">Path</th><th scope="col">Rule</th><th scope="col">Message</th><th scope="col">State</th></tr></thead><tbody>{rows or '<tr><td colspan="4">No findings</td></tr>'}</tbody></table></div></main></body></html>"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("site",type=Path)
    p.add_argument("--budgets",type=Path)
    p.add_argument("--baseline",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        config=json.loads(a.budgets.read_text()) if a.budgets else DEFAULT
        baseline=json.loads(a.baseline.read_text()) if a.baseline else None
        result=run(a.site,config,baseline)
        a.output.mkdir(parents=True,exist_ok=False)
        (a.output/"report.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        (a.output/"junit.xml").write_text(junit(result),encoding="utf-8")
        (a.output/"index.html").write_text(dashboard(result),encoding="utf-8")
    except (ValueError,OSError) as exc:
        p.error(str(exc))
    print(f"{result['pages']} pages; {result['new']} new findings")
    return int(bool(result["new"] or not result["pages"]))

if __name__=="__main__":
    raise SystemExit(main())
