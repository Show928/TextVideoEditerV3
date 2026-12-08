from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json
import shutil
import tempfile
import threading
import time
import uuid

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
APP_SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
TEST_ROOT = Path(tempfile.mkdtemp(prefix="tve095-storage-failure-webroot-"))
APP_FILE = "TextVideoEditer_Ver.3.0.095_StorageFailureTest.html"
REPORT_DIR = ROOT / "test-results"
REPORT_DIR.mkdir(exist_ok=True)
REPORT_PATH = REPORT_DIR / "V3.0.095_storage_failure_acceptance.json"

REPORT = {
    "version": "3.0.095",
    "kind": "isolated-indexeddb-blocked-and-quota-acceptance",
    "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "browser": None,
    "tests": [],
    "notes": [
        "All tests use newly created temporary Chromium profiles.",
        "The blocked-open case uses a test-only copy with the repository DB schema version raised from 1 to 2 solely to exercise the application's existing onblocked timeout path.",
        "The blocked test creates and holds a version-1 test database connection in a second page of the same origin, then releases it and checks retry recovery.",
        "The quota test uses Chromium's Storage.setQuotaForOrigin protocol command and a test-only legacy blobs store record.",
        "No existing user browser profile, production data, or production database is used."
    ]
}

def record(name, passed, detail=""):
    REPORT["tests"].append({
        "name": name,
        "passed": bool(passed),
        "detail": str(detail),
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })
    print(("PASS" if passed else "FAIL") + " | " + name + " | " + str(detail), flush=True)
    if not passed:
        raise AssertionError(name + ": " + str(detail))

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

