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
APP_FILE = "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
REPORT_DIR = ROOT / "test-results"
REPORT_DIR.mkdir(exist_ok=True)
REPORT_PATH = REPORT_DIR / "V3.0.095_sync_retry_acceptance.json"

REPORT = {
    "version": "3.0.095",
    "kind": "isolated-sync-retry-browser-acceptance",
    "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "browser": None,
    "temporaryProfile": True,
    "tests": [],
    "notes": [
        "A new temporary Chromium profile is created for this run.",
        "Only a test-only migration marker and synthetic project metadata are written.",
        "Abort failures are injected into the common repository items+links transaction.",
        "The temporary browser profile is deleted after the context is closed."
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
    os.chdir(ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, "http://127.0.0.1:" + str(server.server_port) + "/" + APP_FILE

def wait_for_app(page, app_url):
    response = page.goto(app_url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_function(
        "() => !!window.TextVideoEditerRepository && !!window.TextVideoEditerAssetHubOrganization",
        timeout=45000
    )
    if not response or response.status != 200:
        raise RuntimeError("App did not return HTTP 200")
    page.wait_for_timeout(500)

def activate_test_migration(page):
    result = page.evaluate("""async () => {
      const db = await window.TextVideoEditerRepository.open();
      const tx = db.transaction('migrationRuns', 'readwrite');
      tx.objectStore('migrationRuns').put({
        id: 'v3095-test-only-phase2',
        kind: 'metadata-migration',
        phase: 'phase2',
        status: 'completed',
        startedAt: new Date().toISOString(),
        completedAt: new Date().toISOString(),
        sourceFingerprint: 'v3095-isolated-test-only',
        note: 'Synthetic marker in a disposable browser profile; no production data migrated.'
      });
      await new Promise((resolve, reject) => {
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error || new Error('migration marker write failed'));
        tx.onabort = () => reject(tx.error || new Error('migration marker transaction aborted'));
      });
      localStorage.setItem('textvideoediter.repository.initialized.v1', '1');
      window.TextVideoEditerAssetHubOrganization.invalidate();
      const status = await window.TextVideoEditerAssetHubOrganization.getStatus();
      return {active: status.active, assetCount: status.assetCount, folderCount: status.folderCount};
    }""")
    if not result.get("active"):
        raise RuntimeError("Test-only migrated profile did not activate: " + json.dumps(result))
    return result

def install_abort_injector(page):
    return page.evaluate("""() => {
      const proto = IDBDatabase.prototype;
      if (!window.__tve095OriginalTransaction) {
        window.__tve095OriginalTransaction = proto.transaction;
        proto.transaction = function(storeNames, mode, options) {
          const tx = window.__tve095OriginalTransaction.call(this, storeNames, mode, options);
          const names = Array.isArray(storeNames) ? storeNames : [storeNames];
          const fault = window.__tve095AbortFault;
          if (fault && mode === 'readwrite' &&
              names.includes('items') && names.includes('links')) {
            fault.attempts++;
            if (fault.remaining > 0) {
              fault.remaining--;
              queueMicrotask(() => {
                try {
                  tx.abort();
                  fault.aborted++;
                } catch (_) {}
              });
            }
          }
          return tx;
        };
      }
      return typeof proto.transaction === 'function';
    }""")

def set_abort_fault(page, remaining):
    page.evaluate("""remaining => {
      window.__tve095AbortFault = {remaining, attempts: 0, aborted: 0};
    }""", remaining)

def schedule_synthetic_project(page, prefix):
    project_id = prefix + "_" + uuid.uuid4().hex
    name = "V3.0.095 " + prefix
    result = page.evaluate("""project => {
      return window.TextVideoEditerAssetHubOrganization.scheduleProjectLinkSync(project);
    }""", {
        "id": project_id,
        "name": name,
        "createdAt": "2026-12-08T00:00:00.000Z",
        "assets": [],
        "projectSettings": {"width": 1920, "height": 1080, "fps": 30},
        "elements": [],
        "elementCount": 0
    })
    return {"id": project_id, "name": name, "scheduled": bool(result)}

def wait_for_attempts(page, target, timeout=20000):
    page.wait_for_function(
        "target => !!window.__tve095AbortFault && window.__tve095AbortFault.attempts >= target",
        arg=target,
        timeout=timeout
    )

def read_common_project_item(page, project_id):
    return page.evaluate("""async projectId => {
      const db = await window.TextVideoEditerRepository.open();
      const request = db.transaction('items', 'readonly').objectStore('items')
        .get('project:' + encodeURIComponent(projectId));
      return await new Promise((resolve, reject) => {
        request.onsuccess = () => resolve(request.result || null);
        request.onerror = () => reject(request.error || new Error('common item read failed'));
      });
    }""", project_id)

def run_acceptance(playwright, app_url):
    profile = Path(tempfile.mkdtemp(prefix="tve095-sync-retry-profile-"))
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
        migration = activate_test_migration(page)
        record("新規一時Chromiumプロファイルとテスト用移行状態", migration["active"],
               json.dumps(migration, ensure_ascii=False))
        record("IndexedDB transaction abort注入フックを設置", install_abort_injector(page),
               "Intercepts only readwrite transactions containing items and links")

        set_abort_fault(page, 1)
        transient = schedule_synthetic_project(page, "transient-retry")
        if not transient["scheduled"]:
            raise AssertionError("Transient sync was not scheduled")
        initial_failure = page.evaluate("""async projectId => {
          return await window.TextVideoEditerAssetHubOrganization.flushProjectLinkSync(projectId);
        }""", transient["id"])
        record("障害注入により初回同期トランザクションが失敗", initial_failure.get("ok") is False,
               json.dumps(initial_failure, ensure_ascii=False))
        wait_for_attempts(page, 2)
        page.wait_for_timeout(500)
        transient_fault = page.evaluate("() => ({...window.__tve095AbortFault})")
        transient_item = read_common_project_item(page, transient["id"])
        record(
            "一度のtransaction abort後に自動再試行して同期成功",
            transient_fault["aborted"] == 1 and transient_fault["attempts"] == 2 and
            transient_fault["remaining"] == 0 and bool(transient_item) and
            transient_item.get("displayName") == transient["name"],
            json.dumps({"fault": transient_fault, "itemExists": bool(transient_item),
                        "displayName": transient_item.get("displayName") if transient_item else None},
                       ensure_ascii=False)
        )

        set_abort_fault(page, 10)
        exhausted = schedule_synthetic_project(page, "exhausted-retry")
        if not exhausted["scheduled"]:
            raise AssertionError("Persistent-failure sync was not scheduled")
        exhausted_initial_failure = page.evaluate("""async projectId => {
          return await window.TextVideoEditerAssetHubOrganization.flushProjectLinkSync(projectId);
        }""", exhausted["id"])
        record("継続障害の初回同期トランザクションが失敗", exhausted_initial_failure.get("ok") is False,
               json.dumps(exhausted_initial_failure, ensure_ascii=False))
        wait_for_attempts(page, 4, timeout=25000)
        page.wait_for_timeout(3600)
        exhausted_fault = page.evaluate("() => ({...window.__tve095AbortFault})")
        exhausted_item = read_common_project_item(page, exhausted["id"])
        record(
            "継続的transaction abort時に自動試行を4回で停止",
            exhausted_fault["attempts"] == 4 and exhausted_fault["aborted"] == 4 and
            exhausted_item is None,
            json.dumps({"fault": exhausted_fault, "itemExists": bool(exhausted_item)},
                       ensure_ascii=False)
        )

        set_abort_fault(page, 0)
        manual_result = page.evaluate("""async projectId => {
          return await window.TextVideoEditerAssetHubOrganization.flushProjectLinkSync(projectId);
        }""", exhausted["id"])
        recovered_item = read_common_project_item(page, exhausted["id"])
        record(
            "上限到達後も保留した同期データを明示flushで回復",
            bool(manual_result.get("ok")) and bool(recovered_item) and
            recovered_item.get("displayName") == exhausted["name"],
            json.dumps({"manualResult": manual_result, "itemExists": bool(recovered_item)},
                       ensure_ascii=False)
        )

        record("JavaScript例外なし", len(errors) == 0,
               "; ".join(errors[:5]) or "no uncaught page errors")
    finally:
        context.close()
        shutil.rmtree(profile, ignore_errors=True)
        REPORT["temporaryProfileRemoved"] = not profile.exists()

def main():
    server, thread, app_url = start_server()
    try:
        with sync_playwright() as playwright:
            REPORT["browser"] = playwright.chromium.name
            run_acceptance(playwright, app_url)
    finally:
        server.shutdown()
        server.server_close()
    REPORT["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    REPORT["summary"] = {
        "passed": sum(1 for item in REPORT["tests"] if item["passed"]),
        "total": len(REPORT["tests"]),
        "failed": sum(1 for item in REPORT["tests"] if not item["passed"])
    }
    REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SYNC_RETRY_ACCEPTANCE_SUMMARY=" + json.dumps(REPORT["summary"], ensure_ascii=False), flush=True)
    if REPORT["summary"]["failed"] or not REPORT.get("temporaryProfileRemoved", False):
        raise SystemExit(1)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        REPORT["fatalError"] = repr(error)
        REPORT["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        REPORT["summary"] = {
            "passed": sum(1 for item in REPORT["tests"] if item["passed"]),
            "total": len(REPORT["tests"]),
            "failed": sum(1 for item in REPORT["tests"] if item["passed"] is False) + 1
        }
        REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
