"""Release archive content audit (same checks as results/v1.0-rc2/archive_audit.json). Usage: archive_audit.py BUNDLE LABEL COMMIT OUT"""
import json, re, sys, tarfile, zipfile
from collections import Counter
from pathlib import Path
bundle, label, commit, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
BAD_PATH = re.compile(r"(^|/)(\.venv|venv|__pycache__|\.pytest_cache|node_modules|scratch)(/|$)|\.pyc$|(^|/)\.env$|\.DS_Store$|~$|\.swp$|\.tmp$|(^|/)id_rsa|\.pem$|\.key$|credentials")
SECRETS = {"GitHub token": rb"gh[pousr]_[A-Za-z0-9]{36}", "GitHub fine-grained token": rb"github_pat_[A-Za-z0-9_]{60,}",
           "AWS access key": rb"AKIA[0-9A-Z]{16}", "Slack token": rb"xox[baprs]-[A-Za-z0-9-]{10,}",
           "private key block": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", "OpenAI-style key": rb"sk-[A-Za-z0-9]{32,}",
           "Google API key": rb"AIza[0-9A-Za-z_\-]{35}"}
src = bundle / f"dsp-lab-{label}-source.tar.gz"
tops, path_hits, secret_hits, wav, wav_bytes, size, largest = Counter(), [], [], 0, 0, 0, []
with tarfile.open(src) as t:
    members = [m for m in t.getmembers() if m.isfile()]
    for m in members:
        rel = m.name.split("/", 1)[1]
        top = rel.split("/", 1)[0] if "/" in rel else "other root files"
        tops[top] += 1; size += m.size; largest.append((m.size, rel))
        if BAD_PATH.search(rel): path_hits.append(rel)
        if rel.lower().endswith(".wav"): wav += 1; wav_bytes += m.size
        if m.size < 20 * 2**20:
            data = t.extractfile(m).read()
            for k, rx in SECRETS.items():
                if re.search(rx, data): secret_hits.append((k, rel))
whl = bundle / f"dsp_lab-{label}-py3-none-any.whl"
with zipfile.ZipFile(whl) as z:
    names = z.namelist()
outside = [n for n in names if not (n.startswith("dsp_lab/") or n.startswith(f"dsp_lab-{label}.dist-info/"))]
largest.sort(reverse=True)
rec = {"audit": "release archive content (V1.0 final package; same checks as the RC2 audit)", "bundle": f"{label} at {commit[:7]}",
       "source_archive": {"file": src.name, "files": len(members), "uncompressed_bytes": size, "by_top_level": dict(tops.most_common()),
                          "excluded_by_construction": "git archive of HEAD: tracked files only",
                          "path_hits": path_hits, "secret_hits": secret_hits,
                          "audio": {"wav_files": wav, "bytes": wav_bytes},
                          "largest": [f"{r} ({s/2**20:.1f} MB)" for s, r in largest[:2]]},
       "wheel": {"file": whl.name, "files": len(names), "outside_the_package": outside},
       "verdict": "PASS" if not (path_hits or secret_hits or outside) else "FAIL"}
out.write_text(json.dumps(rec, indent=1) + "\n")
print(rec["verdict"], len(members), len(names), path_hits[:5], secret_hits[:5], outside[:5])
