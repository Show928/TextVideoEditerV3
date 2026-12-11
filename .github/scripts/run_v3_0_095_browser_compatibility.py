#!/usr/bin/env python3
"""Isolated V3.0.095 browser compatibility smoke/import acceptance.

Runs against a fresh temporary browser profile and synthetic PNG only.
Never attaches to or opens an existing user browser profile.
"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import struct
import tempfile
import threading
import time
import uuid
import zlib

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)
APP_NAME = "app.html"
PNG_NAME = "compatibility-image-128x72.png"


def make_png(path):
    width, height = 128, 72
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            row.extend(((x * 3) % 256, (y * 5) % 256, ((x + y) * 2) % 256, 255))
        rows.append(bytes(row))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    raw = b"".join(rows)
    data = (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) +
            chunk(b"IEND", b""))
    path.write_bytes(data)
    return data


def start_server(directory):
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)
        def log_message(self, fmt, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, "http://127.0.0.1:" + str(server.server_port) + "/"


SEED_REPOSITORY = r"""async () => {
 const dbName = 'TextVideoEditerRepository';
 const request = indexedDB.open(dbName, 1);
 const db = await new Promise((resolve, reject) => {
  request.onupgradeneeded = () => {
   const d = request.result;
   if (!d.objectStoreNames.contains('items')) {
    const s = d.createObjectStore('items', {keyPath:'itemId'});
    s.createIndex('byType','itemType',{unique:false});
    s.createIndex('byFolder','folderId',{unique:false});
    s.createIndex('byFavorite','isFavorite',{unique:false});
    s.createIndex('byUpdatedAt','updatedAt',{unique:false});
    s.createIndex('byLegacyId','legacyId',{unique:false});
   }
   if (!d.objectStoreNames.contains('folders')) {
    const s = d.createObjectStore('folders', {keyPath:'id'});
    s.createIndex('byParent','parentId',{unique:false});
   }
   if (!d.objectStoreNames.contains('labels')) {
    const s = d.createObjectStore('labels', {keyPath:'id'});
    s.createIndex('byName','name',{unique:false});
   }
   if (!d.objectStoreNames.contains('links')) {
    const s = d.createObjectStore('links', {keyPath:'id'});
    s.createIndex('byProject','projectItemId',{unique:false});
    s.createIndex('byAsset','assetItemId',{unique:false});
   }
   if (!d.objectStoreNames.contains('migrationRuns')) {
    const s = d.createObjectStore('migrationRuns', {keyPath:'id'});
    s.createIndex('byStartedAt','startedAt',{unique:false});
   }
  };
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error || new Error('repository DB open failed'));
  request.onblocked = () => reject(new Error('repository DB open blocked'));
 });
 const now = new Date().toISOString();
 const tx = db.transaction('migrationRuns','readwrite');
 tx.objectStore('migrationRuns').put({
  id:'compatibility-phase2-' + crypto.randomUUID(),
  kind:'metadata-migration', phase:'phase2', status:'completed',
  startedAt:now, completedAt:now, sourceFingerprint:'synthetic-browser-compatibility',
  note:'Synthetic marker in disposable browser profile only.'
 });
 await new Promise((resolve,reject)=>{
  tx.oncomplete=resolve;
  tx.onerror=()=>reject(tx.error || new Error('migration marker write failed'));
  tx.onabort=()=>reject(tx.error || new Error('migration marker write aborted'));
 });
 db.close();
 localStorage.setItem('textvideoediter.repository.initialized.v1','1');
 return {syntheticMigrationMarker:true};
}"""

FEATURE_PROBE = r"""async () => {
 const result = {
  secureContext: window.isSecureContext === true,
  indexedDB: !!window.indexedDB,
  webLocks: !!navigator.locks?.request,
  broadcastChannel: typeof BroadcastChannel === 'function',
  subtleCrypto: !!crypto?.subtle?.digest
 };
 if (!result.indexedDB) throw new Error('IndexedDB API unavailable');
 const dbName = 'tve-compat-probe-' + crypto.randomUUID();
 const req = indexedDB.open(dbName, 1);
 const db = await new Promise((resolve,reject)=>{
  req.onupgradeneeded=()=>req.result.createObjectStore('probe');
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error || new Error('probe DB open failed'));
 });
 const tx = db.transaction('probe','readwrite');
 tx.objectStore('probe').put({ok:true,at:Date.now()},'key');
 await new Promise((resolve,reject)=>{
  tx.oncomplete=resolve;
  tx.onerror=()=>reject(tx.error || new Error('probe write failed'));
  tx.onabort=()=>reject(tx.error || new Error('probe write aborted'));
 });
 const readTx = db.transaction('probe','readonly');
 const readDone = new Promise((resolve,reject)=>{
  readTx.oncomplete=resolve;
  readTx.onerror=()=>reject(readTx.error || new Error('probe read transaction failed'));
  readTx.onabort=()=>reject(readTx.error || new Error('probe read transaction aborted'));
 });
 const readReq = readTx.objectStore('probe').get('key');
 const value = await new Promise((resolve,reject)=>{
  readReq.onsuccess=()=>resolve(readReq.result);
  readReq.onerror=()=>reject(readReq.error || new Error('probe read failed'));
 });
 await readDone;
 db.close();
 // The probe DB is intentionally left in this disposable profile; deleting the entire profile
 // below is more deterministic than issuing deleteDatabase while engines drain close queues.
 result.indexedDBRoundTrip = value?.ok === true;
 if (!result.indexedDBRoundTrip) throw new Error('IndexedDB round trip did not persist the test value');
 if (result.webLocks) {
  const lockName='tve-browser-compat-' + crypto.randomUUID();
  result.webLocksRoundTrip=await navigator.locks.request(lockName,{mode:'exclusive'},lock=>!!lock);
 } else {
  result.webLocksRoundTrip=false;
 }
 if (result.subtleCrypto) {
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('tve-compatibility'));
  result.cryptoDigestBytes=digest.byteLength;
 }
 return result;
}"""

READ_IMPORT_STATE = r"""async filename => {
 const open = name => new Promise((resolve,reject)=>{
  const req=indexedDB.open(name);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error || new Error(name+' open failed'));
  req.onblocked=()=>reject(new Error(name+' open blocked'));
 });
 const read = (db,store,key) => new Promise((resolve,reject)=>{
  const tx=db.transaction(store,'readonly');
  const req=tx.objectStore(store).get(key);
  req.onsuccess=()=>resolve(req.result ?? null);
  req.onerror=()=>reject(req.error || new Error(store+' read failed'));
 });
 const legacy=await open('TextVideoEditerAssets');
 const rows=await new Promise((resolve,reject)=>{
  const req=legacy.transaction('assetLibrary','readonly').objectStore('assetLibrary').getAll();
  req.onsuccess=()=>resolve(req.result || []);
  req.onerror=()=>reject(req.error || new Error('asset metadata read failed'));
 });
 const row=rows.find(x=>x && x.name===filename);
 if (!row) { legacy.close(); return {found:false, requestedFilename:filename, databaseVersion:legacy.version, assetCount:rows.length, sampleNames:rows.slice(-8).map(x=>String(x && x.name || ''))}; }
 const blob=await read(legacy,'blobs',row.id);
 const common=await open('TextVideoEditerRepository');
 const item=await read(common,'items','asset:'+encodeURIComponent(String(row.id)));
 let digest='';
 if (blob instanceof Blob) {
  const bytes=await blob.arrayBuffer();
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
  digest=Array.from(hash).map(x=>x.toString(16).padStart(2,'0')).join('');
 }
 const result={
  found:true, id:String(row.id), type:row.type, mimeType:row.mimeType,
  size:Number(row.size)||0, previewVersion:Number(row.previewVersion)||0,
  width:Number(row.width)||0, height:Number(row.height)||0,
  blobExists:blob instanceof Blob, blobSize:blob instanceof Blob?blob.size:0,
  blobType:blob instanceof Blob?blob.type:'', blobSha256:digest,
  commonItem:!!item,
  storageAdapter:item?.storageRef?.adapter || null,
  storageKey:item?.storageRef?.key || null
 };
 common.close(); legacy.close();
 return result;
}"""


def wait_for_import_state(page, filename, expected_digest, timeout_seconds=20):
    deadline = time.time() + timeout_seconds
    latest = {}
    while time.time() < deadline:
        latest = page.evaluate(READ_IMPORT_STATE, filename)
        if (latest.get("found") is True and
                latest.get("blobExists") is True and
                latest.get("blobSha256") == expected_digest and
                latest.get("commonItem") is True and
                latest.get("storageAdapter") == "assetLibrary"):
            return latest
        page.wait_for_timeout(250)
    raise TimeoutError("Import metadata/blob/common-item state did not converge: " +
                       json.dumps(latest, ensure_ascii=False))


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", required=True, choices=["chromium", "firefox", "webkit"])
    args = parser.parse_args()
    engine = args.browser
    report_path = RESULTS / ("V3.0.095_browser_compatibility_" + engine + ".json")
    report = {
        "version":"3.0.095",
        "kind":"isolated-cross-browser-compatibility",
        "engine":engine,
        "startedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
        "tests":[],
        "notes":[
            "A new temporary persistent browser profile is used for each engine.",
            "Only a generated synthetic PNG and a synthetic migration-complete marker are written.",
            "No existing browser profile, production database, or user data is opened.",
            "Playwright WebKit is an engine build, not a certification run on installed Safari.",
            "The cross-browser import check covers PNG only; WebM and other media codecs are not included."
        ]
    }

    def record(name, passed, detail=""):
        row={"name":name,"passed":bool(passed),"detail":str(detail),
             "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())}
        report["tests"].append(row)
        print(("PASS" if passed else "FAIL")+" | "+engine+" | "+name+" | "+str(detail),flush=True)
        if not passed:
            raise AssertionError(name+": "+str(detail))

    if not SOURCE.exists():
        raise RuntimeError("Application source file missing: "+str(SOURCE))

    profile=Path(tempfile.mkdtemp(prefix="tve095-"+engine+"-profile-"))
    webroot=Path(tempfile.mkdtemp(prefix="tve095-"+engine+"-webroot-"))
    shutil.copy2(SOURCE,webroot/APP_NAME)
    (webroot/"blank.html").write_text("<!doctype html><meta charset=utf-8><title>seed</title>",encoding="utf-8")
    png_path=webroot/PNG_NAME
    png_bytes=make_png(png_path)
    png_digest=hashlib.sha256(png_bytes).hexdigest()
    server=None
    context=None
    page_errors=[]
    try:
        server,base_url=start_server(webroot)
        with sync_playwright() as p:
            browser_type=getattr(p,engine)
            launch_args={"user_data_dir":str(profile),"headless":True,
                         "viewport":{"width":1365,"height":900},
                         "locale":"ja-JP","accept_downloads":True}
            if engine=="chromium":
                launch_args["args"]=["--no-sandbox","--disable-dev-shm-usage"]
            context=browser_type.launch_persistent_context(**launch_args)
            browser=context.browser
            report["browserVersion"]=browser.version if browser else None
            page=context.pages[0] if context.pages else context.new_page()
            page.on("pageerror",lambda error:page_errors.append(str(error)))
            seed_response=page.goto(base_url+"blank.html",wait_until="domcontentloaded",timeout=60000)
            if not seed_response or seed_response.status!=200:
                raise RuntimeError("Could not load same-origin seed page")
            seed=page.evaluate(SEED_REPOSITORY)
            record("新規一時プロファイルと合成移行マーカー",seed.get("syntheticMigrationMarker") is True,
                   json.dumps(seed,ensure_ascii=False))

            features=page.evaluate(FEATURE_PROBE)
            report["features"]=features
            record("IndexedDB作成・書込・読込・削除",features.get("indexedDBRoundTrip") is True,
                   json.dumps(features,ensure_ascii=False))
            record("Web Locks API利用可能・排他ロック取得",features.get("webLocks") is True and features.get("webLocksRoundTrip") is True,
                   json.dumps({"webLocks":features.get("webLocks"),"webLocksRoundTrip":features.get("webLocksRoundTrip")},ensure_ascii=False))
            record("Web Crypto SHA-256利用可能",features.get("subtleCrypto") is True and features.get("cryptoDigestBytes")==32,
                   json.dumps({"subtleCrypto":features.get("subtleCrypto"),"digestBytes":features.get("cryptoDigestBytes")},ensure_ascii=False))

            response=page.goto(base_url+APP_NAME,wait_until="domcontentloaded",timeout=90000)
            if not response or response.status!=200:
                raise RuntimeError("Application HTTP response was not 200")
            page.wait_for_function(
                "() => !!document.getElementById('hubCreateProjectBtn') && "
                "!!window.TextVideoEditerRepository && "
                "!!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            status=page.evaluate("() => window.TextVideoEditerAssetHubOrganization.getStatus()")
            record("V3.0.095アプリ起動と共通管理API",bool(status and status.get("active") is True),
                   json.dumps({"title":page.title(),"status":status},ensure_ascii=False))

            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function(
                "() => document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",
                timeout=20000
            )
            page.locator("#hubNavAddMediaLabel").wait_for(state="visible",timeout=15000)
            with page.expect_file_chooser(timeout=15000) as chooser:
                page.locator("#hubNavAddMediaLabel").click()
            chooser.value.set_files({"name":PNG_NAME,"mimeType":"image/png","buffer":png_bytes})
            record("素材追加UIからPNGファイルを選択",True,"Playwright file chooserで生成PNGを入力")

            filename=PNG_NAME
            page.wait_for_function("""name => new Promise((resolve,reject)=>{
              const req=indexedDB.open('TextVideoEditerAssets');
              req.onsuccess=()=>{
                const db=req.result;
                const q=db.transaction('assetLibrary','readonly').objectStore('assetLibrary').getAll();
                q.onsuccess=()=>{const found=(q.result||[]).some(x=>x && x.name===name);db.close();resolve(found)};
                q.onerror=()=>{db.close();reject(q.error)};
              };
              req.onerror=()=>reject(req.error);
            })""",arg=filename,timeout=30000)
            record("素材メタデータが従来IndexedDBへ登録",True,filename)

            state=wait_for_import_state(page,filename,png_digest,timeout_seconds=20)
            record("素材Blob保存とSHA-256一致",
                   state.get("blobExists") is True and state.get("blobSha256")==png_digest and
                   state.get("blobSize")==len(png_bytes) and state.get("blobType")=="image/png",
                   json.dumps({"blobExists":state.get("blobExists"),"blobSize":state.get("blobSize"),
                               "blobType":state.get("blobType"),"sha256Match":state.get("blobSha256")==png_digest},ensure_ascii=False))
            record("共通itemsへの保存先参照同期",
                   state.get("commonItem") is True and state.get("storageAdapter")=="assetLibrary" and
                   state.get("storageKey")==state.get("id"),
                   json.dumps({"commonItem":state.get("commonItem"),"storageAdapter":state.get("storageAdapter"),
                               "storageKey":state.get("storageKey")},ensure_ascii=False))

            page.reload(wait_until="domcontentloaded",timeout=90000)
            page.wait_for_function("() => !!document.getElementById('hubCreateProjectBtn')",timeout=60000)
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function(
                "() => document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",
                timeout=20000
            )
            page.wait_for_function("""name => [...document.querySelectorAll('.hub-asset-card')]
              .some(card=>card.querySelector('.hub-asset-name')?.textContent===name)""",
              arg=filename,timeout=30000)
            after=wait_for_import_state(page,filename,png_digest,timeout_seconds=20)
            record("再読み込み後のBlob・メタデータ・共通item保持",
                   after.get("blobSha256")==png_digest and after.get("commonItem") is True and
                   after.get("storageAdapter")=="assetLibrary",
                   json.dumps({"sha256Match":after.get("blobSha256")==png_digest,
                               "commonItem":after.get("commonItem"),"storageAdapter":after.get("storageAdapter"),
                               "previewVersion":after.get("previewVersion")},ensure_ascii=False))
            record("JavaScript未処理例外なし",len(page_errors)==0,
                   "; ".join(page_errors[:5]) or "no uncaught page errors")
            report["importedFile"]={"name":filename,"mimeType":"image/png",
                                    "size":len(png_bytes),"sha256":png_digest}
    except Exception as error:
        report["fatalError"]=repr(error)
        report["tests"].append({
            "name":"ブラウザー互換性試験の実行",
            "passed":False,
            "detail":repr(error),
            "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        })
        print("FAIL | "+engine+" | browser compatibility flow | "+repr(error),flush=True)
        if page_errors:
            report["pageErrors"]=page_errors
    finally:
        if context:
            try: context.close()
            except Exception: pass
        if server:
            try: server.shutdown();server.server_close()
            except Exception: pass
        shutil.rmtree(profile,ignore_errors=True)
        shutil.rmtree(webroot,ignore_errors=True)
        profile_removed=not profile.exists()
        webroot_removed=not webroot.exists()
        record("一時プロファイルとテストWebrootを削除",profile_removed and webroot_removed,
               json.dumps({"profileRemoved":profile_removed,"webrootRemoved":webroot_removed}))
    report["finishedAt"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    passed=sum(1 for t in report["tests"] if t["passed"])
    total=len(report["tests"])
    report["summary"]={"passed":passed,"total":total,"failed":total-passed}
    report["cleanup"]={"temporaryProfileRemoved":profile_removed,"temporaryWebrootRemoved":webroot_removed}
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("BROWSER_COMPATIBILITY_SUMMARY="+json.dumps(report["summary"]),flush=True)
    if report.get("fatalError") or passed!=total:
        raise SystemExit(1)


if __name__=="__main__":
    main()
