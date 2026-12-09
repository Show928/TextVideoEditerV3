from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import hashlib, json, os, shutil, struct, subprocess, tempfile, threading, time, zlib
import imageio_ffmpeg

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
WEBROOT = Path(tempfile.mkdtemp(prefix="tve095-import-webroot-"))
APP = "TextVideoEditer_Ver.3.0.095_ImportE2ETest.html"
FIXTURES = WEBROOT / "fixtures"
FIXTURES.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "test-results"
OUT.mkdir(exist_ok=True)
REPORT_PATH = OUT / "V3.0.095_normal_import_acceptance.json"
REPORT = {
    "version": "3.0.095",
    "kind": "normal-media-import-preview-persistence-e2e",
    "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "browser": None,
    "tests": [],
    "notes": [
        "A fresh temporary Chromium persistent profile is used.",
        "A synthetic completed migration marker is seeded only inside that disposable profile to validate the migrated metadata path.",
        "PNG and WebM fixtures are generated in the job and selected through the application's real file input via Playwright's file chooser API.",
        "The normal import handler, Blob persistence, assetLibrary metadata, asynchronous preview generation, video thumbnail persistence, common repository metadata, and reload display are checked.",
        "No pre-existing browser profile, production database, or user data is used."
    ]
}

def record(name, ok, detail=""):
    REPORT["tests"].append({"name":name,"passed":bool(ok),"detail":str(detail),
                            "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
    print(("PASS" if ok else "FAIL") + " | " + name + " | " + str(detail), flush=True)

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args): pass

def start_server():
    os.chdir(WEBROOT)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,"http://127.0.0.1:"+str(server.server_port)+"/"+APP

def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)

def make_png(path,w=64,h=48):
    scan=[]
    for y in range(h):
        row=bytearray([0])
        for x in range(w): row.extend(((x*3)%256,(y*5)%256,((x+y)*2)%256,255))
        scan.append(bytes(row))
    data=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(scan),9))+chunk(b"IEND",b"")
    path.write_bytes(data)
    return data

def make_webm(path):
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y","-f","lavfi","-i","testsrc=size=320x180:rate=15",
         "-t","2.0","-an","-c:v","libvpx","-deadline","realtime","-cpu-used","8","-b:v","250k",
         "-pix_fmt","yuv420p","-metadata","title=TextVideoEditer import acceptance fixture",str(path)]
    result=subprocess.run(cmd,capture_output=True,text=True)
    if result.returncode: raise RuntimeError("ffmpeg failed: "+result.stderr[-1200:])
    data=path.read_bytes()
    if len(data)<1000: raise RuntimeError("WebM fixture unexpectedly small")
    return data

def wait_app(page,url):
    response=page.goto(url,wait_until="domcontentloaded",timeout=90000)
    if not response or response.status!=200: raise RuntimeError("Application HTTP response was not 200")
    page.wait_for_function("() => !!document.getElementById('hubCreateProjectBtn') && !!window.TextVideoEditerAssetHubOrganization",timeout=60000)
    page.wait_for_timeout(400)

SEED = """async () => {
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
  req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);req.onblocked=()=>reject(new Error('common DB blocked'));
 });
 const now=new Date().toISOString(),tx=db.transaction('migrationRuns','readwrite');
 tx.objectStore('migrationRuns').put({id:'acceptance-phase2-'+crypto.randomUUID(),kind:'metadata-migration',phase:'phase2',status:'completed',startedAt:now,completedAt:now,sourceFingerprint:'synthetic-import-e2e-profile',note:'Synthetic marker only in disposable test profile.'});
 await new Promise((resolve,reject)=>{tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error)});
 db.close();localStorage.setItem('textvideoediter.repository.initialized.v1','1');
 return {syntheticMarker:true};
}"""

