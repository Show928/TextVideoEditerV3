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
        "The quota test injects a deterministic DOMException('QuotaExceededError') at the IDBObjectStore.put boundary for the first legacy blobs write, then imports a test file through the actual library file-picker UI. This validates the application failure branch, not native browser quota enforcement.",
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
        "() => !!window.TextVideoEditerRepository && typeof window.TextVideoEditerRepository.open === 'function'",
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
        }""")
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
        }""")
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
        baseline_saved = page.evaluate("""async key => {
          const db = await new Promise((resolve, reject) => {
            const req = indexedDB.open('TextVideoEditerAssets', 8);
            req.onsuccess = () => resolve(req.result);
            req.onerror = () => reject(req.error || new Error('legacy DB open failed'));
          });
          const result = await new Promise((resolve, reject) => {
            const tx = db.transaction('blobs', 'readwrite');
            tx.objectStore('blobs').put(new Blob(['preserve-this-baseline'], {type:'text/plain'}), key);
            tx.oncomplete = () => resolve(true);
            tx.onerror = () => reject(tx.error || new Error('baseline write failed'));
            tx.onabort = () => reject(tx.error || new Error('baseline write aborted'));
          });
          db.close();
          return result;
        }""", baseline_key)
        record("障害注入前の既存BlobをテストDBへ保存", baseline_saved is True, baseline_key)

        await page.locator('[data-hub-tab="library"]').click()
        page.wait_for_function("() => document.body.dataset.appView !== 'editor'")
        page.locator("#hubLibraryInput").wait_for(state="attached")

        install = page.evaluate("""() => {
          const originalPut = IDBObjectStore.prototype.put;
          const state = {enabled:true, hits:0, attemptedKey:null, errorName:null};
          IDBObjectStore.prototype.put = function(value, key) {
            if (this.name === 'blobs' && state.enabled && state.hits === 0) {
              state.hits++;
              state.attemptedKey = key == null ? null : String(key);
              const error = new DOMException('Injected storage quota exhaustion for isolated acceptance test', 'QuotaExceededError');
              state.errorName = error.name;
              throw error;
            }
            return originalPut.apply(this, arguments);
          };
          window.__tve095QuotaFault = state;
          const toast = document.getElementById('toast');
          window.__tve095ToastMessages = [];
          if (toast) {
            const observer = new MutationObserver(() => {
              const message = toast.textContent || '';
              if (message) window.__tve095ToastMessages.push(message);
            });
            observer.observe(toast, {childList:true, characterData:true, subtree:true});
            window.__tve095ToastObserver = observer;
          }
          return {hookInstalled:true, storeTarget:'blobs'};
        }""")
        record("IndexedDB blobs書込みでQuotaExceededErrorを発生させる障害注入を設置",
               install.get("hookInstalled") is True, json.dumps(install, ensure_ascii=False))

        png_bytes = bytes.fromhex(
            "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
            "0000000b49444154789c636000020000050001a5f645400000000049454e44ae426082"
        )
        filename = "v3.0.095-quota-failure-" + uuid.uuid4().hex[:8] + ".png"
        page.locator("#hubLibraryInput").set_input_files({
            "name": filename,
            "mimeType": "image/png",
            "buffer": png_bytes
        })
        page.wait_for_function(
            "() => (window.__tve095QuotaFault && window.__tve095QuotaFault.hits === 1) && document.getElementById('toast')?.textContent.includes('スキップ')",
            timeout=20000
        )
        fault = page.evaluate("""() => ({
          hits: window.__tve095QuotaFault.hits,
          attemptedKey: window.__tve095QuotaFault.attemptedKey,
          errorName: window.__tve095QuotaFault.errorName,
          messages: window.__tve095ToastMessages || [],
          finalToast: document.getElementById('toast')?.textContent || ''
        })""")
        record(
            "素材追加UI経由でQuotaExceededErrorがsaveBlobの失敗経路へ伝わる",
            fault["hits"] == 1 and fault["errorName"] == "QuotaExceededError" and
            any("素材を保存できませんでした" in message for message in fault["messages"]),
            json.dumps(fault, ensure_ascii=False)
        )

        persisted = page.evaluate("""async args => {
          const db = await new Promise((resolve, reject) => {
            const req = indexedDB.open('TextVideoEditerAssets', 8);
            req.onsuccess = () => resolve(req.result);
            req.onerror = () => reject(req.error || new Error('legacy DB open failed'));
          });
          const result = await new Promise((resolve, reject) => {
            const tx = db.transaction(['blobs','assetLibrary'], 'readonly');
            const blobStore = tx.objectStore('blobs');
            const assetStore = tx.objectStore('assetLibrary');
            const baselineRequest = blobStore.get(args.baselineKey);
            const failedRequest = args.failedKey ? blobStore.get(args.failedKey) : null;
            const assetsRequest = assetStore.getAll();
            const values = {};
            baselineRequest.onsuccess = () => values.baseline = baselineRequest.result || null;
            if (failedRequest) failedRequest.onsuccess = () => values.failedBlob = failedRequest.result || null;
            assetsRequest.onsuccess = () => values.assets = assetsRequest.result || [];
            tx.oncomplete = async () => {
              db.close();
              resolve({
                baselineExists: !!values.baseline,
                baselineText: values.baseline ? await values.baseline.text() : '',
                failedBlobExists: !!values.failedBlob,
                importedMetadataExists: (values.assets || []).some(row => String(row.name || '') === args.filename)
              });
            };
            tx.onerror = () => reject(tx.error || new Error('verification read failed'));
            tx.onabort = () => reject(tx.error || new Error('verification read aborted'));
          });
          return result;
        }""", {
            "baselineKey": baseline_key,
            "failedKey": fault["attemptedKey"],
            "filename": filename
        })
        record(
            "容量エラー後にBlob・素材メタデータを登録せず、既存Blobを保持",
            persisted["baselineExists"] is True and
            persisted["baselineText"] == "preserve-this-baseline" and
            persisted["failedBlobExists"] is False and
            persisted["importedMetadataExists"] is False,
            json.dumps(persisted, ensure_ascii=False)
        )
        record(
            "quota障害のUI操作で未処理JavaScript例外なし",
            len(errors) == 0,
            "; ".join(errors) or "no uncaught page errors"
        )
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
