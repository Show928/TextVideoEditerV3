from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, shutil, tempfile, threading, hashlib

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)
REPORT = RESULTS / "V3.0.095_initial_metadata_migration_ui.json"

SEED_JS = r"""
async () => {
  const dbName = 'TextVideoEditerAssets';
  const req = indexedDB.open(dbName, 8);
  const db = await new Promise((resolve, reject) => {
    req.onupgradeneeded = () => {
      const d = req.result;
      if (!d.objectStoreNames.contains('blobs')) d.createObjectStore('blobs');
      if (!d.objectStoreNames.contains('projects')) d.createObjectStore('projects', {keyPath:'id'});
      if (!d.objectStoreNames.contains('projectDocuments')) d.createObjectStore('projectDocuments', {keyPath:'projectId'});
      if (!d.objectStoreNames.contains('assetLibrary')) d.createObjectStore('assetLibrary', {keyPath:'id'});
      if (!d.objectStoreNames.contains('assetFolders')) d.createObjectStore('assetFolders', {keyPath:'id'});
      if (!d.objectStoreNames.contains('projectAssetLinks')) {
        const s=d.createObjectStore('projectAssetLinks',{keyPath:'id'});
        s.createIndex('byProject','projectId',{unique:false});
        s.createIndex('byAsset','assetId',{unique:false});
      }
      if (!d.objectStoreNames.contains('autosaves')) {
        const s=d.createObjectStore('autosaves',{keyPath:'id'});
        s.createIndex('byProject','projectId',{unique:false});
      }
      if (!d.objectStoreNames.contains('recoveryDrafts')) d.createObjectStore('recoveryDrafts',{keyPath:'id'});
      if (!d.objectStoreNames.contains('projectDocumentsV2')) d.createObjectStore('projectDocumentsV2',{keyPath:'projectId'});
      if (!d.objectStoreNames.contains('projectMigrationBackups')) d.createObjectStore('projectMigrationBackups',{keyPath:'projectId'});
      if (!d.objectStoreNames.contains('projectEditorHistory')) d.createObjectStore('projectEditorHistory',{keyPath:'projectId'});
    };
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
  const now='2026-12-12T00:00:00.000Z';
  const projectId='synthetic-project-001', assetId='synthetic-asset-001', folderId='synthetic-folder-001';
  await new Promise((resolve,reject)=>{
    const tx=db.transaction(['projects','projectDocuments','assetLibrary','assetFolders','projectAssetLinks','blobs','autosaves','recoveryDrafts'],'readwrite');
    tx.objectStore('projects').put({id:projectId,name:'Synthetic Project',createdAt:now,updatedAt:now,width:1920,height:1080,fps:30,tags:['sample-label'],assetCount:1,elementCount:1});
    tx.objectStore('projectDocuments').put({projectId,data:{name:'Synthetic Project',projectSettings:{width:1920,height:1080,fps:30},assets:[{id:assetId}],elements:[{id:'element-001',type:'video',assetId}],syntheticMarker:'KEEP_PROJECT_BODY'}});
    tx.objectStore('assetLibrary').put({id:assetId,name:'Synthetic Clip',type:'video',mimeType:'video/mp4',size:19,addedAt:now,folderId,tags:['sample-label'],favorite:false,fingerprint:'synthetic-fingerprint-v1'});
    tx.objectStore('assetFolders').put({id:folderId,name:'Synthetic Footage',parentId:'',createdAt:now,updatedAt:now});
    tx.objectStore('projectAssetLinks').put({id:'synthetic-link-001',projectId,assetId});
    tx.objectStore('blobs').put(new Blob(['SYNTHETIC_MEDIA_BYTES'],{type:'video/mp4'}),assetId);
    tx.objectStore('autosaves').put({id:'synthetic-autosave-001',projectId,createdAt:now,data:{marker:'KEEP_AUTOSAVE'}});
    tx.objectStore('recoveryDrafts').put({id:'synthetic-recovery-001',projectId,createdAt:now,data:{marker:'KEEP_RECOVERY'}});
    tx.oncomplete=resolve; tx.onerror=()=>reject(tx.error); tx.onabort=()=>reject(tx.error);
  });
  const info={name:db.name,version:db.version,stores:[...db.objectStoreNames],projectId,assetId,folderId};
  db.close();
  return info;
}
"""

