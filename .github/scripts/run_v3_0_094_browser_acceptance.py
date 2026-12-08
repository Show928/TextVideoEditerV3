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
      const requestValue = request => new Promise((resolve, reject) => {
        request.onsuccess = () => resolve(request.result || null);
        request.onerror = () => reject(request.error || new Error('IndexedDB request failed'));
      });
      const transactionDone = tx => new Promise((resolve, reject) => {
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error || new Error('IndexedDB transaction failed'));
        tx.onabort = () => reject(tx.error || new Error('IndexedDB transaction aborted'));
      });
      const common = await window.TextVideoEditerRepository.open();
      const assetIdText = String(assetId);
      const bytes = Uint8Array.from(atob(pngBase64), c => c.charCodeAt(0));
      const blob = new Blob([bytes], {type:'image/png'});
      const record = {
        id: assetIdText,
        name: 'V3.0.094 acceptance image',
        type: 'image',
        mimeType: 'image/png',
        size: blob.size,
        addedAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        tags: ['acceptance'],
        favorite: false,
        duration: null, width: 1, height: 1,
        waveform: null, previewVersion: 0, previewError: '',
        folderId: '', fingerprint: '', fingerprintVersion: 0, duplicateOf: ''
      };
      const legacy = await new Promise((resolve, reject) => {
        const req = indexedDB.open('TextVideoEditerAssets');
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error || new Error('legacy DB open failed'));
        req.onblocked = () => reject(new Error('legacy DB open blocked'));
      });
      if (!legacy.objectStoreNames.contains('assetLibrary') || !legacy.objectStoreNames.contains('blobs')) {
        throw new Error('Expected legacy asset stores do not exist: ' + [...legacy.objectStoreNames].join(','));
      }
      const tx = legacy.transaction(['blobs','assetLibrary'], 'readwrite');
      tx.objectStore('blobs').put(blob, assetIdText);
      tx.objectStore('assetLibrary').put(record);
      await transactionDone(tx);
      if (migrated) {
        const mark = common.transaction('migrationRuns', 'readwrite');
        mark.objectStore('migrationRuns').put({
          id: 'acceptance-phase2-' + assetIdText,
          kind: 'metadata-migration', phase: 'phase2', status: 'completed',
          startedAt: new Date().toISOString(), completedAt: new Date().toISOString(),
          sourceFingerprint: 'isolated-browser-acceptance',
          note: 'Test-only marker; no production data was migrated.'
        });
        await transactionDone(mark);
        localStorage.setItem('textvideoediter.repository.initialized.v1', '1');
        window.TextVideoEditerAssetHubOrganization.invalidate();
      }
      const bridgeWrite = migrated
        ? await window.TextVideoEditerAssetHubOrganization.saveAssets([record])
        : {ok:true,active:false};
      const status = await window.TextVideoEditerAssetHubOrganization.getStatus();
      const commonAsset = await requestValue(common.transaction('items','readonly').objectStore('items').get('asset:' + encodeURIComponent(assetIdText)));
      const legacyAsset = await requestValue(legacy.transaction('assetLibrary','readonly').objectStore('assetLibrary').get(assetIdText));
      const storedBlob = await requestValue(legacy.transaction('blobs','readonly').objectStore('blobs').get(assetIdText));
      legacy.close();
      return {
        blobSaved: storedBlob instanceof Blob,
        metadataSaved: !!legacyAsset,
        status, bridgeWrite,
        commonAssetExists: !!commonAsset,
        commonAssetAdapter: commonAsset && commonAsset.storageRef && commonAsset.storageRef.adapter,
        legacyAssetExists: !!legacyAsset,
        blobSize: storedBlob && storedBlob.size || 0
      };
    }""", {"assetId": asset_id, "migrated": migrated, "pngBase64": PNG_BASE64})
    return result

def switch_library_scope(page, scope):
    restore = page.locator('[data-cut-expand="library"]')
    if restore.count() and restore.is_visible():
        restore.dispatch_event("click")
        page.wait_for_timeout(450)
    # Dispatch the registered click event even when the editor keeps an inactive pane inert.
    # The application event delegation and actual view-switch handler still execute.
    target = page.locator('[data-cut-library-scope="' + scope + '"]')
    target.dispatch_event("click")
    page.wait_for_timeout(500)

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
    page.wait_for_function("() => document.body.dataset.appView === 'editor'", timeout=45000)
    page.wait_for_timeout(1800)
    project = page.evaluate("""async name => {
      const db = await new Promise((resolve,reject)=>{
        const req=indexedDB.open('TextVideoEditerAssets');
        req.onsuccess=()=>resolve(req.result);
        req.onerror=()=>reject(req.error || new Error('legacy DB open failed'));
      });
      const tx=db.transaction('projectDocuments','readonly');
      const req=tx.objectStore('projectDocuments').getAll();
      const docs=await new Promise((resolve,reject)=>{
        req.onsuccess=()=>resolve(req.result||[]);
        req.onerror=()=>reject(req.error || new Error('project documents read failed'));
      });
      db.close();
      const row=docs.find(doc=>doc && doc.data && doc.data.name===name);
      if(!row)throw new Error('New project document was not persisted: '+name);
      return {id:String(row.projectId),name:row.data.name};
    }""", project_name)
    return project

def seed_existing_project_metadata(page, project):
    return page.evaluate("""async ({projectId, projectName}) => {
      const db = await window.TextVideoEditerRepository.open();
      const projectKey = 'project:' + encodeURIComponent(projectId);
      const folderKey = 'folder:' + encodeURIComponent('projectFolder:acceptance-' + projectId);
      const labelKey = 'label:acceptance-' + encodeURIComponent(projectId);
      const stamp = new Date().toISOString();
      const tx = db.transaction(['items','folders','labels','links'], 'readwrite');
      tx.objectStore('folders').put({
        id:folderKey,legacyId:'acceptance-'+projectId,folderKind:'project',source:'project-hub',
        name:'受け入れ試験フォルダー',parentId:'',createdAt:stamp,updatedAt:stamp,metadataVersion:1
      });
      tx.objectStore('labels').put({
        id:labelKey,name:'受け入れラベル',normalizedName:'受け入れラベル',
        color:'#778399',scope:'shared',createdAt:stamp,updatedAt:stamp
      });
      tx.objectStore('items').put({
        itemId:projectKey,legacyId:projectId,itemType:'project',displayName:projectName,
        folderId:folderKey,labelIds:[labelKey],isFavorite:true,createdAt:stamp,updatedAt:stamp,
        lastOpenedAt:null,sizeBytes:null,availability:'unverified',
        storageRef:{adapter:'projectDocuments',key:projectId,fallbackKey:'textvideoediter.projectDoc.'+projectId},
        metadata:{customAcceptanceField:'keep-me'},
        importedAt:stamp,sourceFingerprint:'acceptance-seed',metadataVersion:1
      });
      await new Promise((resolve,reject)=>{
        tx.oncomplete=resolve;
        tx.onerror=()=>reject(tx.error || new Error('project metadata seed failed'));
        tx.onabort=()=>reject(tx.error || new Error('project metadata seed aborted'));
      });
      return {projectKey,folderKey,labelKey};
    }""", {"projectId": project["id"], "projectName": project["name"]})

def read_link_state(page, project_id, asset_id, other_relation_id, ghost_id):
    return page.evaluate("""async ({projectId, assetId, otherId, ghostId}) => {
      const value = request => new Promise((resolve,reject)=>{
        request.onsuccess=()=>resolve(request.result || null);
        request.onerror=()=>reject(request.error || new Error('IndexedDB read failed'));
      });
      const common=await window.TextVideoEditerRepository.open();
      const projectKey='project:'+encodeURIComponent(projectId);
      const assetKey='asset:'+encodeURIComponent(assetId);
      const linkId='link:'+encodeURIComponent(projectId)+':'+encodeURIComponent(assetId);
      const ghostLinkId='link:'+encodeURIComponent(projectId)+':'+encodeURIComponent(ghostId);
      const tx=common.transaction(['items','links'],'readonly');
      const [projectItem,assetItem,link,other,ghost]=await Promise.all([
        value(tx.objectStore('items').get(projectKey)),
        value(tx.objectStore('items').get(assetKey)),
        value(tx.objectStore('links').get(linkId)),
        value(tx.objectStore('links').get(otherId)),
        value(tx.objectStore('links').get(ghostLinkId))
      ]);
      const legacy=await new Promise((resolve,reject)=>{
        const req=indexedDB.open('TextVideoEditerAssets');
        req.onsuccess=()=>resolve(req.result);
        req.onerror=()=>reject(req.error || new Error('legacy DB open failed'));
      });
      const blob=await value(legacy.transaction('blobs','readonly').objectStore('blobs').get(assetId));
      legacy.close();
      return {projectItem,assetItem,link,other,ghost,blobExists:blob instanceof Blob,blobSize:blob&&blob.size||0};
    }""", {"projectId": project_id, "assetId": asset_id, "otherId": other_relation_id, "ghostId": ghost_id})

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
            seed["blobSaved"] and seed["metadataSaved"] and seed["legacyAssetExists"] and
            seed["commonAssetExists"] and seed["status"]["active"] and seed["bridgeWrite"]["ok"],
            json.dumps(seed, ensure_ascii=False)
        )

        project_name = "V3.0.094 ブラウザー受け入れ " + uuid.uuid4().hex[:8]
        project = create_project_through_ui(page, project_name)
        record("実UIから新規プロジェクトを作成して編集画面へ移動", bool(project.get("id")) and project["name"] == project_name, json.dumps(project, ensure_ascii=False))

        seeded_keys = seed_existing_project_metadata(page, project)
        other_relation_id = "acceptance-reference:" + uuid.uuid4().hex
        page.evaluate("""async ({projectId,assetId,otherId}) => {
          const db=await window.TextVideoEditerRepository.open();
          const projectKey='project:'+encodeURIComponent(projectId);
          const assetKey='asset:'+encodeURIComponent(assetId);
          const tx=db.transaction('links','readwrite');
          tx.objectStore('links').put({
            id:otherId,projectItemId:projectKey,assetItemId:assetKey,
            projectLegacyId:projectId,assetLegacyId:assetId,
            relation:'references',createdAt:new Date().toISOString(),metadataVersion:1
          });
          await new Promise((resolve,reject)=>{
            tx.oncomplete=resolve;
            tx.onerror=()=>reject(tx.error || new Error('other relation seed failed'));
            tx.onabort=()=>reject(tx.error || new Error('other relation seed aborted'));
          });
        }""", {"projectId":project["id"],"assetId":asset_id,"otherId":other_relation_id})

        switch_library_scope(page, "shared")
        add_button = page.locator('#cutSharedLibraryList [data-cut-shared-add="' + asset_id + '"]')
        add_button.wait_for(state="visible",timeout=20000)
        add_button.dispatch_event("click")
        page.wait_for_timeout(2500)
        attached = page.evaluate("""async ({projectId,assetId}) => {
          const db=await window.TextVideoEditerRepository.open();
          const linkId='link:'+encodeURIComponent(projectId)+':'+encodeURIComponent(assetId);
          const tx=db.transaction('links','readonly');
          const req=tx.objectStore('links').get(linkId);
          const link=await new Promise((resolve,reject)=>{
            req.onsuccess=()=>resolve(req.result||null);
            req.onerror=()=>reject(req.error || new Error('link read failed'));
          });
          const legacy=await new Promise((resolve,reject)=>{
            const open=indexedDB.open('TextVideoEditerAssets');
            open.onsuccess=()=>resolve(open.result);
            open.onerror=()=>reject(open.error);
          });
          const docs=legacy.transaction('projectDocuments','readonly').objectStore('projectDocuments');
          const docReq=docs.get(projectId);
          const doc=await new Promise((resolve,reject)=>{
            docReq.onsuccess=()=>resolve(docReq.result||null);
            docReq.onerror=()=>reject(docReq.error);
          });
          legacy.close();
          return {link,projectAssetIds:(doc?.data?.assets||[]).map(x=>String(x.id)),projectId};
        }""", {"projectId":project["id"],"assetId":asset_id})
        record(
            "編集画面の共通ライブラリ操作で素材をプロジェクトに追加・同期",
            bool(attached["link"]) and attached["link"].get("relation")=="uses" and asset_id in attached["projectAssetIds"],
            json.dumps(attached,ensure_ascii=False)
        )

        live=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        project_item=live["projectItem"] or {}
        record(
            "共通linksへuses関係を同期",
            bool(live["link"]) and live["link"].get("relation")=="uses" and
            live["link"].get("validationStatus")=="confirmed" and
            live["link"].get("projectItemId")==seeded_keys["projectKey"],
            json.dumps({"link":live["link"],"projectItem":project_item},ensure_ascii=False)
        )
        record(
            "同期時に既存プロジェクト管理情報を保持",
            project_item.get("folderId")==seeded_keys["folderKey"] and
            project_item.get("labelIds")==[seeded_keys["labelKey"]] and
            project_item.get("isFavorite") is True and
            (project_item.get("metadata") or {}).get("customAcceptanceField")=="keep-me",
            json.dumps({
              "folderId":project_item.get("folderId"),
              "labelIds":project_item.get("labelIds"),
              "isFavorite":project_item.get("isFavorite"),
              "customAcceptanceField":(project_item.get("metadata") or {}).get("customAcceptanceField")
            },ensure_ascii=False)
        )
        record("他のrelationを削除せず保持",bool(live["other"]) and live["other"].get("relation")=="references",json.dumps(live["other"],ensure_ascii=False))

        usage=page.evaluate("""async assetId=>{
          const result=await window.TextVideoEditerAssetHubOrganization.getUsageByAsset();
          const row=result.byAsset.get(assetId);
          return {active:result.active,count:row&&row.count,projectIds:row&&row.projectIds,projectNames:row&&row.projectNames};
        }""",asset_id)
        record(
            "素材使用先レポートが共通linksを参照",
            usage["active"] and usage["count"]==1 and project["id"] in (usage["projectIds"] or []),
            json.dumps(usage,ensure_ascii=False)
        )

        # The public bridge receives an isolated document snapshot with a missing asset ID.
        page.evaluate("""async ({projectId,ghostId})=>{
          const db=await window.TextVideoEditerRepository.open();
          const legacy=await new Promise((resolve,reject)=>{
            const req=indexedDB.open('TextVideoEditerAssets');
            req.onsuccess=()=>resolve(req.result);
            req.onerror=()=>reject(req.error);
          });
          const req=legacy.transaction('projectDocuments','readonly').objectStore('projectDocuments').get(projectId);
          const row=await new Promise((resolve,reject)=>{
            req.onsuccess=()=>resolve(req.result);
            req.onerror=()=>reject(req.error);
          });
          legacy.close();
          const snapshot={...row.data,assets:[...(row.data.assets||[]),{id:ghostId}]};
          await window.TextVideoEditerAssetHubOrganization.syncProjectLinks(snapshot);
        }""",{"projectId":project["id"],"ghostId":ghost_id})
        ghost_state=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        record("共通itemsにない素材のghost linkを作らない",ghost_state["ghost"] is None,"ghostLinkExists="+str(bool(ghost_state["ghost"])))

        switch_library_scope(page, "project")
        remove_button=page.locator('#mediaLibraryList [data-remove-project-asset="'+asset_id+'"]')
        remove_button.wait_for(state="visible",timeout=20000)
        remove_button.dispatch_event("click")
        page.wait_for_timeout(2500)
        removed=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        record(
            "プロジェクトから素材を外すとusesリンクだけ削除",
            removed["link"] is None and bool(removed["other"]) and bool(removed["assetItem"]) and removed["blobExists"],
            json.dumps({
                "usesLinkExists":bool(removed["link"]),
                "otherRelationExists":bool(removed["other"]),
                "commonAssetExists":bool(removed["assetItem"]),
                "blobExists":removed["blobExists"]
            },ensure_ascii=False)
        )

        page.locator("#undoBtn").dispatch_event("click")
        page.wait_for_timeout(2500)
        undo_state=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        record("Undoでusesリンクを再同期",bool(undo_state["link"]),json.dumps({"linkExists":bool(undo_state["link"])},ensure_ascii=False))

        page.locator("#redoBtn").dispatch_event("click")
        page.wait_for_timeout(2500)
        redo_state=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        record("Redoでusesリンクを再削除",redo_state["link"] is None,json.dumps({"linkExists":bool(redo_state["link"])},ensure_ascii=False))

        page.locator('[data-cut-library-scope="shared"]').click()
        page.locator('#cutSharedLibraryList [data-cut-shared-add="'+asset_id+'"]').wait_for(state="visible",timeout=20000)
        page.locator('#cutSharedLibraryList [data-cut-shared-add="'+asset_id+'"]').dispatch_event("click")
        page.wait_for_timeout(2500)
        page.reload(wait_until="domcontentloaded",timeout=90000)
        wait_for_app(page,app_url,errors)
        reloaded=read_link_state(page,project["id"],asset_id,other_relation_id,ghost_id)
        legacy=page.evaluate("""async projectId=>{
          const db=await new Promise((resolve,reject)=>{
            const req=indexedDB.open('TextVideoEditerAssets');
            req.onsuccess=()=>resolve(req.result);
            req.onerror=()=>reject(req.error);
          });
          const req=db.transaction('projectDocuments','readonly').objectStore('projectDocuments').get(projectId);
          const row=await new Promise((resolve,reject)=>{
            req.onsuccess=()=>resolve(req.result||null);
            req.onerror=()=>reject(req.error);
          });
          db.close();
          return {assetIds:(row?.data?.assets||[]).map(x=>String(x.id))};
        }""",project["id"])
        record(
            "再読み込み後にプロジェクト本文・共通linksが維持",
            bool(reloaded["link"]) and reloaded["blobExists"] and asset_id in legacy["assetIds"] and
            reloaded["projectItem"].get("folderId")==seeded_keys["folderKey"] and
            reloaded["projectItem"].get("labelIds")==[seeded_keys["labelKey"]],
            json.dumps({
                "linkExists":bool(reloaded["link"]),
                "projectAssetLoaded":asset_id in legacy["assetIds"],
                "blobExists":reloaded["blobExists"],
                "folderId":reloaded["projectItem"].get("folderId"),
                "labelIds":reloaded["projectItem"].get("labelIds")
            },ensure_ascii=False)
        )
        record("移行済みプロファイル: JavaScript例外なし",len(errors)==0,"; ".join(errors[:5]) or "no uncaught page errors")
    finally:
        context.close()
        shutil.rmtree(profile,ignore_errors=True)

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
