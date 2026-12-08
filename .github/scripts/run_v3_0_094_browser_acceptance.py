from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json
import shutil
import tempfile
import threading
import time
import uuid
import sys

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

ROOT = Path.cwd()
APP_FILE = "TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html"
REPORT_DIR = ROOT / "test-results"
REPORT_DIR.mkdir(exist_ok=True)
REPORT_PATH = REPORT_DIR / "V3.0.094_browser_acceptance.json"
PNG_BASE64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j1ioAAAAASUVORK5CYII="

REPORT = {
    "version": "3.0.094",
    "kind": "real-browser-acceptance",
    "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "browser": None,
    "isolatedProfiles": [],
    "tests": [],
    "notes": [
        "Chromium persistent contexts are created in fresh temporary directories for this job.",
        "No pre-existing browser profile is opened or reused.",
        "The app uses its normal database names only inside those disposable contexts.",
        "The simulated phase2 migration marker and all generated records are test data.",
        "The temporary profile directories are deleted after each test."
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

def wait_for_app(page, app_url, page_errors):
    response = page.goto(app_url, wait_until="domcontentloaded", timeout=90000)
    try:
        page.wait_for_function(
            "() => !!document.getElementById('hubCreateProjectBtn') && "
            "!!window.TextVideoEditerRepository && "
            "!!window.TextVideoEditerAssetHubOrganization",
            timeout=45000
        )
    except PlaywrightTimeoutError:
        diagnostic = page.evaluate("""() => ({
          title: document.title,
          readyState: document.readyState,
          appView: document.body && document.body.dataset.appView,
          bodyText: (document.body && document.body.innerText || '').slice(0,1200),
          openDB: typeof openDB,
          saveBlob: typeof saveBlob,
          submitNewProject: typeof submitNewProject,
          repositoryApi: !!window.TextVideoEditerRepository,
          assetHubApi: !!window.TextVideoEditerAssetHubOrganization,
          createProjectButton: !!document.getElementById('hubCreateProjectBtn'),
          staticScriptCount: document.scripts.length,
          scriptTypes: Array.from(document.scripts).map(node => node.type || 'classic')
        })""")
        REPORT["startupDiagnostics"] = {
            "httpStatus": response.status if response else None,
            "page": diagnostic,
            "pageErrors": page_errors
        }
        try:
            page.screenshot(path=str(REPORT_DIR / "V3.0.094_startup_failure.png"), full_page=True)
        except Exception:
            pass
        raise RuntimeError("App bootstrap timed out: " + json.dumps(REPORT["startupDiagnostics"], ensure_ascii=False))
    page.wait_for_timeout(750)

def launch_test_profile(playwright, app_url, label):
    profile = Path(tempfile.mkdtemp(prefix="tve094-" + label + "-profile-"))
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(profile),
        headless=True,
        viewport={"width": 1365, "height": 900},
        accept_downloads=True,
        args=["--no-sandbox", "--disable-dev-shm-usage"]
    )
    page = context.pages[0] if context.pages else context.new_page()
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    wait_for_app(page, app_url, page_errors)
    names = page.evaluate("async () => (await indexedDB.databases()).map(row => row.name)")
    REPORT["isolatedProfiles"].append({
        "label": label,
        "temporaryProfile": True,
        "profilePathPrefix": profile.name,
        "databaseNamesCreatedByApp": names
    })
    record(label + ": fresh temporary Chromium profile", bool(profile.exists()), "profile=" + profile.name + "; databases=" + ", ".join(names))
    return context, page, page_errors, profile

def evaluate_seed_asset(page, asset_id, migrated):
    result = page.evaluate("""async ({assetId, migrated, pngBase64}) => {
      const db = await window.TextVideoEditerRepository.open();
      if (migrated) {
        await new Promise((resolve, reject) => {
          const tx = db.transaction('migrationRuns', 'readwrite');
          tx.objectStore('migrationRuns').put({
            id: 'acceptance-phase2-' + assetId,
            kind: 'metadata-migration',
            phase: 'phase2',
            status: 'completed',
            startedAt: new Date().toISOString(),
            completedAt: new Date().toISOString(),
            sourceFingerprint: 'isolated-browser-acceptance',
            note: 'Test-only marker; no production data was migrated.'
          });
          tx.oncomplete = resolve;
          tx.onerror = () => reject(tx.error || new Error('migration marker transaction failed'));
          tx.onabort = () => reject(tx.error || new Error('migration marker transaction aborted'));
        });
        localStorage.setItem('textvideoediter.repository.initialized.v1', '1');
        window.TextVideoEditerAssetHubOrganization.invalidate();
      }
      const bytes = Uint8Array.from(atob(pngBase64), c => c.charCodeAt(0));
      const blob = new Blob([bytes], {type:'image/png'});
      const blobSaved = await saveBlob(assetId, blob);
      const metadataSaved = await saveAssetLibraryRecord({
        id: assetId,
        name: 'V3.0.094 acceptance image',
        type: 'image',
        favorite: false,
        tags: ['acceptance'],
        metadata: {
          size: blob.size, mimeType: 'image/png',
          width: 1, height: 1, duration: 0
        }
      });
      const status = await window.TextVideoEditerAssetHubOrganization.getStatus();
      const tx = db.transaction('items', 'readonly');
      const request = tx.objectStore('items').get('asset:' + encodeURIComponent(assetId));
      const commonAsset = await new Promise((resolve, reject) => {
        request.onsuccess = () => resolve(request.result || null);
        request.onerror = () => reject(request.error || new Error('common asset read failed'));
      });
      const legacyAsset = await idbGet('assetLibrary', assetId);
      return {
        blobSaved, metadataSaved, status,
        commonAssetExists: !!commonAsset,
        commonAssetAdapter: commonAsset && commonAsset.storageRef && commonAsset.storageRef.adapter,
        legacyAssetExists: !!legacyAsset,
        blobSize: (await readBlob(assetId))?.size || 0
      };
    }""", {"assetId": asset_id, "migrated": migrated, "pngBase64": PNG_BASE64})
    return result

def run_unmigrated_profile(playwright, app_url):
    context, page, errors, profile = launch_test_profile(playwright, app_url, "unmigrated")
    asset_id = "v3094_unmigrated_" + uuid.uuid4().hex
    try:
        result = evaluate_seed_asset(page, asset_id, False)
        record(
            "未移行プロファイル: 旧素材DBへの保存のみ",
            result["blobSaved"] and result["metadataSaved"] and result["legacyAssetExists"] and result["blobSize"] > 0,
            json.dumps(result, ensure_ascii=False)
        )
        record(
            "未移行プロファイル: 共通itemsへ自動登録しない",
            result["status"]["active"] is False and result["commonAssetExists"] is False,
            json.dumps({"active": result["status"]["active"], "commonAssetExists": result["commonAssetExists"]}, ensure_ascii=False)
        )
        record(
            "未移行プロファイル: JavaScript例外なし",
            len(errors) == 0,
            "; ".join(errors[:5]) or "no uncaught page errors"
        )
    finally:
        context.close()
        shutil.rmtree(profile, ignore_errors=True)

def create_project_through_ui(page, project_name):
    page.locator("#hubCreateProjectBtn").click()
    page.locator("#newProjectModal").wait_for(state="visible", timeout=15000)
    page.locator("#newProjectName").fill(project_name)
    page.locator("#confirmNewProject").click()
    page.wait_for_function(
        "(name) => document.body.dataset.appView === 'editor' && "
        "typeof state !== 'undefined' && state.project && state.project.name === name",
        arg=project_name,
        timeout=45000
    )
    return page.evaluate("() => ({id: state.project.id, name: state.project.name})")

def seed_existing_project_metadata(page, project):
    return page.evaluate("""async ({projectId, projectName}) => {
      const db = await window.TextVideoEditerRepository.open();
      const projectKey = 'project:' + encodeURIComponent(projectId);
      const folderKey = 'folder:projectFolder%3Aacceptance-' + encodeURIComponent(projectId);
      const labelKey = 'label:acceptance-' + encodeURIComponent(projectId);
      const stamp = new Date().toISOString();
      await new Promise((resolve, reject) => {
        const tx = db.transaction(['items','folders','labels','links'], 'readwrite');
        tx.objectStore('folders').put({
          id: folderKey, legacyId: 'acceptance-' + projectId,
          folderKind: 'project', source: 'project-hub',
          name: '受け入れ試験フォルダー', parentId: '',
          createdAt: stamp, updatedAt: stamp, metadataVersion: 1
        });
        tx.objectStore('labels').put({
          id: labelKey, name: '受け入れラベル',
          normalizedName: '受け入れラベル', color: '#778399',
          scope: 'shared', createdAt: stamp, updatedAt: stamp
        });
        tx.objectStore('items').put({
          itemId: projectKey, legacyId: projectId, itemType: 'project',
          displayName: projectName, folderId: folderKey,
          labelIds: [labelKey], isFavorite: true,
          createdAt: stamp, updatedAt: stamp,
          lastOpenedAt: null, sizeBytes: null, availability: 'unverified',
          storageRef: {
            adapter: 'projectDocuments', key: projectId,
            fallbackKey: 'textvideoediter.projectDoc.' + projectId
          },
          metadata: {customAcceptanceField:'keep-me'},
          importedAt: stamp, sourceFingerprint:'acceptance-seed', metadataVersion:1
        });
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error || new Error('project metadata seed failed'));
        tx.onabort = () => reject(tx.error || new Error('project metadata seed aborted'));
      });
      return {projectKey, folderKey, labelKey};
    }""", {"projectId": project["id"], "projectName": project["name"]})

def read_link_state(page, project_id, asset_id, other_relation_id, ghost_id):
    return page.evaluate("""async ({projectId, assetId, otherId, ghostId}) => {
      const db = await window.TextVideoEditerRepository.open();
      const projectKey = 'project:' + encodeURIComponent(projectId);
      const assetKey = 'asset:' + encodeURIComponent(assetId);
      const linkId = 'link:' + encodeURIComponent(projectId) + ':' + encodeURIComponent(assetId);
      const ghostLinkId = 'link:' + encodeURIComponent(projectId) + ':' + encodeURIComponent(ghostId);
      const tx = db.transaction(['items','links'], 'readonly');
      const itemReq = tx.objectStore('items').get(projectKey);
      const assetReq = tx.objectStore('items').get(assetKey);
      const linkReq = tx.objectStore('links').get(linkId);
      const otherReq = tx.objectStore('links').get(otherId);
      const ghostReq = tx.objectStore('links').get(ghostLinkId);
      const [projectItem, assetItem, link, other, ghost] = await Promise.all(
        [itemReq, assetReq, linkReq, otherReq, ghostReq].map(req => new Promise((resolve, reject) => {
          req.onsuccess = () => resolve(req.result || null);
          req.onerror = () => reject(req.error || new Error('repository get failed'));
        }))
      );
      const blob = await readBlob(assetId);
      return {
        projectItem, assetItem, link, other, ghost,
        blobExists: !!blob, blobSize: blob && blob.size || 0
      };
    }""", {
        "projectId": project_id, "assetId": asset_id,
        "otherId": other_relation_id, "ghostId": ghost_id
    })

def run_migrated_profile(playwright, app_url):
    context, page, errors, profile = launch_test_profile(playwright, app_url, "migrated")
    asset_id = "v3094_asset_" + uuid.uuid4().hex
    ghost_id = "v3094_missing_" + uuid.uuid4().hex
    project = None
    other_relation_id = ""
    seeded_keys = None
    try:
        seed = evaluate_seed_asset(page, asset_id, True)
        record(
            "移行済みテストプロファイル: 素材Blob・旧メタデータ・共通item保存",
            seed["blobSaved"] and seed["metadataSaved"] and seed["legacyAssetExists"] and seed["commonAssetExists"] and seed["status"]["active"],
            json.dumps(seed, ensure_ascii=False)
        )

        project_name = "V3.0.094 ブラウザー受け入れ " + uuid.uuid4().hex[:8]
        project = create_project_through_ui(page, project_name)
        record("実UIから新規プロジェクトを作成して編集画面へ移動", bool(project.get("id")) and project["name"] == project_name, json.dumps(project, ensure_ascii=False))

        seeded_keys = seed_existing_project_metadata(page, project)
        other_relation_id = "acceptance-reference:" + uuid.uuid4().hex
        page.evaluate("""async ({projectId, assetId, otherId}) => {
          const db = await window.TextVideoEditerRepository.open();
          const projectKey = 'project:' + encodeURIComponent(projectId);
          const assetKey = 'asset:' + encodeURIComponent(assetId);
          await new Promise((resolve, reject) => {
            const tx = db.transaction('links', 'readwrite');
            tx.objectStore('links').put({
              id: otherId, projectItemId: projectKey, assetItemId: assetKey,
              projectLegacyId: projectId, assetLegacyId: assetId,
              relation: 'references', createdAt: new Date().toISOString(),
              metadataVersion: 1
            });
            tx.oncomplete = resolve;
            tx.onerror = () => reject(tx.error || new Error('other relation seed failed'));
            tx.onabort = () => reject(tx.error || new Error('other relation seed aborted'));
          });
        }""", {"projectId": project["id"], "assetId": asset_id, "otherId": other_relation_id})

        attached = page.evaluate("""async assetId => {
          const count = await attachSharedAssetsToCurrentProject([assetId]);
          const saved = await flushCurrentProjectSave();
          return {count, saved, projectId:state.project.id, assetIds:state.project.assets.map(x=>String(x.id))};
        }""", asset_id)
        record(
            "編集画面から共通素材をプロジェクトへ追加",
            attached["count"] == 1 and attached["saved"] and asset_id in attached["assetIds"],
            json.dumps(attached, ensure_ascii=False)
        )

        live = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        project_item = live["projectItem"] or {}
        record(
            "共通linksへuses関係を同期",
            bool(live["link"]) and live["link"].get("relation") == "uses" and
            live["link"].get("validationStatus") == "confirmed" and
            live["link"].get("projectItemId") == "project:" + project["id"],
            json.dumps({"link":live["link"],"projectItem":project_item}, ensure_ascii=False)
        )
        record(
            "同期時に既存プロジェクト管理情報を保持",
            project_item.get("folderId") == seeded_keys["folderKey"] and
            project_item.get("labelIds") == [seeded_keys["labelKey"]] and
            project_item.get("isFavorite") is True and
            (project_item.get("metadata") or {}).get("customAcceptanceField") == "keep-me",
            json.dumps({
                "folderId":project_item.get("folderId"),
                "labelIds":project_item.get("labelIds"),
                "isFavorite":project_item.get("isFavorite"),
                "customAcceptanceField":(project_item.get("metadata") or {}).get("customAcceptanceField")
            }, ensure_ascii=False)
        )
        record(
            "他のrelationを削除せず保持",
            bool(live["other"]) and live["other"].get("relation") == "references",
            json.dumps(live["other"], ensure_ascii=False)
        )

        usage = page.evaluate("""async assetId => {
          const result = await window.TextVideoEditerAssetHubOrganization.getUsageByAsset();
          const row = result.byAsset.get(assetId);
          return {active:result.active, count:row && row.count, projectIds:row && row.projectIds, projectNames:row && row.projectNames};
        }""", asset_id)
        record(
            "素材使用先レポートが共通linksを参照",
            usage["active"] and usage["count"] == 1 and project["id"] in (usage["projectIds"] or []),
            json.dumps(usage, ensure_ascii=False)
        )

        page.evaluate("""({ghostId}) => commit('受け入れ試験: 未登録素材参照', p => {
          p.assets.push({id:ghostId,name:'未登録テスト素材',type:'image',src:'',metadata:{}});
        })""", {"ghostId":ghost_id})
        page.evaluate("() => flushCurrentProjectSave()")
        ghost_state = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        record(
            "共通itemsにない素材のghost linkを作らない",
            ghost_state["ghost"] is None,
            "ghostLinkExists=" + str(bool(ghost_state["ghost"]))
        )
        page.evaluate("ghostId => removeProjectAssetFromBin(ghostId)", ghost_id)
        page.evaluate("() => flushCurrentProjectSave()")

        page.evaluate("assetId => removeProjectAssetFromBin(assetId)", asset_id)
        page.evaluate("() => flushCurrentProjectSave()")
        removed = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        record(
            "プロジェクトから素材を外すとusesリンクだけ削除",
            removed["link"] is None and bool(removed["other"]) and bool(removed["assetItem"]) and removed["blobExists"],
            json.dumps({
                "usesLinkExists":bool(removed["link"]),
                "otherRelationExists":bool(removed["other"]),
                "commonAssetExists":bool(removed["assetItem"]),
                "blobExists":removed["blobExists"]
            }, ensure_ascii=False)
        )

        page.evaluate("() => undo()")
        page.evaluate("() => flushCurrentProjectSave()")
        undo_state = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        record("Undoでusesリンクを再同期", bool(undo_state["link"]), json.dumps({"linkExists":bool(undo_state["link"])}, ensure_ascii=False))

        page.evaluate("() => redo()")
        page.evaluate("() => flushCurrentProjectSave()")
        redo_state = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        record("Redoでusesリンクを再削除", redo_state["link"] is None, json.dumps({"linkExists":bool(redo_state["link"])}, ensure_ascii=False))

        page.evaluate("async assetId => { await attachSharedAssetsToCurrentProject([assetId]); await flushCurrentProjectSave(); }", asset_id)
        page.reload(wait_until="domcontentloaded", timeout=90000)
        page.wait_for_function("() => typeof openProjectInEditor === 'function' && typeof state !== 'undefined'", timeout=90000)
        page.evaluate("async projectId => { await openProjectInEditor(projectId); }", project["id"])
        page.wait_for_function(
            "(args) => document.body.dataset.appView === 'editor' && state.project && state.project.id === args.projectId && state.project.assets.some(x=>String(x.id)===args.assetId)",
            arg={"projectId":project["id"],"assetId":asset_id},
            timeout=45000
        )
        reloaded = read_link_state(page, project["id"], asset_id, other_relation_id, ghost_id)
        record(
            "再読み込み後にプロジェクト本文・共通linksが維持",
            bool(reloaded["link"]) and reloaded["blobExists"] and
            reloaded["projectItem"].get("folderId") == seeded_keys["folderKey"] and
            reloaded["projectItem"].get("labelIds") == [seeded_keys["labelKey"]],
            json.dumps({
                "linkExists":bool(reloaded["link"]),
                "projectAssetLoaded":True,
                "blobExists":reloaded["blobExists"],
                "folderId":reloaded["projectItem"].get("folderId"),
                "labelIds":reloaded["projectItem"].get("labelIds")
            }, ensure_ascii=False)
        )

        page.evaluate("assetId => removeProjectAssetFromBin(assetId)", asset_id)
        page.evaluate("() => flushCurrentProjectSave()")
        deletion = page.evaluate("""async assetId => {
          const removed = await removeLibraryAsset(assetId);
          const db = await window.TextVideoEditerRepository.open();
          const tx = db.transaction(['items','links'], 'readonly');
          const itemReq = tx.objectStore('items').get('asset:' + encodeURIComponent(assetId));
          const linkReq = tx.objectStore('links').index('byAsset').getAll('asset:' + encodeURIComponent(assetId));
          const [item,links] = await Promise.all([itemReq,linkReq].map(req => new Promise((resolve,reject)=>{
            req.onsuccess=()=>resolve(req.result || (Array.isArray(req.result)?req.result:[]));
            req.onerror=()=>reject(req.error);
          })));
          return {
            removed,
            blobExists:!!(await readBlob(assetId)),
            legacyAssetExists:!!(await idbGet('assetLibrary',assetId)),
            commonAssetExists:!!item,
            remainingCommonLinks:Array.isArray(links)?links.length:0
          };
        }""", asset_id)
        record(
            "未使用素材の物理削除後に共通item・links・Blobを整理",
            deletion["removed"] and not deletion["blobExists"] and
            not deletion["legacyAssetExists"] and not deletion["commonAssetExists"] and
            deletion["remainingCommonLinks"] == 0,
            json.dumps(deletion, ensure_ascii=False)
        )
        record(
            "移行済みプロファイル: JavaScript例外なし",
            len(errors) == 0,
            "; ".join(errors[:5]) or "no uncaught page errors"
        )
    finally:
        context.close()
        shutil.rmtree(profile, ignore_errors=True)

def main():
    server, thread, app_url = start_server()
    try:
        with sync_playwright() as playwright:
            REPORT["browser"] = playwright.chromium.name
            run_unmigrated_profile(playwright, app_url)
            run_migrated_profile(playwright, app_url)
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
    print("BROWSER_ACCEPTANCE_SUMMARY=" + json.dumps(REPORT["summary"], ensure_ascii=False), flush=True)
    if REPORT["summary"]["failed"]:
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
            "failed": sum(1 for item in REPORT["tests"] if not item["passed"]) + 1
        }
        REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