SNAPSHOT_JS = r"""
async () => {
  const req=indexedDB.open('TextVideoEditerAssets',8);
  const db=await new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)});
  const names=['projects','projectDocuments','assetLibrary','assetFolders','projectAssetLinks','autosaves','recoveryDrafts'];
  const snapshot={};
  for(const name of names){
    snapshot[name]=await new Promise((resolve,reject)=>{
      const tx=db.transaction(name,'readonly'),q=tx.objectStore(name).getAll();
      let rows=[];q.onsuccess=()=>{rows=q.result||[]};q.onerror=()=>reject(q.error);
      tx.oncomplete=()=>resolve(rows);tx.onerror=()=>reject(tx.error);
    });
  }
  const blob=await new Promise((resolve,reject)=>{
    const tx=db.transaction('blobs','readonly'),q=tx.objectStore('blobs').get('synthetic-asset-001');
    q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);
  });
  snapshot.blob={size:blob?.size||0,type:blob?.type||'',sha256Like:Array.from(new Uint8Array(await blob.arrayBuffer())).join(',')};
  db.close();
  return snapshot;
}
"""

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def start_server(root):
    handler=lambda *args,**kwargs: QuietHandler(*args,directory=str(root),**kwargs)
    server=ThreadingHTTPServer(("127.0.0.1",0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,f"http://127.0.0.1:{server.server_port}/"

def main():
    report={"tests":[],"errors":[],"cleanup":{}}
    temp=Path(tempfile.mkdtemp(prefix="v3095-migration-ui-"))
    webroot=temp/"web"; profile=temp/"profile"; downloads=temp/"downloads"
    webroot.mkdir(); downloads.mkdir()
    (webroot/"index.html").write_text(SOURCE.read_text(encoding="utf-8"),encoding="utf-8")
    (webroot/"blocker.html").write_text("<!doctype html><title>Fixture setup</title>",encoding="utf-8")
    server,origin=start_server(webroot)

    def check(name,ok,detail=""):
        report["tests"].append({"name":name,"passed":bool(ok),"detail":str(detail)})
        print(("PASS" if ok else "FAIL")+" | "+name+" | "+str(detail),flush=True)
        if not ok: report["errors"].append(name)

    try:
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(
                str(profile),headless=True,accept_downloads=True,downloads_path=str(downloads),
                args=["--no-sandbox","--disable-dev-shm-usage"]
            )
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            page_errors=[]
            page.on("pageerror",lambda error:page_errors.append(str(error)))
            page.goto(origin+"blocker.html",wait_until="domcontentloaded",timeout=60000)
            seed=page.evaluate(SEED_JS)
            check("isolated synthetic legacy DB seeded",seed["version"]==8 and all(x in seed["stores"] for x in ["projects","projectDocuments","assetLibrary","assetFolders","projectAssetLinks","blobs"]),seed)
            before=page.evaluate(SNAPSHOT_JS)
            before_json=json.dumps(before,ensure_ascii=False,sort_keys=True)
            page.goto(origin,wait_until="domcontentloaded",timeout=60000)
            page.wait_for_function("!!document.querySelector('#softwareSettingsBtn')",timeout=30000)
            check("V3.0.095 app booted",page.title()=="TextVideoEditer Ver.3.0.095",page.title())
            # The synthetic recovery row intentionally triggers the normal startup prompt.
            page.wait_for_function("document.querySelector('#startupRecoveryOverlay') && !document.querySelector('#startupRecoveryOverlay').hidden",timeout=30000)
            later=page.locator("#startupRecoveryLater")
            check("startup recovery prompt is shown for synthetic recovery record",later.is_visible(),page.locator("#startupRecoveryList").inner_text())
            later.click()
            page.wait_for_function("document.querySelector('#startupRecoveryOverlay')?.hidden===true",timeout=10000)
            after_later=page.evaluate(SNAPSHOT_JS)
            recovery_unchanged=after_later["recoveryDrafts"]==before["recoveryDrafts"]
            check("deferring recovery preserves the synthetic recovery record",recovery_unchanged,{"before":before["recoveryDrafts"],"after":after_later["recoveryDrafts"]})
            # Record a post-startup baseline so the read-only inspector is tested independently
            # from unrelated normal startup bookkeeping.
            inventory_baseline=after_later
            inventory_baseline_json=json.dumps(inventory_baseline,ensure_ascii=False,sort_keys=True)
            # The app starts on the project hub; use its visible global settings entry.
            page.locator("#hubSoftwareSettingsBtn").click()
            page.wait_for_function("document.querySelector('#softwareSettingsModal')?.classList.contains('open')",timeout=10000)
            check("software settings opened through UI",True,"#softwareSettingsModal.open")

            page.locator("#tveRepositoryInspectBtn").click()
            page.wait_for_function("document.querySelector('#tveRepositoryInspectStatus')?.textContent?.startsWith('検査完了：')",timeout=60000)
            inspect_status=page.locator("#tveRepositoryInspectStatus").inner_text()
            check("read-only inventory detects synthetic project and asset","プロジェクト 1件" in inspect_status and "素材 1件" in inspect_status,inspect_status)
            after_inspect=page.evaluate(SNAPSHOT_JS)
            inspect_unchanged=json.dumps(after_inspect,ensure_ascii=False,sort_keys=True)==inventory_baseline_json
            changed={key:{"before":inventory_baseline.get(key),"after":after_inspect.get(key)} for key in inventory_baseline if inventory_baseline.get(key)!=after_inspect.get(key)}
            check("read-only inventory leaves legacy source data unchanged",inspect_unchanged,changed or "no source DB changes")

            preview_btn=page.locator("#tveRepositoryMigrationPreviewBtn")
            check("preview enabled only after inventory",preview_btn.is_enabled(),preview_btn.is_enabled())
            preview_btn.click()
            try:
                page.wait_for_function("() => ['complete','error'].includes(document.querySelector('#tveRepositoryMigrationStatus')?.dataset.state)",timeout=30000)
            except Exception:
                pass
            migration_status=page.locator("#tveRepositoryMigrationStatus").inner_text()
            migration_state=page.locator("#tveRepositoryMigrationStatus").get_attribute("data-state")
            preview_visible=page.locator("#tveRepositoryMigrationPreview").is_visible()
            check("migration preview is generated",preview_visible and migration_state=="complete" and "対象の確認が完了" in migration_status,{"state":migration_state,"status":migration_status,"pageErrors":page_errors})
            if not preview_visible or migration_state!="complete":
                raise RuntimeError("migration preview failed: "+migration_status)
            planned=page.locator("#tveRepositoryMigrationStats").inner_text()
            check("preview identifies project, asset, folder and relation",all(x in planned for x in ["プロジェクト","素材","フォルダー","関連"]),planned)

            backup_btn=page.locator("#tveRepositoryBackupBtn")
            backup_ack=page.locator("#tveRepositoryBackupAck")
            migrate_ack=page.locator("#tveRepositoryMigrationAck")
            migrate_btn=page.locator("#tveRepositoryMigrateBtn")
            check("migration gate remains closed before verified backup",backup_btn.is_enabled() and backup_ack.is_disabled() and migrate_ack.is_disabled() and migrate_btn.is_disabled(),{"backup":backup_btn.is_enabled(),"backupAckDisabled":backup_ack.is_disabled(),"migrationAckDisabled":migrate_ack.is_disabled(),"migrateDisabled":migrate_btn.is_disabled()})

            observed_downloads=[]
            page.on("download",lambda item:observed_downloads.append(item))
            backup_btn.click()
            try:
                page.wait_for_function(
                    "() => ['success','error'].includes(document.querySelector('#tveRepositoryBackupStatus')?.dataset.state)",
                    timeout=90000
                )
            except Exception:
                pass
            backup_status=page.locator("#tveRepositoryBackupStatus").inner_text()
            if not observed_downloads:
                raise RuntimeError("backup did not emit a browser download event; backup status="+backup_status)
            download=observed_downloads[0]
            backup_path=downloads/"synthetic-migration-backup.tvebackup"
            download.save_as(str(backup_path))
            page.wait_for_function("document.querySelector('#tveRepositoryBackupAck') && !document.querySelector('#tveRepositoryBackupAck').disabled",timeout=30000)
            backup_status=page.locator("#tveRepositoryBackupStatus").inner_text()
            backup_ok=backup_path.exists() and backup_path.stat().st_size>100 and backup_path.suffix==".tvebackup" and "検証成功" in backup_status
            check("complete backup validated and download saved",backup_ok,{"file":backup_path.name,"size":backup_path.stat().st_size if backup_path.exists() else 0,"status":backup_status})
            check("backup acknowledgement required before migration acknowledgement",backup_ack.is_enabled() and migrate_ack.is_disabled() and migrate_btn.is_disabled(),{"backupAckEnabled":backup_ack.is_enabled(),"migrationAckDisabled":migrate_ack.is_disabled(),"migrateDisabled":migrate_btn.is_disabled()})

            backup_ack.check()
            check("backup save acknowledgement unlocks metadata acknowledgement",migrate_ack.is_enabled() and migrate_btn.is_disabled(),{"migrationAckEnabled":migrate_ack.is_enabled(),"migrateDisabled":migrate_btn.is_disabled()})
            migrate_ack.check()
            check("both explicit acknowledgements enable migration",migrate_btn.is_enabled(),migrate_btn.is_enabled())
            migrate_btn.click()
            page.wait_for_function("document.querySelector('#tveRepositoryMigrationStatus')?.textContent?.startsWith('登録完了：')",timeout=60000)
            final_status=page.locator("#tveRepositoryMigrationStatus").inner_text()
            check("metadata-only migration completes", "登録完了：" in final_status,final_status)

            repo=page.evaluate("""async () => {
              const db=await window.TextVideoEditerRepository.open();
              const names=['items','folders','labels','links','migrationRuns'];
              const data={version:db.version,stores:[...db.objectStoreNames]};
              for(const name of names)data[name]=await new Promise((resolve,reject)=>{
                const tx=db.transaction(name,'readonly'),q=tx.objectStore(name).getAll();
                let rows=[];q.onsuccess=()=>{rows=q.result||[]};q.onerror=()=>reject(q.error);
                tx.oncomplete=()=>resolve(rows);tx.onerror=()=>reject(tx.error);
              });
              db.close(); return data;
            }""")
            expected_project="project:synthetic-project-001"
            expected_asset="asset:synthetic-asset-001"
            inserted=any(row.get("itemId")==expected_project for row in repo["items"]) and any(row.get("itemId")==expected_asset for row in repo["items"])
            check("repository contains migrated project and asset metadata",inserted,{"itemIds":[r.get("itemId") for r in repo["items"]]})
            check("repository contains folder, label, link and migration audit",len(repo["folders"])==1 and len(repo["labels"])==1 and len(repo["links"])==1 and len(repo["migrationRuns"])>=1,{"folders":len(repo["folders"]),"labels":len(repo["labels"]),"links":len(repo["links"]),"migrationRuns":len(repo["migrationRuns"])})
            after_commit=page.evaluate(SNAPSHOT_JS)
            preserved=json.dumps(after_commit,ensure_ascii=False,sort_keys=True)==inventory_baseline_json
            check("legacy project body, media Blob, autosave and recovery data remain unchanged",preserved,"source DB snapshot comparison before/after commit")
            check("no uncaught page errors",not page_errors,page_errors)
            ctx.close()
    except Exception as error:
        report["errors"].append(repr(error))
        print("ERROR | "+repr(error),flush=True)
    finally:
        try: server.shutdown(); server.server_close()
        except Exception: pass
        shutil.rmtree(temp,ignore_errors=True)
        report["cleanup"]={"temporaryProfileWebrootDownloadsDeleted":not temp.exists(),"serverClosed":True}
    report["passed"]=sum(1 for x in report["tests"] if x["passed"])
    report["total"]=len(report["tests"]);report["failed"]=report["total"]-report["passed"]
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if report["failed"] or report["errors"] or not report["cleanup"]["temporaryProfileWebrootDownloadsDeleted"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
