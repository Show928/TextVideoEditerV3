from pathlib import Path
import json
import shutil
import tempfile
import time
import uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import threading

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
APP_FILE = "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
REPORT_DIR = ROOT / "test-results"
REPORT_DIR.mkdir(exist_ok=True)
REPORT_PATH = REPORT_DIR / "V3.0.095_multitab_acceptance.json"

REPORT = {
    "version": "3.0.095",
    "kind": "isolated-multitab-sync-browser-acceptance",
    "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "browser": None,
    "temporaryProfile": True,
    "tests": [],
    "notes": [
        "A new temporary Chromium profile is created for this run.",
        "Two pages in the same disposable browser context share the same origin and IndexedDB database.",
        "Only a test-only migration marker and synthetic common asset/project metadata are written.",
        "The test never opens or modifies an existing user browser profile.",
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
    page.wait_for_timeout(300)

def activate_test_migration(page):
    result = page.evaluate("""async () => {
      const db = await window.TextVideoEditerRepository.open();
      const tx = db.transaction('migrationRuns', 'readwrite');
      tx.objectStore('migrationRuns').put({
        id: 'v3095-multitab-test-only-phase2',
        kind: 'metadata-migration',
        phase: 'phase2',
        status: 'completed',
        startedAt: new Date().toISOString(),
        completedAt: new Date().toISOString(),
        sourceFingerprint: 'v3095-multitab-isolated-test-only',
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

def seed_synthetic_assets(page, asset_ids):
    return page.evaluate("""async assetIds => {
      const db = await window.TextVideoEditerRepository.open();
      const tx = db.transaction('items', 'readwrite');
      const store = tx.objectStore('items');
      for (const id of assetIds) {
        store.put({
          itemId: 'asset:' + encodeURIComponent(id),
          legacyId: id,
          itemType: 'video',
          displayName: 'Synthetic ' + id,
          storageRef: {adapter: 'assetLibrary', key: id},
          createdAt: '2026-12-08T00:00:00.000Z',
          updatedAt: '2026-12-08T00:00:00.000Z',
          metadataVersion: 1
        });
      }
      await new Promise((resolve, reject) => {
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error || new Error('synthetic asset write failed'));
        tx.onabort = () => reject(tx.error || new Error('synthetic asset transaction aborted'));
      });
      window.TextVideoEditerAssetHubOrganization.invalidate();
      const status = await window.TextVideoEditerAssetHubOrganization.getStatus();
      return {active: status.active, assetCount: status.assetCount};
    }""", asset_ids)

def payload(project_id, name, asset_id):
    return {
        "id": project_id,
        "name": name,
        "createdAt": "2026-12-08T00:00:00.000Z",
        "assets": [{"id": asset_id}],
        "projectSettings": {"width": 1920, "height": 1080, "fps": 30},
        "elements": [],
        "elementCount": 0
    }

def start_sync_in_page(page, project):
    return page.evaluate("""project => {
      const api = window.TextVideoEditerAssetHubOrganization;
      const scheduled = api.scheduleProjectLinkSync(project);
      window.__tve095MultiTabSyncPromise = api.flushProjectLinkSync(project.id);
      return {scheduled: !!scheduled, started: true};
    }""", project)

def prepare_sync_gate(page, project, channel_name):
    return page.evaluate("""args => {
      window.__tve095MultiTabReady = new Promise(resolve => {
        const channel = new BroadcastChannel(args.channelName);
        channel.onmessage = event => {
          if (!event.data || event.data.start !== true) return;
          channel.close();
          const api = window.TextVideoEditerAssetHubOrganization;
          const scheduled = api.scheduleProjectLinkSync(args.project);
          window.__tve095MultiTabSyncPromise = api.flushProjectLinkSync(args.project.id);
          resolve({scheduled: !!scheduled, started: true});
        };
      });
      return true;
    }""", {"project": project, "channelName": channel_name})

def await_sync_race_in_page(page):
    return page.evaluate("""async () => {
      const start = await window.__tve095MultiTabReady;
      const result = await window.__tve095MultiTabSyncPromise;
      return {start, result};
    }""")

def await_sync_in_page(page):
    return page.evaluate("""async () => {
      return await window.__tve095MultiTabSyncPromise;
    }""")

def read_project_and_links(page, project_id):
    return page.evaluate("""async projectId => {
      const db = await window.TextVideoEditerRepository.open();
      const key = 'project:' + encodeURIComponent(projectId);
      const tx = db.transaction(['items', 'links'], 'readonly');
      const itemRequest = tx.objectStore('items').get(key);
      const linksRequest = tx.objectStore('links').index('byProject').getAll(key);
      const txDone = new Promise((resolve, reject) => {
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error || new Error('read transaction failed'));
        tx.onabort = () => reject(tx.error || new Error('read transaction aborted'));
      });
      const item = await new Promise((resolve, reject) => {
        itemRequest.onsuccess = () => resolve(itemRequest.result || null);
        itemRequest.onerror = () => reject(itemRequest.error || new Error('project item read failed'));
      });
      const links = await new Promise((resolve, reject) => {
        linksRequest.onsuccess = () => resolve(Array.isArray(linksRequest.result) ? linksRequest.result : []);
        linksRequest.onerror = () => reject(linksRequest.error || new Error('project links read failed'));
      });
      await txDone;
      return {
        item: item ? {displayName: item.displayName, itemId: item.itemId} : null,
        links: links.map(row => ({
          id: row.id,
          assetLegacyId: String(row.assetLegacyId || ''),
          relation: String(row.relation || '')
        }))
      };
    }""", project_id)

def run_acceptance(playwright, app_url):
    profile = Path(tempfile.mkdtemp(prefix="tve095-multitab-profile-"))
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(profile),
        headless=True,
        viewport={"width": 1365, "height": 900},
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page_a = context.pages[0] if context.pages else context.new_page()
    page_b = None
    errors = []
    page_a.on("pageerror", lambda error: errors.append("tabA: " + str(error)))
    try:
        wait_for_app(page_a, app_url)
        migration = activate_test_migration(page_a)
        record(
            "新規一時Chromiumプロファイルとテスト用移行状態",
            migration["active"],
            json.dumps(migration, ensure_ascii=False)
        )

        asset_a = "v3095-multitab-asset-a-" + uuid.uuid4().hex
        asset_b = "v3095-multitab-asset-b-" + uuid.uuid4().hex
        seeded = seed_synthetic_assets(page_a, [asset_a, asset_b])
        record(
            "競合試験用の合成素材2件を共通DBへ登録",
            seeded["active"] and seeded["assetCount"] >= 2,
            json.dumps(seeded, ensure_ascii=False)
        )

        page_b = context.new_page()
        page_b.on("pageerror", lambda error: errors.append("tabB: " + str(error)))
        wait_for_app(page_b, app_url)
        status_a = page_a.evaluate("async () => await window.TextVideoEditerAssetHubOrganization.getStatus()")
        status_b = page_b.evaluate("async () => await window.TextVideoEditerAssetHubOrganization.getStatus()")
        page_a.evaluate("() => window.TextVideoEditerAssetHubOrganization.invalidate()")
        page_b.evaluate("() => window.TextVideoEditerAssetHubOrganization.invalidate()")
        record(
            "2つのタブが同一IndexedDBの移行状態を認識",
            bool(status_a.get("active")) and bool(status_b.get("active")),
            json.dumps({"tabA": status_a, "tabB": status_b}, ensure_ascii=False)
        )

        race_passes = 0
        race_details = []
        for round_number in range(5):
            project_id = "v3095-multitab-race-" + str(round_number) + "-" + uuid.uuid4().hex
            project_a = payload(project_id, "Tab A round " + str(round_number), asset_a)
            project_b = payload(project_id, "Tab B round " + str(round_number), asset_b)
            channel_name = "tve095-multitab-race-" + uuid.uuid4().hex
            prepare_sync_gate(page_a, project_a, channel_name)
            prepare_sync_gate(page_b, project_b, channel_name)
            trigger_page = page_a if round_number % 2 == 0 else page_b
            trigger_page.evaluate("""name => {
              const channel = new BroadcastChannel(name);
              channel.postMessage({start: true});
              channel.close();
            }""", channel_name)
            started_a = await_sync_race_in_page(page_a)
            started_b = await_sync_race_in_page(page_b)
            start_a, result_a = started_a["start"], started_a["result"]
            start_b, result_b = started_b["start"], started_b["result"]
            final_state = read_project_and_links(page_a, project_id)
            expected_asset = None
            if final_state["item"] and final_state["item"]["displayName"] == project_a["name"]:
                expected_asset = asset_a
            elif final_state["item"] and final_state["item"]["displayName"] == project_b["name"]:
                expected_asset = asset_b
            coherent = (
                start_a["scheduled"] and start_b["scheduled"] and
                result_a.get("ok") is True and result_b.get("ok") is True and
                expected_asset is not None and len(final_state["links"]) == 1 and
                final_state["links"][0]["relation"] == "uses" and
                final_state["links"][0]["assetLegacyId"] == expected_asset
            )
            if coherent:
                race_passes += 1
            race_details.append({
                "round": round_number + 1,
                "tabAResult": result_a,
                "tabBResult": result_b,
                "finalName": final_state["item"]["displayName"] if final_state["item"] else None,
                "finalAssetIds": [row["assetLegacyId"] for row in final_state["links"]],
                "coherent": coherent
            })
            if not coherent:
                break
        record(
            "複数タブの同時更新5回でプロジェクト情報と素材リンクが混在しない",
            race_passes == 5,
            json.dumps({"passedRounds": race_passes, "details": race_details}, ensure_ascii=False)
        )

        ordered_id = "v3095-multitab-ordered-" + uuid.uuid4().hex
        ordered_a = payload(ordered_id, "Ordered update A", asset_a)
        ordered_b = payload(ordered_id, "Ordered update B", asset_b)
        start_sync_in_page(page_a, ordered_a)
        ordered_result_a = await_sync_in_page(page_a)
        start_sync_in_page(page_b, ordered_b)
        ordered_result_b = await_sync_in_page(page_b)
        ordered_state = read_project_and_links(page_a, ordered_id)
        ordered_ok = (
            ordered_result_a.get("ok") is True and ordered_result_b.get("ok") is True and
            ordered_state["item"] is not None and
            ordered_state["item"]["displayName"] == "Ordered update B" and
            len(ordered_state["links"]) == 1 and
            ordered_state["links"][0]["assetLegacyId"] == asset_b
        )
        record(
            "後から確定したタブの更新が最終状態に反映",
            ordered_ok,
            json.dumps({
                "first": ordered_result_a,
                "second": ordered_result_b,
                "final": ordered_state
            }, ensure_ascii=False)
        )

        record(
            "両タブでJavaScript例外なし",
            len(errors) == 0,
            "; ".join(errors[:10]) or "no uncaught page errors"
        )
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
    print("MULTITAB_ACCEPTANCE_SUMMARY=" + json.dumps(REPORT["summary"], ensure_ascii=False), flush=True)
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
