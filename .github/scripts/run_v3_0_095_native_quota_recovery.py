from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
APP_NAME = "TextVideoEditer_Ver.3.0.095_NativeQuotaRecoveryTest.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)
REPORT_PATH = RESULTS / "V3.0.095_native_quota_recovery.json"

MIB = 1024 * 1024
TMPFS_SIZE_MIB = 320
FILL_RATIO = 0.52
BASELINE_KEY = "v3095-native-quota-baseline"

SEED_REPOSITORY = r"""async () => {
 const req=indexedDB.open('TextVideoEditerRepository',1);
 const db=await new Promise((resolve,reject)=>{
  req.onupgradeneeded=()=>{
   const d=req.result;
   if(!d.objectStoreNames.contains('items')){const s=d.createObjectStore('items',{keyPath:'itemId'});s.createIndex('byType','itemType',{unique:false});s.createIndex('byFolder','folderId',{unique:false});s.createIndex('byFavorite','isFavorite',{unique:false});s.createIndex('byUpdatedAt','updatedAt',{unique:false});s.createIndex('byLegacyId','legacyId',{unique:false});}
   if(!d.objectStoreNames.contains('folders')){const s=d.createObjectStore('folders',{keyPath:'id'});s.createIndex('byParent','parentId',{unique:false});}
   if(!d.objectStoreNames.contains('labels')){const s=d.createObjectStore('labels',{keyPath:'id'});s.createIndex('byName','name',{unique:false});}
   if(!d.objectStoreNames.contains('links')){const s=d.createObjectStore('links',{keyPath:'id'});s.createIndex('byProject','projectItemId',{unique:false});s.createIndex('byAsset','assetItemId',{unique:false});}
   if(!d.objectStoreNames.contains('migrationRuns')){const s=d.createObjectStore('migrationRuns',{keyPath:'id'});s.createIndex('byStartedAt','startedAt',{unique:false});}
  };
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('common DB open failed'));
  req.onblocked=()=>reject(new Error('common DB open blocked'));
 });
 const now=new Date().toISOString(),tx=db.transaction('migrationRuns','readwrite');
 tx.objectStore('migrationRuns').put({
  id:'native-quota-recovery-'+crypto.randomUUID(),
  kind:'metadata-migration',phase:'phase2',status:'completed',
  startedAt:now,completedAt:now,sourceFingerprint:'synthetic-native-quota-profile',
  note:'Synthetic marker in disposable profile only.'
 });
 await new Promise((resolve,reject)=>{
  tx.oncomplete=resolve;
  tx.onerror=()=>reject(tx.error||new Error('marker write failed'));
  tx.onabort=()=>reject(tx.error||new Error('marker write aborted'));
 });
 db.close();
 localStorage.setItem('textvideoediter.repository.initialized.v1','1');
 return {syntheticMigrationMarker:true};
}"""

SEED_BASELINE = r"""async args => {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('TextVideoEditerAssets',8);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('asset DB open failed'));
  req.onblocked=()=>reject(new Error('asset DB open blocked'));
 });
 const bytes=new Uint8Array(args.size);
 for(let offset=0;offset<bytes.length;offset+=65536){
  crypto.getRandomValues(bytes.subarray(offset,Math.min(offset+65536,bytes.length)));
 }
 const blob=new Blob([bytes],{type:'application/octet-stream'});
 const outcome=await new Promise((resolve,reject)=>{
  const tx=db.transaction('blobs','readwrite');
  tx.objectStore('blobs').put(blob,args.key);
  tx.oncomplete=()=>resolve({stored:true});
  tx.onerror=()=>reject(tx.error||new Error('baseline transaction error'));
  tx.onabort=()=>reject(tx.error||new Error('baseline transaction aborted'));
 });
 db.close();
 return {...outcome,size:blob.size};
}"""