READ_STATE = """async names => {
 const open=(name,version)=>new Promise((resolve,reject)=>{const r=version?indexedDB.open(name,version):indexedDB.open(name);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(new Error(name+' blocked'))});
 const one=(dbName,version,store,key)=>new Promise(async (resolve,reject)=>{
  let db;try{db=await open(dbName,version)}catch(e){reject(e);return}
  let tx;try{tx=db.transaction(store,'readonly')}catch(e){db.close();reject(e);return}
  const done=new Promise((res,rej)=>{tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error)});
  let req;try{req=tx.objectStore(store).get(key)}catch(e){db.close();reject(e);return}
  req.onsuccess=async()=>{const value=req.result;try{await done;db.close();resolve(value)}catch(e){db.close();reject(e)}};
  req.onerror=()=>{db.close();reject(req.error)};
 });
 const all=async (dbName,version,store)=>new Promise(async (resolve,reject)=>{
  let db;try{db=await open(dbName,version)}catch(e){reject(e);return}
  const tx=db.transaction(store,'readonly'),done=new Promise((res,rej)=>{tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error)});
  const req=tx.objectStore(store).getAll();req.onsuccess=async()=>{try{await done;db.close();resolve(req.result||[])}catch(e){db.close();reject(e)}};
  req.onerror=()=>{db.close();reject(req.error)};
 });
 const rows=await all('TextVideoEditerAssets',8,'assetLibrary'),out={assets:{}};
 const digest=async blob=>{if(!(blob instanceof Blob))return '';const raw=await blob.arrayBuffer(),sum=new Uint8Array(await crypto.subtle.digest('SHA-256',raw));return Array.from(sum).map(x=>x.toString(16).padStart(2,'0')).join('')};
 for(const name of names){
  const row=rows.find(x=>String(x.name)===name);
  if(!row){out.assets[name]={found:false};continue}
  const blob=await one('TextVideoEditerAssets',8,'blobs',row.id);
  const thumb=row.type==='video'?await one('TextVideoEditerAssets',8,'blobs','__tved_asset_preview__:'+row.id):null;
  const item=await one('TextVideoEditerRepository',1,'items','asset:'+encodeURIComponent(String(row.id)));
  out.assets[name]={found:true,id:String(row.id),type:row.type,mimeType:row.mimeType,size:Number(row.size)||0,
   duration:Number(row.duration)||0,width:Number(row.width)||0,height:Number(row.height)||0,previewVersion:Number(row.previewVersion)||0,
   previewError:String(row.previewError||''),blobExists:blob instanceof Blob,blobSize:blob instanceof Blob?blob.size:0,
   blobType:blob instanceof Blob?blob.type:'',blobDigest:await digest(blob),
   thumbnailExists:thumb instanceof Blob,thumbnailSize:thumb instanceof Blob?thumb.size:0,
   thumbnailType:thumb instanceof Blob?thumb.type:'',thumbnailDigest:await digest(thumb),
   commonItem:item?{itemId:item.itemId,legacyId:String(item.legacyId||''),itemType:item.itemType,displayName:item.displayName,
    sizeBytes:Number(item.sizeBytes)||0,storageAdapter:item.storageRef&&item.storageRef.adapter,storageKey:item.storageRef&&item.storageRef.key,
    previewVersion:Number(item.metadata&&item.metadata.previewVersion)||0}:null};
 }
 return out;
}"""

def wait_for_preview_state(page, filenames, timeout_seconds=60):
    deadline = time.time() + timeout_seconds
    latest = None
    while time.time() < deadline:
        latest = page.evaluate(READ_STATE, filenames)
        image = latest["assets"].get(filenames[0], {})
        video = latest["assets"].get(filenames[1], {})
        thumb_ready = (
            video.get("thumbnailExists") and
            video.get("thumbnailSize", 0) > 0 and
            video.get("thumbnailType") == "image/jpeg"
        )
        if (
            image.get("previewVersion", 0) >= 2 and
            image.get("width") == 64 and image.get("height") == 48 and
            video.get("previewVersion", 0) >= 2 and
            video.get("duration", 0) > 0 and
            video.get("width") == 320 and video.get("height") == 180 and
            not video.get("previewError") and thumb_ready
        ):
            return latest
        page.wait_for_timeout(500)
    raise TimeoutError("Media preview queue did not finish before timeout: " +
                       json.dumps(latest, ensure_ascii=False))

