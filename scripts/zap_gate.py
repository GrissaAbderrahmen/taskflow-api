"""Summarise an OWASP ZAP JSON report and fail when it has a high-risk alert.

Usage: python scripts/zap_gate.py zap/zap-report.json
Writes a Markdown table to $GITHUB_STEP_SUMMARY when it runs in GitHub Actions.
"""

import json
import os
import sys

RISKS = {"3": "High", "2": "Medium", "1": "Low", "0": "Informational"}


def main(path: str) -> int:
    with open(path, encoding="utf-8") as f:
        report = json.load(f)
    alerts = [a for site in report.get("site", []) for a in site.get("alerts", [])]
    alerts.sort(key=lambda a: a["riskcode"], reverse=True)

    rows = [
        f"| {RISKS[a['riskcode']]} | {a['alert']} | {a['pluginid']} | {a['count']} |"
        for a in alerts
    ] or ["| - | No alerts | - | - |"]
    header = ["### DAST results (OWASP ZAP)", "| Risk | Alert | Rule | Instances |"]
    summary = "\n".join([*header, "|---|---|---|---|", *rows])
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary + "\n")

    high = [a for a in alerts if a["riskcode"] == "3"]
    for a in high:
        print(f"::error::High-risk DAST finding: {a['alert']} (rule {a['pluginid']})")
    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