NATIVE_QUOTA_PROBE = r"""async size => {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('TextVideoEditerAssets',8);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('asset DB open failed'));
 });
 const data=new Uint8Array(size);
 for(let offset=0;offset<data.length;offset+=65536) data.fill((offset/65536)%251+1,offset,Math.min(offset+65536,data.length));
 const blob=new Blob([data],{type:'application/octet-stream'});
 const outcome=await new Promise(resolve=>{
  const tx=db.transaction('blobs','readwrite');
  let requestSucceeded=false,requestErrorName='',requestErrorMessage='',transactionErrorName='',transactionErrorMessage='';
  let abortEventErrorName='',abortEventErrorMessage='';
  const req=tx.objectStore('blobs').put(blob,'v3095-native-quota-probe');
  req.onsuccess=()=>{requestSucceeded=true;};
  req.onerror=()=>{requestErrorName=req.error?.name||'';requestErrorMessage=req.error?.message||'';};
  tx.onerror=()=>{transactionErrorName=tx.error?.name||'';transactionErrorMessage=tx.error?.message||'';};
  tx.oncomplete=()=>resolve({completed:true,requestSucceeded,requestErrorName,requestErrorMessage,transactionErrorName,transactionErrorMessage,abortEventErrorName,abortEventErrorMessage});
  tx.onabort=event=>{
   const error=tx.error||event?.target?.error||null;
   transactionErrorName=error?.name||transactionErrorName;
   transactionErrorMessage=error?.message||transactionErrorMessage;
   abortEventErrorName=event?.target?.error?.name||'';
   abortEventErrorMessage=event?.target?.error?.message||'';
   resolve({completed:false,requestSucceeded,requestErrorName,requestErrorMessage,transactionErrorName,transactionErrorMessage,abortEventErrorName,abortEventErrorMessage});
  };
 });
 db.close();
 return outcome;
}"""

VERIFY_BEFORE_RECOVERY = r"""async args => {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('TextVideoEditerAssets',8);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('asset DB open failed'));
 });
 const result=await new Promise((resolve,reject)=>{
  const tx=db.transaction(['blobs','assetLibrary'],'readonly');
  const values={};
  const blobs=tx.objectStore('blobs');
  const keys=blobs.getAllKeys();
  const baseKey=blobs.getKey(args.key);
  const rows=tx.objectStore('assetLibrary').getAll();
  keys.onsuccess=()=>values.keys=keys.result||[];
  baseKey.onsuccess=()=>values.baselineKey=baseKey.result;
  rows.onsuccess=()=>values.rows=rows.result||[];
  tx.oncomplete=()=>resolve({
   keys:values.keys||[],
   baselineExists:values.baselineKey!==undefined,
   baselineSize:values.baselineKey!==undefined?args.size:0,
   importedRowCount:(values.rows||[]).filter(x=>String(x.name||'')==='native-quota-recovery.wav').length,
   probePersisted:(values.keys||[]).includes('v3095-native-quota-probe')
  });
  tx.onerror=()=>reject(tx.error||new Error('verification read error'));
  tx.onabort=()=>reject(tx.error||new Error('verification read aborted'));
 });
 db.close();
 return result;
}"""

VERIFY_BASELINE_ABSENT = r"""async key => {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('TextVideoEditerAssets',8);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('asset DB open failed'));
 });
 const result=await new Promise((resolve,reject)=>{
  const tx=db.transaction('blobs','readonly');
  const req=tx.objectStore('blobs').getKey(key);
  let exists=false;
  req.onsuccess=()=>{exists=req.result!==undefined;};
  tx.oncomplete=()=>resolve({baselineExists:exists});
  tx.onerror=()=>reject(tx.error||new Error('baseline verification read error'));
  tx.onabort=()=>reject(tx.error||new Error('baseline verification read aborted'));
 });
 db.close();
 return result;
}"""

DELETE_BASELINE = r"""async key => {
 const db=await new Promise((resolve,reject)=>{
  const req=indexedDB.open('TextVideoEditerAssets',8);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error('asset DB open failed'));
 });
 await new Promise((resolve,reject)=>{
  const tx=db.transaction('blobs','readwrite');
  tx.objectStore('blobs').delete(key);
  tx.oncomplete=resolve;
  tx.onerror=()=>reject(tx.error||new Error('baseline deletion transaction error'));
  tx.onabort=()=>reject(tx.error||new Error('baseline deletion aborted'));
 });
 db.close();
 return {deleted:true};
}"""