def main():
    if not SOURCE.exists(): raise RuntimeError("V3.0.095 app source is missing")
    shutil.copy2(SOURCE,WEBROOT/APP)
    (WEBROOT/"blank.html").write_text("<!doctype html><meta charset=utf-8><title>bootstrap</title>",encoding="utf-8")
    png=FIXTURES/"acceptance-image-64x48.png";webm=FIXTURES/"acceptance-video-320x180.webm"
    png_bytes=make_png(png);webm_bytes=make_webm(webm)
    paths=[png,webm];names=[p.name for p in paths]
    digests={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    profile=Path(tempfile.mkdtemp(prefix="tve095-normal-import-profile-"))
    context=None;server=None;page_errors=[]
    try:
        server,url=start_server()
        with sync_playwright() as p:
            REPORT["browser"]=p.chromium.name
            context=p.chromium.launch_persistent_context(user_data_dir=str(profile),headless=True,viewport={"width":1365,"height":900},accept_downloads=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            page=context.pages[0] if context.pages else context.new_page()
            page.on("pageerror",lambda e:page_errors.append(str(e)))
            page.goto(url.replace(APP,"blank.html"),wait_until="domcontentloaded",timeout=30000)
            seed=page.evaluate(SEED)
            record("一時プロファイルに合成済み移行マーカーを作成",seed.get("syntheticMarker") is True,json.dumps(seed,ensure_ascii=False))
            wait_app(page,url)
            status=page.evaluate("() => window.TextVideoEditerAssetHubOrganization.getStatus()")
            record("共通管理の移行済みテスト状態を認識",status.get("active") is True,json.dumps({"active":status.get("active")},ensure_ascii=False))
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function("() => document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",timeout=20000)
            with page.expect_file_chooser(timeout=10000) as chooser_info:
                page.locator("#hubNavAddMediaLabel").click()
            chooser_info.value.set_files([str(p) for p in paths])
            record("素材追加UIのファイル選択を実行",True,"可視の素材追加ラベルから実ファイル入力へPNGとWebMを選択")
            page.wait_for_function("""names=>new Promise(resolve=>{
              const r=indexedDB.open('TextVideoEditerAssets',8);
              r.onsuccess=()=>{const db=r.result,tx=db.transaction('assetLibrary','readonly'),q=tx.objectStore('assetLibrary').getAll();
               q.onsuccess=()=>{const rows=q.result||[],ok=names.every(n=>rows.some(x=>x.name===n));db.close();resolve(ok)};
               q.onerror=()=>{db.close();resolve(false)}};
              r.onerror=()=>resolve(false);
            })""",arg=names,timeout=30000)
            page.wait_for_function("() => document.getElementById('toast')?.textContent.includes('2件を追加しました')",timeout=30000)
            record("通常インポート処理が2件の追加完了を通知",True,"スキップなしでPNG・WebMを追加")
            # Poll the app's asynchronous preview queue until image metadata, video
            # metadata, and the persisted JPEG thumbnail are all complete.
            state=wait_for_preview_state(page,names,timeout_seconds=60)
            image=state["assets"].get(names[0],{});video=state["assets"].get(names[1],{})
            blob_ok=all(state["assets"].get(n,{}).get("blobExists") and state["assets"].get(n,{}).get("blobDigest")==digests[n] and state["assets"].get(n,{}).get("blobSize")>0 for n in names)
            record("元ファイルと保存BlobのSHA-256一致",blob_ok,json.dumps({n:{"size":state["assets"].get(n,{}).get("blobSize"),"sha256Match":state["assets"].get(n,{}).get("blobDigest")==digests[n]} for n in names},ensure_ascii=False))
            metadata_ok=image.get("found") and image.get("type")=="image" and image.get("mimeType")=="image/png" and image.get("size")==len(png_bytes) and video.get("found") and video.get("type")=="video" and video.get("mimeType")=="video/webm" and video.get("size")==len(webm_bytes)
            record("assetLibraryへの素材メタデータ登録",metadata_ok,json.dumps({"image":{"type":image.get("type"),"mime":image.get("mimeType"),"size":image.get("size")},"video":{"type":video.get("type"),"mime":video.get("mimeType"),"size":video.get("size")}},ensure_ascii=False))
            image_preview=image.get("previewVersion",0)>=2 and image.get("width")==64 and image.get("height")==48 and not image.get("previewError")
            video_preview=video.get("previewVersion",0)>=2 and video.get("duration",0)>0 and video.get("width")==320 and video.get("height")==180 and not video.get("previewError")
            record("画像プレビューの寸法メタデータ生成",image_preview,json.dumps({"previewVersion":image.get("previewVersion"),"width":image.get("width"),"height":image.get("height"),"error":image.get("previewError")},ensure_ascii=False))
            record("動画プレビューの再生時間・寸法メタデータ生成",video_preview,json.dumps({"previewVersion":video.get("previewVersion"),"duration":video.get("duration"),"width":video.get("width"),"height":video.get("height"),"error":video.get("previewError")},ensure_ascii=False))
            thumb_ok=video.get("thumbnailExists") and video.get("thumbnailSize",0)>0 and video.get("thumbnailType")=="image/jpeg"
            record("動画サムネイルBlobの生成・IndexedDB保存",thumb_ok,json.dumps({"exists":video.get("thumbnailExists"),"size":video.get("thumbnailSize"),"type":video.get("thumbnailType")},ensure_ascii=False))
            common_ok=all(x.get("commonItem") and x["commonItem"].get("storageAdapter")=="assetLibrary" and x["commonItem"].get("storageKey")==x.get("id") and x["commonItem"].get("displayName") for x in [image,video])
            record("移行済み経路で共通itemsへ素材メタデータを同期",common_ok,json.dumps({"image":image.get("commonItem"),"video":video.get("commonItem")},ensure_ascii=False))
            page.wait_for_function("""names=>names.every(name=>{
              const card=[...document.querySelectorAll('.hub-asset-card')].find(n=>n.querySelector('.hub-asset-name')?.textContent===name);
              const img=card?.querySelector('.hub-asset-thumb img');return !!img&&img.complete&&img.naturalWidth>0;
            })""",arg=names,timeout=30000)
            record("素材ライブラリ一覧に画像・動画プレビューを表示",True,"両カードのプレビュー画像をDOM上で読み込み")
            page.reload(wait_until="domcontentloaded",timeout=90000)
            page.wait_for_function("() => !!document.getElementById('hubCreateProjectBtn') && !!window.TextVideoEditerAssetHubOrganization",timeout=60000)
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function("() => document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",timeout=20000)
            page.wait_for_function("""names=>names.every(name=>[...document.querySelectorAll('.hub-asset-card')].some(n=>n.querySelector('.hub-asset-name')?.textContent===name))""",arg=names,timeout=30000)
            after=page.evaluate(READ_STATE,names)
            reload_ok=all(after["assets"].get(n,{}).get("blobDigest")==digests[n] and after["assets"].get(n,{}).get("previewVersion",0)>=2 and after["assets"].get(n,{}).get("commonItem") is not None for n in names)
            record("再読み込み後にBlob・メタデータ・共通itemsを保持",reload_ok,json.dumps({n:{"blobSha256Match":after["assets"].get(n,{}).get("blobDigest")==digests[n],"previewVersion":after["assets"].get(n,{}).get("previewVersion"),"commonItem":bool(after["assets"].get(n,{}).get("commonItem"))} for n in names},ensure_ascii=False))
            page.wait_for_function("""names=>names.every(name=>{
              const card=[...document.querySelectorAll('.hub-asset-card')].find(n=>n.querySelector('.hub-asset-name')?.textContent===name);
              const img=card?.querySelector('.hub-asset-thumb img');return !!img&&img.complete&&img.naturalWidth>0;
            })""",arg=names,timeout=30000)
            record("再読み込み後に素材カードのプレビューを再表示",True,"保存済みBlobと動画サムネイルから2件を復元")
            record("未処理JavaScript例外なし",len(page_errors)==0,"; ".join(page_errors[:5]) or "no uncaught page errors")
            REPORT["importedFiles"]=[{"name":n,"size":len(png_bytes) if n==names[0] else len(webm_bytes),"sha256":digests[n],"type":state["assets"].get(n,{}).get("type")} for n in names]
            REPORT["databaseNamesInTemporaryProfile"]=page.evaluate("async () => (await indexedDB.databases()).map(x=>x.name)")
    except Exception as error:
        REPORT["fatalError"]=repr(error)
        print("FATAL | "+repr(error),flush=True)
    finally:
        if context:
            try: context.close()
            except Exception: pass
        if server:
            try: server.shutdown();server.server_close()
            except Exception: pass
        shutil.rmtree(profile,ignore_errors=True)
        shutil.rmtree(WEBROOT,ignore_errors=True)
        REPORT["temporaryProfileRemoved"]=not profile.exists()
        REPORT["temporaryWebrootRemoved"]=not WEBROOT.exists()
    record("一時ChromiumプロファイルとテストWebrootを削除",
           REPORT["temporaryProfileRemoved"] and REPORT["temporaryWebrootRemoved"],
           json.dumps({"profileRemoved":REPORT["temporaryProfileRemoved"],"webrootRemoved":REPORT["temporaryWebrootRemoved"]}))
    REPORT["finishedAt"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    passed=sum(1 for t in REPORT["tests"] if t["passed"])
    total=len(REPORT["tests"])
    REPORT["summary"]={"passed":passed,"total":total,"failed":total-passed}
    REPORT["cleanup"]={"temporaryProfileRemoved":REPORT["temporaryProfileRemoved"],"temporaryWebrootRemoved":REPORT["temporaryWebrootRemoved"]}
    REPORT_PATH.write_text(json.dumps(REPORT,ensure_ascii=False,indent=2),encoding="utf-8")
    print("NORMAL_IMPORT_ACCEPTANCE_SUMMARY="+json.dumps(REPORT["summary"]),flush=True)
    if REPORT.get("fatalError") or total==0 or passed!=total or not REPORT["temporaryProfileRemoved"] or not REPORT["temporaryWebrootRemoved"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
