"""Summarise SARIF security reports and fail when one has an error-level finding.

Usage: python scripts/sarif_gate.py reports/bandit.sarif reports/semgrep.sarif
Writes a Markdown table to $GITHUB_STEP_SUMMARY when it runs in GitHub Actions.
"""

import json
import os
import sys
from collections import Counter

LEVELS = ("error", "warning", "note")


def main(paths: list[str]) -> int:
    rows, blocking = [], []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            sarif = json.load(f)
        for run in sarif["runs"]:
            tool = run["tool"]["driver"]["name"]
            results = run.get("results", [])
            counts = Counter(r.get("level", "warning") for r in results)
            rows.append(f"| {tool} | " + " | ".join(str(counts[lvl]) for lvl in LEVELS) + " |")
            for r in results:
                where = r["locations"][0]["physicalLocation"]
                location = f"{where['artifactLocation']['uri']}:{where['region']['startLine']}"
                print(f"{r.get('level', 'warning'):8} {tool}: {r['ruleId']} at {location}")
                if r.get("level") == "error":
                    blocking.append(f"{tool} {r['ruleId']} at {location}")

    summary = "\n".join(["### SAST results", "| Tool | Errors | Warnings | Notes |",
                         "|---|---|---|---|", *rows])  # fmt: skip
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary + "\n")
    for finding in blocking:
        print(f"::error::Blocking SAST finding: {finding}")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