def start_server():
    import os
    os.chdir(TEST_ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, "http://127.0.0.1:" + str(server.server_port) + "/" + APP_FILE

def wait_for_app(page, url):
    response = page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_function(
        "() => !!window.TextVideoEditerRepository && typeof window.saveBlob === 'function' && typeof window.readBlob === 'function'",
        timeout=45000
    )
    if not response or response.status != 200:
        raise RuntimeError("App did not return HTTP 200")
    page.wait_for_timeout(300)

def run_blocked_open_test(playwright, app_url):
    profile = Path(tempfile.mkdtemp(prefix="tve095-blocked-open-profile-"))
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(profile),
        headless=True,
        viewport={"width": 1365, "height": 900},
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    blocker = context.new_page()
    app_page = context.new_page()
    page_errors = []
    app_page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        # Open the app's common repository database at v1 and retain the connection.
        blocker.goto(app_url.replace(APP_FILE, "blank.html"), wait_until="domcontentloaded")
        held = blocker.evaluate("""async () => {
          const req = indexedDB.open('TextVideoEditerRepository', 1);
          const db = await new Promise((resolve, reject) => {
            req.onupgradeneeded = () => {
              const d = req.result;
              for (const name of ['items', 'folders', 'labels', 'links', 'migrationRuns']) {
                if (!d.objectStoreNames.contains(name)) d.createObjectStore(name, {keyPath: name === 'folders' || name === 'migrationRuns' ? 'id' : 'itemId'});
              }
            };
            req.onsuccess = () => resolve(req.result);
            req.onerror = () => reject(req.error || new Error('blocker DB open failed'));
          });
          window.__tve095BlockedDb = db;
          return {name: db.name, version: db.version, held: db.version === 1};
        }""")
        record("共通リポジトリDB v1の接続を別タブで保持", held["held"], json.dumps(held, ensure_ascii=False))

        wait_for_app(app_page, app_url)
        blocked_result = app_page.evaluate("""async () => {
          const started = performance.now();
          try {
            const db = await window.TextVideoEditerRepository.open();
            return {resolved: true, version: db.version, elapsedMs: performance.now() - started};
          } catch (error) {
            return {resolved: false, name: error && error.name || '', message: String(error && error.message || error), elapsedMs: performance.now() - started};
          }
        }""", timeout=30000)
        blocked_message_ok = (
            not blocked_result["resolved"] and
            "別タブで使用中" in blocked_result["message"] and
            blocked_result["elapsedMs"] >= 11000
        )
        record(
            "別タブがDB接続を保持した場合に12秒で明示的に失敗",
            blocked_message_ok,
            json.dumps(blocked_result, ensure_ascii=False)
        )

        blocker.evaluate("""() => {
          try { window.__tve095BlockedDb.close(); } catch (_) {}
          window.__tve095BlockedDb = null;
        }""")
        app_page.wait_for_timeout(500)
        retry_result = app_page.evaluate("""async () => {
          try {
            const db = await window.TextVideoEditerRepository.open();
            return {opened: true, version: db.version, stores: [...db.objectStoreNames]};
          } catch (error) {
            return {opened: false, message: String(error && error.message || error)};
          }
        }""", timeout=30000)
        record(
            "ブロック解除後にopen失敗状態をリセットし再接続できる",
            retry_result.get("opened") is True and retry_result.get("version") == 2 and
            all(name in retry_result.get("stores", []) for name in ["items", "folders", "labels", "links", "migrationRuns"]),
            json.dumps(retry_result, ensure_ascii=False)
        )
        record("blocked試験で未処理JavaScript例外なし", len(page_errors) == 0, "; ".join(page_errors) or "no page errors")
    finally:
        context.close()
        shutil.rmtree(profile, ignore_errors=True)
        REPORT["blockedProfileRemoved"] = not profile.exists()

def run_quota_test(playwright, app_url):
    profile = Path(tempfile.mkdtemp(prefix="tve095-quota-profile-"))
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(profile),
        headless=True,
        viewport={"width": 1365, "height": 900},
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page = context.pages[0] if context.pages else context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        wait_for_app(page, app_url)
        baseline_key = "v3095-quota-baseline-" + uuid.uuid4().hex
        failure_key = "v3095-quota-failure-" + uuid.uuid4().hex
        large_key = "v3095-quota-large-" + uuid.uuid4().hex

        baseline_saved = page.evaluate("""async key => {
          return await window.saveBlob(key, new Blob(['preserve-this-baseline'], {type:'text/plain'}));
        }""", baseline_key)
        if not baseline_saved:
            raise RuntimeError("Could not write small test baseline before quota restriction")

        cdp = context.new_cdp_session(page)
        cdp.send("Storage.enable")
        cdp.send("Storage.setQuotaForOrigin", {"origin": page.url.split("/").pop(0) if False else page.evaluate("() => location.origin"), "quotaSize": 1024 * 1024})
        estimate = page.evaluate("async () => await navigator.storage.estimate()")
        record(
            "Chromiumで一時オリジン保存容量を1MiBに制限",
            int(estimate.get("quota") or 0) <= 2 * 1024 * 1024,
            json.dumps(estimate, ensure_ascii=False)
        )

        native_result = page.evaluate("""async key => {
          const db = await new Promise((resolve, reject) => {
            const req = indexedDB.open('TextVideoEditerAssets');
            req.onsuccess = () => resolve(req.result);
            req.onerror = () => reject(req.error || new Error('legacy DB open failed'));
          });
          return await new Promise(resolve => {
            let errorName = '';
            let tx;
            try {
              tx = db.transaction('blobs', 'readwrite');
              const request = tx.objectStore('blobs').put(
                new Blob([new Uint8Array(8 * 1024 * 1024)], {type:'application/octet-stream'}),
                key
              );
              request.onerror = () => { errorName = request.error && request.error.name || ''; };
              tx.oncomplete = () => { db.close(); resolve({completed:true,errorName}); };
              tx.onerror = () => {};
              tx.onabort = () => {
                const name = tx.error && tx.error.name || errorName;
                db.close();
                resolve({completed:false,errorName:name});
              };
            } catch (error) {
              db.close();
              resolve({completed:false,errorName:error && error.name || ''});
            }
          });
        }""", large_key)
        record(
            "実IndexedDB書き込みでQuotaExceededErrorを発生",
            native_result.get("completed") is False and native_result.get("errorName") == "QuotaExceededError",
            json.dumps(native_result, ensure_ascii=False)
        )

        helper_result = page.evaluate("""async args => {
          return await window.saveBlob(args.key, new Blob([new Uint8Array(8 * 1024 * 1024)], {type:'application/octet-stream'}));
        }""", {"key":failure_key})
        record(
            "既存saveBlob APIが容量不足時に成功扱いせずfalseを返す",
            helper_result is False,
            "saveBlob result=" + str(helper_result)
        )

        retained = page.evaluate("""async key => {
          const blob = await window.readBlob(key);
          if (!blob) return {exists:false,text:''};
          return {exists:true,text:await blob.text()};
        }""", baseline_key)
        failed_blob = page.evaluate("""async key => await window.readBlob(key) !== null""", failure_key)
        large_blob = page.evaluate("""async key => await window.readBlob(key) !== null""", large_key)
        record(
            "容量不足後も既存Blobを保持し失敗レコードを作らない",
            retained.get("exists") is True and retained.get("text") == "preserve-this-baseline" and
            failed_blob is False and large_blob is False,
            json.dumps({"baseline":retained,"helperFailureRecordExists":failed_blob,"nativeFailureRecordExists":large_blob},ensure_ascii=False)
        )
        record("quota試験で未処理JavaScript例外なし", len(errors) == 0, "; ".join(errors) or "no page errors")
        try:
            cdp.send("Storage.clearDataForOrigin", {"origin": page.evaluate("() => location.origin"), "storageTypes":"indexeddb"})
        except Exception:
            pass
    finally:
        context.close()
        shutil.rmtree(profile, ignore_errors=True)
        REPORT["quotaProfileRemoved"] = not profile.exists()

def main():
    source = APP_SOURCE.read_text(encoding="utf-8")
    marker = "const DATABASE_VERSION = 1;"
    if source.count(marker) != 1:
        raise RuntimeError("Could not uniquely patch the common repository DB version for blocked-open test")
    blocked_source = source.replace(marker, "const DATABASE_VERSION = 2;", 1)
    (TEST_ROOT / APP_FILE).write_text(blocked_source, encoding="utf-8")
    (TEST_ROOT / "blank.html").write_text("<!doctype html><meta charset='utf-8'><title>DB blocker</title>", encoding="utf-8")
    server, app_url = start_server()
    try:
        with sync_playwright() as playwright:
            REPORT["browser"] = playwright.chromium.name
            run_blocked_open_test(playwright, app_url)
            run_quota_test(playwright, app_url)
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(TEST_ROOT, ignore_errors=True)
    REPORT["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    passed = sum(1 for item in REPORT["tests"] if item["passed"])
    total = len(REPORT["tests"])
    failed = total - passed
    REPORT["summary"] = {"passed":passed,"total":total,"failed":failed}
    REPORT["temporaryProfilesRemoved"] = bool(REPORT.get("blockedProfileRemoved")) and bool(REPORT.get("quotaProfileRemoved"))
    REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
    print("STORAGE_FAILURE_ACCEPTANCE_SUMMARY=" + json.dumps(REPORT["summary"], ensure_ascii=False), flush=True)
    if failed or not REPORT["temporaryProfilesRemoved"]:
        raise SystemExit(1)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        REPORT["fatalError"] = repr(error)
        REPORT["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        passed = sum(1 for item in REPORT["tests"] if item["passed"])
        REPORT["summary"] = {"passed":passed,"total":len(REPORT["tests"])+1,"failed":len(REPORT["tests"])-passed+1}
        REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
