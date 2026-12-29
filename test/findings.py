#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prints what the security scanner (CodeQL) found, and fails on anything serious. Usage: findings.py FOLDER_WITH_SARIF_FILES
A finding that was looked at and is fine goes in ACCEPTED, with the reason."""
import glob, json, sys
ACCEPTED = {}   # {(rule, file): reason}
bad = 0
for f in glob.glob(sys.argv[1] + "/**/*.sarif", recursive=True):
    for r in json.load(open(f))["runs"]:
        R = {x["id"]: x for t in [r["tool"]["driver"], *r["tool"].get("extensions", [])] for x in t.get("rules", [])}
        for x in r.get("results", []):
            i = x.get("ruleId") or x["rule"]["id"]; l = x["locations"][0]["physicalLocation"]; p = l["artifactLocation"]["uri"].removesuffix(".py") if "overlay/usr/bin" in l["artifactLocation"]["uri"] else l["artifactLocation"]["uri"]; n = l.get("region", {}).get("startLine", 1); s = float(R.get(i, {}).get("properties", {}).get("security-severity", 0)); ok = ACCEPTED.get((i, p)); serious = s >= 7 and not ok; bad += serious
            print(f"::{'error' if serious else 'notice' if ok else 'warning'} file={p},line={n}::{i} ({s}): " + x["message"]["text"].replace("\n", " ")[:300] + (f" Accepted: {ok}" if ok else ""))
sys.exit(1 if bad else print("findings: ok"))