READ_IMPORTED = r"""async filename => {
 const open=(name,version)=>new Promise((resolve,reject)=>{
  const req=version?indexedDB.open(name,version):indexedDB.open(name);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error(name+' open failed'));
 });
 const legacy=await open('TextVideoEditerAssets',8);
 const row=await new Promise((resolve,reject)=>{
  const tx=legacy.transaction('assetLibrary','readonly');
  const req=tx.objectStore('assetLibrary').getAll();
  req.onsuccess=()=>resolve((req.result||[]).find(x=>String(x.name||'')===filename)||null);
  req.onerror=()=>reject(req.error||new Error('asset metadata read failed'));
 });
 if(!row){legacy.close();return {found:false};}
 const blob=await new Promise((resolve,reject)=>{
  const tx=legacy.transaction('blobs','readonly');
  const req=tx.objectStore('blobs').get(row.id);
  req.onsuccess=()=>resolve(req.result||null);
  req.onerror=()=>reject(req.error||new Error('Blob read failed'));
 });
 legacy.close();
 let commonItem=null;
 try{
  const common=await open('TextVideoEditerRepository');
  commonItem=await new Promise((resolve,reject)=>{
   const tx=common.transaction('items','readonly');
   const req=tx.objectStore('items').get('asset:'+encodeURIComponent(String(row.id)));
   req.onsuccess=()=>resolve(req.result||null);
   req.onerror=()=>reject(req.error||new Error('common item read failed'));
  });
  common.close();
 }catch(error){commonItem={readError:String(error)};}
 const digest=blob?await crypto.subtle.digest('SHA-256',await blob.arrayBuffer()):null;
 const sha256=digest?Array.from(new Uint8Array(digest)).map(x=>x.toString(16).padStart(2,'0')).join(''):null;
 return {
  found:true,id:row.id,name:row.name,type:row.type,
  size:row.metadata?.size??row.size??null,
  mimeType:row.metadata?.mimeType??row.mimeType??'',
  blobExists:!!blob,blobSize:blob?.size||0,blobSha256:sha256,
  commonItem:commonItem?{
   itemId:commonItem.itemId,
   storageAdapter:commonItem.storageRef?.adapter||commonItem.storageAdapter||'',
   storageKey:commonItem.storageRef?.key||commonItem.storageKey||''
  }:null
 };
}"""

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

def start_server(webroot):
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(webroot), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, "http://127.0.0.1:" + str(server.server_port) + "/"

def make_wav(path, data_bytes):
    data_bytes = int(data_bytes)
    total_bytes = data_bytes + 44
    sample_rate = 8000
    channels = 1
    bits_per_sample = 16
    byte_rate = sample_rate * channels * bits_per_sample // 8
    block_align = channels * bits_per_sample // 8
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", total_bytes - 8, b"WAVE", b"fmt ", 16, 1,
        channels, sample_rate, byte_rate, block_align, bits_per_sample,
        b"data", data_bytes
    )
    with path.open("wb") as f:
        f.write(header)
        chunk = bytes((i * 37 + 11) % 256 for i in range(65536))
        left = data_bytes
        while left:
            part = chunk[:min(len(chunk), left)]
            f.write(part)
            left -= len(part)
    return path

def record(report, name, passed, detail=""):
    row = {
        "name": name,
        "passed": bool(passed),
        "detail": str(detail),
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }
    report["tests"].append(row)
    print(("PASS" if passed else "FAIL") + " | " + name + " | " + str(detail), flush=True)
    return bool(passed)

def require(report, name, passed, detail=""):
    if not record(report, name, passed, detail):
        raise AssertionError(name + ": " + str(detail))

def get_quota(cdp, origin):
    return cdp.send("Storage.getUsageAndQuota", {"origin": origin})

