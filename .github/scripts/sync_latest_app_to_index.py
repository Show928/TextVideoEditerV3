from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
VERSION_RE = re.compile(r"""TextVideoEditer Ver\.(\d+(?:\.\d+){1,3})""", re.IGNORECASE)
candidates = []

for path in ROOT.glob("TextVideoEditer_Ver.*.html"):
    try:
        source = path.read_text(encoding="utf-8")
    except Exception as error:
        print("Skip unreadable candidate " + str(path) + ": " + str(error), file=sys.stderr)
        continue
    match = VERSION_RE.search(source[:20000])
    if not match:
        continue
    version = tuple(int(part) for part in match.group(1).split("."))
    candidates.append((version, path, source))

if not candidates:
    raise SystemExit("No versioned TextVideoEditer app HTML found.")

version, app_path, app_source = max(candidates, key=lambda row: row[0])
index_path = ROOT / "index.html"
current = index_path.read_text(encoding="utf-8") if index_path.exists() else None

if current == app_source:
    print("index.html already matches latest app " + ".".join(map(str, version)) + " (" + app_path.name + ").")
    raise SystemExit(0)

index_path.write_text(app_source, encoding="utf-8")
subprocess.run(["git", "add", "index.html"], cwd=ROOT, check=True)
diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
if diff.returncode == 0:
    print("No index.html change to commit.")
    raise SystemExit(0)

subprocess.run([
    "git", "-c", "user.name=github-actions[bot]",
    "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
    "commit", "-m", "Sync index.html to TextVideoEditer " + ".".join(map(str, version))
], cwd=ROOT, check=True)
subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=ROOT, check=True)
print("index.html now contains " + app_path.name + " (V" + ".".join(map(str, version)) + ").")
