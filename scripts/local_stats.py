"""Totals-only stats for local work. Writes local-stats.json (numbers only, no names/paths).
Usage: python3 scripts/local_stats.py ~/Desktop/Projects"""
import hashlib, json, os, re, subprocess, sys

ROOT = os.path.expanduser(sys.argv[1])
SKIP = {"node_modules", ".git", ".venv", "venv", "target", "dist", "build", "__pycache__", ".next", ".wrangler", ".claude", ".memory-index", "python_modules", "vendor", "site-packages", "pyodide-venv", ".pytest_cache", "coverage", "playwright-report", "libraries", "third_party", "jsm"}
CODE = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".rs", ".java", ".kt", ".html", ".css", ".ino", ".sql", ".sh", ".toml"}
projects, lines, files, sessions, seen = 0, 0, 0, set(), set()

def someone_elses(d):  # a cloned repo with no commit by the author is not the author's code
    if not os.path.exists(os.path.join(d, ".git")):
        return False
    r = subprocess.run(["git", "-C", d, "log", "--all", "--format=%an %ae"], capture_output=True, text=True)
    return bool(r.stdout.strip()) and not re.search("hrishank|h21s", r.stdout, re.I)

for name in sorted(os.listdir(ROOT)):
    top = os.path.join(ROOT, name)
    if not os.path.isdir(top) or name.startswith("."):
        continue
    n = 0
    for d, dirs, fs in os.walk(top):
        if someone_elses(d):
            print("skipped, not mine:", os.path.relpath(d, ROOT))
            dirs[:] = []
            continue
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".venv")]
        for f in fs:
            p = os.path.join(d, f)
            if f.endswith("_SESSION_SUMMARY.md"):
                sessions.add(hashlib.md5(open(p, "rb").read()).hexdigest())  # dedupe copies across repos
            if os.path.splitext(f)[1] in CODE and not f.endswith(".min.js") and os.path.getsize(p) < 1_000_000:
                try:
                    data = open(p, "rb").read()
                    h = hashlib.md5(data).hexdigest()
                    if h in seen:  # same file copied across project versions: count once
                        continue
                    seen.add(h); lines += data.count(b"\n"); files += 1; n += 1
                except OSError:
                    pass
    projects += n > 0
def gh_count(q):  # the local gh login sees private repos, so this covers what the Action's token may not
    r = subprocess.run(["gh", "api", "-X", "GET", "search/issues", "-f", f"q={q}", "--jq", ".total_count"], capture_output=True, text=True)
    return int(r.stdout) if r.returncode == 0 and r.stdout.strip().isdigit() else 0

U = "Hrishank21s"
json.dump({"projects": projects, "lines": lines, "files": files, "sessions": len(sessions),
           "issues": gh_count(f"author:{U} type:issue"), "prs": gh_count(f"author:{U} type:pr"),
           "reviews": gh_count(f"reviewed-by:{U} type:pr -author:{U}")}, open("local-stats.json", "w"))
print(projects, lines, files, len(sessions))
