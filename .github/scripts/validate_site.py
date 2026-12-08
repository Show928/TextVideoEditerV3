from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
HTML_RE = re.compile(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", re.IGNORECASE)
ID_RE = re.compile(r"""\bid\s*=\s*(['"])(.*?)\1""", re.IGNORECASE)
TYPE_RE = re.compile(r"""\btype\s*=\s*(['"])(.*?)\1""", re.IGNORECASE)
SRC_RE = re.compile(r"""\bsrc\s*=""", re.IGNORECASE)

files = sorted(p for p in ROOT.rglob("*.html") if ".git" not in p.parts)
total_scripts = 0
total_ids = 0
errors = []

for path in files:
    text = path.read_text(encoding="utf-8")
    seen = set()
    for match in ID_RE.finditer(text):
        value = match.group(2)
        if not value or "$" + "{" in value or "{{" in value:
            continue
        total_ids += 1
        if value in seen:
            errors.append(str(path) + ": duplicate static id: " + value)
        seen.add(value)

    for index, match in enumerate(HTML_RE.finditer(text), start=1):
        attrs, body = match.group(1), match.group(2)
        if SRC_RE.search(attrs) or not body.strip():
            continue
        type_match = TYPE_RE.search(attrs)
        script_type = type_match.group(2).strip().lower().split(";")[0] if type_match else ""
        if script_type in {"text/plain", "application/json", "application/ld+json", "importmap"}:
            continue
        if script_type and script_type not in {"text/javascript", "application/javascript", "module"}:
            continue
        cmd = ["node", "--check"]
        if script_type == "module":
            cmd.append("--input-type=module")
        result = subprocess.run(cmd, input=body, text=True, capture_output=True)
        total_scripts += 1
        if result.returncode:
            errors.append(str(path) + ": inline script " + str(index) + " syntax error:\n" + result.stderr.strip())

if errors:
    print("\n".join(errors), file=sys.stderr)
    raise SystemExit(1)

main = ROOT / "TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html"
if main.exists():
    main_text = main.read_text(encoding="utf-8")
    if "<title>TextVideoEditer Ver.3.0.091</title>" not in main_text:
        raise SystemExit("V3.0.091 title is missing.")
    if "tveRepositoryBackupBtn" not in main_text or "validateFullBackupPackage(pkg.archive)" not in main_text:
        raise SystemExit("V3.0.091 migration backup gate is incomplete.")


# The public root page is always the newest versioned app file.
app_candidates = []
for path in ROOT.glob("TextVideoEditer_Ver.*.html"):
    candidate = path.read_text(encoding="utf-8")
    version_match = re.search(r"TextVideoEditer Ver\\.(\\d+(?:\\.\\d+){1,3})", candidate[:20000], re.IGNORECASE)
    if version_match:
        version = tuple(int(part) for part in version_match.group(1).split("."))
        app_candidates.append((version, path, candidate))
if app_candidates:
    latest_version, latest_path, latest_source = max(app_candidates, key=lambda row: row[0])
    index_path = ROOT / "index.html"
    if not index_path.exists() or index_path.read_text(encoding="utf-8") != latest_source:
        raise SystemExit("index.html does not exactly match latest app: " + latest_path.name)

print("Validated " + str(len(files)) + " HTML files, " + str(total_ids) + " static IDs, " + str(total_scripts) + " inline JavaScript blocks.")