def main():
    report = {
        "version": "3.0.095",
        "kind": "chromium-origin-quota-enforcement-and-recovery",
        "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tests": [],
        "tmpfsSizeBytes": TMPFS_SIZE_MIB * MIB,
        "notes": [
            "A fresh temporary Chromium persistent profile is placed on a size-bounded tmpfs inside the disposable GitHub Actions runner.",
            "No CDP quota override is used; origin quota is measured from the browser's actual storage quota manager.",
            "Synthetic IndexedDB Blobs are used to exceed the quota reported for the tmpfs-backed profile volume.",
            "A native IndexedDB write probe must produce QuotaExceededError before the app import scenario is accepted.",
            "The app is driven through its normal material-library file input using one synthetic WAV fixture sized from the measured quota.",
            "Recovery deletes only a synthetic baseline Blob in the disposable profile; the same file is then re-imported without changing the volume limit.",
            "No existing browser profile, production database, user data, or application HTML is modified."
        ]
    }
    mount_root = Path(tempfile.mkdtemp(prefix="tve095-native-quota-tmpfs-"))
    profile = mount_root / "profile"
    webroot = Path(tempfile.mkdtemp(prefix="tve095-native-quota-webroot-"))
    fixtures = Path(tempfile.mkdtemp(prefix="tve095-native-quota-fixtures-"))
    context = None
    cdp = None
    server = None
    page_errors = []
    tmpfs_mounted = False
    fixture = None
    try:
        if not SOURCE.exists():
            raise RuntimeError("V3.0.095 application HTML is missing")
        mount_options = f"size={TMPFS_SIZE_MIB}m,uid={os.getuid()},gid={os.getgid()},mode=700"
        mounted = subprocess.run(
            ["sudo", "mount", "-t", "tmpfs", "-o", mount_options, "tmpfs", str(mount_root)],
            capture_output=True, text=True, check=False
        )
        if mounted.returncode != 0:
            raise RuntimeError("Could not mount bounded tmpfs: " + mounted.stderr.strip())
        tmpfs_mounted = True
        profile.mkdir()
        stat = os.statvfs(profile)
        tmpfs_capacity = stat.f_frsize * stat.f_blocks
        tmpfs_free = stat.f_frsize * stat.f_bavail
        report["tmpfs"] = {"capacityBytes": tmpfs_capacity, "freeBytes": tmpfs_free, "path": str(mount_root)}
        require(
            report,
            "Chromium専用プロファイルを320 MiBのtmpfsへ隔離",
            tmpfs_capacity <= TMPFS_SIZE_MIB * MIB + MIB and tmpfs_capacity >= (TMPFS_SIZE_MIB - 2) * MIB,
            json.dumps(report["tmpfs"], ensure_ascii=False)
        )
        shutil.copy2(SOURCE, webroot / APP_NAME)
        (webroot / "blank.html").write_text(
            "<!doctype html><meta charset='utf-8'><title>quota test bootstrap</title>",
            encoding="utf-8"
        )
        server, base_url = start_server(webroot)

        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile),
                headless=True,
                viewport={"width": 1365, "height": 900},
                locale="ja-JP",
                args=["--no-sandbox", "--disable-dev-shm-usage"]
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            response = page.goto(base_url + "blank.html", wait_until="domcontentloaded", timeout=60000)
            require(report, "隔離originのbootstrapをHTTP 200で起動", bool(response and response.status == 200), str(response.status if response else "no response"))
            seed = page.evaluate(SEED_REPOSITORY)
            require(report, "合成migration markerを一時Repository DBだけに作成", seed.get("syntheticMigrationMarker") is True, json.dumps(seed, ensure_ascii=False))

            origin = base_url.rstrip("/")
            report["origin"] = origin
            cdp = context.new_cdp_session(page)
            app_response = page.goto(base_url + APP_NAME, wait_until="domcontentloaded", timeout=90000)
            require(report, "V3.0.095アプリをHTTP 200で起動", bool(app_response and app_response.status == 200), str(app_response.status if app_response else "no response"))
            page.wait_for_function(
                "() => !!document.getElementById('hubCreateProjectBtn') && !!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            status = page.evaluate("() => window.TextVideoEditerAssetHubOrganization.getStatus()")
            require(report, "共通リポジトリAPIがactive", bool(status and status.get("active") is True), json.dumps(status, ensure_ascii=False))

            quota = get_quota(cdp, origin)
            report["originQuotaBeforeFill"] = quota
            reported_quota = int(quota.get("quota", 0))
            initial_usage = int(quota.get("usage", 0))
            require(
                report,
                "tmpfs上のorigin quotaが実容量に基づいて報告される",
                64 * MIB <= reported_quota <= TMPFS_SIZE_MIB * MIB and initial_usage < reported_quota,
                json.dumps(quota, ensure_ascii=False)
            )
            available = reported_quota - initial_usage
            baseline_bytes = (int(available * FILL_RATIO) // MIB) * MIB
            import_bytes = baseline_bytes
            report["quotaBytes"] = reported_quota
            report["initialUsageBytes"] = initial_usage
            report["baselineBytes"] = baseline_bytes
            report["importBytes"] = import_bytes
            require(
                report,
                "基準Blobと再取込ファイルをそれぞれquotaの52%以内に設定",
                baseline_bytes >= 32 * MIB and import_bytes >= 32 * MIB and
                baseline_bytes < available and import_bytes < available,
                json.dumps({"quota": reported_quota, "usage": initial_usage, "baseline": baseline_bytes, "import": import_bytes}, ensure_ascii=False)
            )
            fixture = make_wav(fixtures / "native-quota-recovery.wav", import_bytes)
            fixture_sha = hashlib.sha256(fixture.read_bytes()).hexdigest()
            report["fixture"] = {"name": fixture.name, "size": fixture.stat().st_size, "sha256": fixture_sha}

            baseline = page.evaluate(SEED_BASELINE, {"key": BASELINE_KEY, "size": baseline_bytes})
            require(report, "quotaの52%相当の合成baseline Blobを容量内に保存", baseline.get("stored") is True and baseline.get("size") == baseline_bytes, json.dumps(baseline, ensure_ascii=False))
            quota_with_baseline = get_quota(cdp, origin)
            report["quotaWithBaseline"] = quota_with_baseline
            require(
                report,
                "baseline保存後のorigin使用量が制限未満",
                baseline_bytes <= quota_with_baseline.get("usage", 0) < reported_quota,
                json.dumps(quota_with_baseline, ensure_ascii=False)
            )

            probe = page.evaluate(NATIVE_QUOTA_PROBE, import_bytes)
            report["nativeQuotaProbe"] = probe
            probe_error = probe.get("requestErrorName") == "QuotaExceededError" or probe.get("transactionErrorName") == "QuotaExceededError"
            require(
                report,
                "IndexedDB本来の容量制限でQuotaExceededErrorを確認（put差替えなし）",
                probe.get("completed") is False and probe_error,
                json.dumps(probe, ensure_ascii=False)
            )

            page.evaluate("""() => {
              window.__tve095NativeQuotaToastMessages = [];
              const toast = document.getElementById('toast');
              if (toast) {
                const observer = new MutationObserver(() => {
                  const value = toast.textContent || '';
                  if (value) window.__tve095NativeQuotaToastMessages.push(value);
                });
                observer.observe(toast, {childList:true,characterData:true,subtree:true});
                window.__tve095NativeQuotaToastObserver = observer;
              }
            }""")
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function("() => document.getElementById('hubViewsTrack')?.dataset.activeView === 'library'", timeout=20000)
            page.locator("#hubLibraryInput").set_input_files(str(fixture))
            page.wait_for_function(
                "() => (window.__tve095NativeQuotaToastMessages || []).some(x => x.includes('保存容量'))",
                timeout=60000
            )
            page.wait_for_function(
                "() => document.getElementById('toast')?.textContent.includes('スキップ')",
                timeout=30000
            )
            messages = page.evaluate("() => window.__tve095NativeQuotaToastMessages || []")
            report["failureToastMessages"] = messages
            require(
                report,
                "素材追加UIでブラウザー容量不足の通知を表示",
                any("素材を保存できませんでした" in value and "保存容量" in value for value in messages),
                json.dumps(messages, ensure_ascii=False)
            )

            before_recovery = page.evaluate(VERIFY_BEFORE_RECOVERY, {"key": BASELINE_KEY, "size": baseline_bytes})
            report["beforeRecovery"] = before_recovery
            require(
                report,
                "失敗時はbaseline Blobを保持し、失敗ファイルとprobeを保存しない",
                before_recovery.get("baselineExists") is True and
                before_recovery.get("baselineSize") == baseline_bytes and
                before_recovery.get("importedRowCount") == 0 and
                before_recovery.get("probePersisted") is False and
                before_recovery.get("keys") == [BASELINE_KEY],
                json.dumps(before_recovery, ensure_ascii=False)
            )

            usage_before_delete = get_quota(cdp, origin)
            page.evaluate(DELETE_BASELINE, BASELINE_KEY)
            baseline_after_delete = page.evaluate(VERIFY_BASELINE_ABSENT, BASELINE_KEY)
            report["baselineAfterDelete"] = baseline_after_delete
            require(
                report,
                "合成baseline BlobのIndexedDBキーを削除",
                baseline_after_delete.get("baselineExists") is False,
                json.dumps(baseline_after_delete, ensure_ascii=False)
            )
            quota_after_delete = get_quota(cdp, origin)
            report["quotaAfterBaselineDelete"] = {
                "before": usage_before_delete,
                "after": quota_after_delete,
                "usageDeltaBytes": int(quota_after_delete.get("usage", 0)) - int(usage_before_delete.get("usage", 0))
            }
            require(
                report,
                "回復操作後もorigin quota自体は変わっていない",
                int(quota_after_delete.get("quota", 0)) == reported_quota,
                json.dumps(quota_after_delete, ensure_ascii=False)
            )

            page.locator("#hubLibraryInput").set_input_files(str(fixture))
            deadline = time.time() + 60
            imported = {"found": False}
            while time.time() < deadline:
                imported = page.evaluate(READ_IMPORTED, fixture.name)
                if imported.get("found") and imported.get("blobExists") and imported.get("commonItem"):
                    break
                page.wait_for_timeout(500)
            report["recoveredImport"] = imported
            require(
                report,
                "容量解放後に同じファイルを素材追加UIから再取込",
                imported.get("found") is True and imported.get("blobExists") is True and imported.get("blobSize") == fixture.stat().st_size,
                json.dumps(imported, ensure_ascii=False)
            )
            require(
                report,
                "再取込BlobのSHA-256が元WAVと一致",
                imported.get("blobSha256") == fixture_sha,
                json.dumps({"expected": fixture_sha, "actual": imported.get("blobSha256")}, ensure_ascii=False)
            )
            require(
                report,
                "再取込の素材メタデータと共通items参照が一致",
                imported.get("type") == "audio" and
                imported.get("size") == fixture.stat().st_size and
                imported.get("commonItem", {}).get("storageAdapter") == "assetLibrary" and
                imported.get("commonItem", {}).get("storageKey") == imported.get("id"),
                json.dumps(imported, ensure_ascii=False)
            )
            final_quota = get_quota(cdp, origin)
            report["quotaAfterRecovery"] = final_quota
            require(
                report,
                "再取込後も実測origin quota内で保存",
                int(final_quota.get("quota", 0)) == reported_quota and
                final_quota.get("usage", reported_quota + 1) < reported_quota,
                json.dumps(final_quota, ensure_ascii=False)
            )

            page.reload(wait_until="domcontentloaded", timeout=90000)
            page.wait_for_function(
                "() => !!document.getElementById('hubCreateProjectBtn') && !!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function("() => document.getElementById('hubViewsTrack')?.dataset.activeView === 'library'", timeout=20000)
            page.wait_for_function(
                "name => [...document.querySelectorAll('.hub-asset-card .hub-asset-name')].some(el => el.textContent === name)",
                arg=fixture.name,
                timeout=45000
            )
            after_reload = page.evaluate(READ_IMPORTED, fixture.name)
            require(
                report,
                "再読み込み後も素材カード・Blob・共通参照を保持",
                after_reload.get("found") is True and
                after_reload.get("blobSha256") == fixture_sha and
                after_reload.get("commonItem", {}).get("storageKey") == after_reload.get("id"),
                json.dumps(after_reload, ensure_ascii=False)
            )
            require(report, "未処理JavaScript例外なし", len(page_errors) == 0, "; ".join(page_errors) or "no page errors")
    except Exception as error:
        report["fatalError"] = repr(error)
        report["pageErrors"] = page_errors
        print("FATAL | " + repr(error), flush=True)
    finally:
        if context:
            try:
                context.close()
            except Exception:
                pass
        if server:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        shutil.rmtree(webroot, ignore_errors=True)
        shutil.rmtree(fixtures, ignore_errors=True)
        unmount_error = ""
        if tmpfs_mounted:
            unmount = subprocess.run(["sudo", "umount", str(mount_root)], capture_output=True, text=True, check=False)
            if unmount.returncode != 0:
                unmount_error = unmount.stderr.strip() or unmount.stdout.strip() or "umount failed"
                report["tmpfsUnmountError"] = unmount_error
            else:
                tmpfs_mounted = False
        if not tmpfs_mounted:
            try:
                mount_root.rmdir()
            except OSError:
                pass
        report["cleanup"] = {
            "temporaryProfileRemoved": not profile.exists(),
            "temporaryWebrootRemoved": not webroot.exists(),
            "syntheticFixturesRemoved": not fixtures.exists(),
            "boundedTmpfsUnmounted": not tmpfs_mounted and not mount_root.exists()
        }

    report["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    passed = sum(1 for item in report["tests"] if item["passed"])
    total = len(report["tests"])
    report["summary"] = {"passed": passed, "total": total, "failed": total - passed}
    cleanup_ok = all(report["cleanup"].values())
    report["temporaryDataRemoved"] = cleanup_ok
    record(report, "一時プロファイル・Webroot・合成WAVを削除", cleanup_ok, json.dumps(report["cleanup"], ensure_ascii=False))
    passed = sum(1 for item in report["tests"] if item["passed"])
    total = len(report["tests"])
    report["summary"] = {"passed": passed, "total": total, "failed": total - passed}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("NATIVE_QUOTA_RECOVERY_SUMMARY=" + json.dumps(report["summary"], ensure_ascii=False), flush=True)
    if report.get("fatalError") or passed != total or not cleanup_ok:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
