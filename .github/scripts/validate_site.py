from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
HTML_RE = re.compile(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", re.IGNORECASE)
ID_RE = re.compile(r"""\bid\s*=\s*(['"])(.*?)\1""", re.IGNORECASE)
TYPE_RE = re.compile(r"""\btype\s*=\s*(['"])(.*?)\1""", re.IGNORECASE)
SRC_RE = re.compile(r"""\bsrc\s*=""", re.IGNORECASE)
VERSION_RE = re.compile(r"TextVideoEditer Ver\.(\d+(?:\.\d+){1,3})", re.IGNORECASE)

files = sorted(p for p in ROOT.rglob("*.html") if ".git" not in p.parts)
total_scripts = 0
total_ids = 0
errors = []
for path in files:
    content = path.read_text(encoding="utf-8")
    seen = set()
    for match in ID_RE.finditer(content):
        value = match.group(2)
        if not value or ("$" + "{") in value or "{{" in value:
            continue
        total_ids += 1
        if value in seen:
            errors.append(str(path) + ": duplicate static id: " + value)
        seen.add(value)
    for index, match in enumerate(HTML_RE.finditer(content), start=1):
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

apps = []
for path in ROOT.glob("TextVideoEditer_Ver.*.html"):
    content = path.read_text(encoding="utf-8")
    found = VERSION_RE.search(content[:20000])
    if found:
        version_text = found.group(1)
        version = tuple(int(part) for part in version_text.split("."))
        apps.append((version, version_text, path, content))
if not apps:
    raise SystemExit("No versioned TextVideoEditer application found.")
latest_version, version_text, latest_path, latest_source = max(apps, key=lambda item: item[0])
if "<title>TextVideoEditer Ver." + version_text + "</title>" not in latest_source:
    raise SystemExit("Latest app title does not match its version.")
if latest_version >= (3, 0, 91):
    backup_gate_required = [
        "tveRepositoryBackupBtn",
        "tveRepositoryBackupAck",
        "tveRepositoryMigrationAck",
        "TextVideoEditerBackupBridge",
        "window.TextVideoEditerBackupBridge.create({returnPackage:true,quiet:true})",
        "window.TextVideoEditerBackupBridge.validate(pkg.archive)",
        "window.TextVideoEditerBackupBridge.download(pkg.archive,pkg.filename)",
    ]
    missing = [item for item in backup_gate_required if item not in latest_source]
    if missing:
        raise SystemExit("Latest app is missing the migration backup gate: " + ", ".join(missing))
if latest_version >= (3, 0, 92):
    required = ["hubProjectSelectionModeBtn","hubLibrarySelectionModeBtn","data-open-library-folder","syncProjectHubSelectionMode","syncHubLibrarySelectionMode"]
    missing = [item for item in required if item not in latest_source]
    if missing:
        raise SystemExit("V3.0.092 UI unification is incomplete: " + ", ".join(missing))
if latest_version >= (3, 0, 93):
    required = ["TextVideoEditerAssetHubOrganization","mergeAssets","mergeFolders","applyFolderDelete","hubLibraryRepositoryMode"]
    missing = [item for item in required if item not in latest_source]
    if missing:
        raise SystemExit("V3.0.093 asset repository bridge is incomplete: " + ", ".join(missing))

index_path = ROOT / "index.html"
if not index_path.exists() or index_path.read_text(encoding="utf-8") != latest_source:
    raise SystemExit("index.html does not exactly match latest app: " + latest_path.name)

if latest_version >= (3, 0, 94):
    required = ["syncProjectLinks", "scheduleProjectLinkSync", "flushProjectLinkSync", "getUsageByAsset", "scheduleProjectLinkSync?.(state.project)"]
    missing = [item for item in required if item not in latest_source]
    if missing:
        raise SystemExit("V3.0.094 editor/common links are incomplete: " + ", ".join(missing))

if latest_version >= (3, 0, 95):
    required = ["PROJECT_LINK_SYNC_MAX_RETRIES = 3", "PROJECT_LINK_SYNC_RETRY_DELAYS = [400, 1200, 3000]", "projectLinkSyncRetryTimers", "editor-common-project-links-retry-exhausted"]
    missing = [item for item in required if item not in latest_source]
    if missing:
        raise SystemExit("V3.0.095 bounded sync retry is incomplete: " + ", ".join(missing))

print("Validated " + str(len(files)) + " HTML files, " +
      str(total_ids) + " static IDs, " +
      str(total_scripts) + " inline JavaScript blocks.")
print("Latest application: " + latest_path.name + " (V" + version_text + ").")
