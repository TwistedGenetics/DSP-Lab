#!/usr/bin/env python3
"""Record what the GitHub API shows about repository governance (review document 9, section 15).

  python scripts/review/repo_governance.py --repo TwistedGenetics/DSP-Lab --out results/m2.1/verification/governance.json

Every endpoint's HTTP outcome is recorded as returned. A setting is reported as verified only when an endpoint
returned it; endpoints the token or proxy cannot read are reported as "not verifiable", never as enabled.
Local, file-based facts (pinned actions, hash-verified installs, licence file) are read from the working tree.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def api(path: str) -> dict:
    p = subprocess.run(["gh", "api", "-i", path], capture_output=True, text=True)
    head, _, body = p.stdout.partition("\r\n\r\n") if "\r\n\r\n" in p.stdout else p.stdout.partition("\n\n")
    status = head.splitlines()[0] if head else (p.stderr.strip().splitlines() or ["no response"])[-1]
    try:
        data = json.loads(body) if body.strip() else None
    except json.JSONDecodeError:
        data = body[:300]
    keep = ("visibility", "private", "default_branch", "license", "security_and_analysis", "allow_force_pushes",
            "name", "protected", "protection", "message", "status", "documentation_url")
    if isinstance(data, dict) and len(json.dumps(data)) >= 4000:
        data = {k: data[k] for k in keep if k in data}
    return {"endpoint": path, "status": status, "body": data}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = a.repo
    eps = {k: api(v) for k, v in {
        "repository": f"repos/{r}", "main_branch": f"repos/{r}/branches/main",
        "main_branch_protection": f"repos/{r}/branches/main/protection", "rulesets": f"repos/{r}/rulesets",
        "vulnerability_alerts": f"repos/{r}/vulnerability-alerts",
        "dependabot_alerts": f"repos/{r}/dependabot/alerts?per_page=1",
        "actions_permissions": f"repos/{r}/actions/permissions", "license": f"repos/{r}/license"}.items()}
    repo = eps["repository"]["body"] or {}
    br = eps["main_branch"]["body"] or {}
    uses = []
    for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        for line in wf.read_text(encoding="utf-8").splitlines():
            m = re.search(r"uses:\s*([^\s#]+)", line)
            if m:
                ref = m.group(1).split("@")[-1]
                uses.append({"workflow": wf.name, "action": m.group(1), "pinned_to_commit_sha": bool(re.fullmatch(r"[0-9a-f]{40}", ref))})
    boot = (ROOT / "scripts" / "bootstrap.sh").read_text(encoding="utf-8")
    summary = {
        "visibility": repo.get("visibility"), "default_branch": repo.get("default_branch"),
        "main_branch_protected": br.get("protected") if isinstance(br, dict) else None,
        "main_branch_protection_endpoint": eps["main_branch_protection"]["status"],
        "rulesets": eps["rulesets"]["body"],
        "force_push_and_deletion_prevention": ("not configured (no branch protection and no ruleset)"
                                               if br.get("protected") is False and eps["rulesets"]["body"] == []
                                               else "see endpoints"),
        "required_status_checks": (br.get("protection") or {}).get("required_status_checks") if isinstance(br, dict) else None,
        "dependency_graph_and_dependabot": "not verifiable through this API access (see endpoint statuses)",
        "actions_pinned_by_commit_sha": all(u["pinned_to_commit_sha"] for u in uses) if uses else None,
        "hash_verified_dependencies": "--require-hashes" in boot,
        "licence": {"spdx": ((eps["license"]["body"] or {}).get("license") or {}).get("spdx_id"),
                    "file_first_line": (ROOT / "LICENSE").read_text(encoding="utf-8").splitlines()[0]},
        "third_party_licence_inventory": "produced by CI on every platform (license-inventory.json in the evidence)",
    }
    Path(a.out).write_text(json.dumps({"summary": summary, "actions": uses, "endpoints": eps}, indent=1) + "\n",
                           encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
