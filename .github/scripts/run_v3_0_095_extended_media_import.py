#!/usr/bin/env python3
"""Isolated multi-format and large-media import acceptance for V3.0.095.

Only synthetic fixtures and a newly-created temporary browser profile are used.
No existing browser profile, production database, or user data is opened.
"""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import wave

import imageio_ffmpeg
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)

APP_NAME = "TextVideoEditer_Ver.3.0.095_ExtendedMediaAcceptance.html"
LARGE_WAV_BYTES = 32 * 1024 * 1024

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
  id:'extended-media-phase2-'+crypto.randomUUID(),
  kind:'metadata-migration',phase:'phase2',status:'completed',
  startedAt:now,completedAt:now,sourceFingerprint:'synthetic-extended-media-profile',
  note:'Synthetic migration marker in disposable profile only.'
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

READ_METADATA = r"""async names => {
 const open=(name,version)=>new Promise((resolve,reject)=>{
  const req=version?indexedDB.open(name,version):indexedDB.open(name);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error(name+' open failed'));
  req.onblocked=()=>reject(new Error(name+' open blocked'));
 });
 const getAll=(db,storeName)=>new Promise((resolve,reject)=>{
  const tx=db.transaction(storeName,'readonly'),done=new Promise((res,rej)=>{
   tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error||new Error(storeName+' read aborted'));
  });
  const req=tx.objectStore(storeName).getAll();
  req.onsuccess=async()=>{try{await done;resolve(req.result||[])}catch(e){reject(e)}};
  req.onerror=()=>reject(req.error||new Error(storeName+' getAll failed'));
 });
 const get=(db,storeName,key)=>new Promise((resolve,reject)=>{
  const tx=db.transaction(storeName,'readonly'),done=new Promise((res,rej)=>{
   tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error||new Error(storeName+' read aborted'));
  });
  const req=tx.objectStore(storeName).get(key);
  req.onsuccess=async()=>{try{const value=req.result??null;await done;resolve(value)}catch(e){reject(e)}};
  req.onerror=()=>reject(req.error||new Error(storeName+' get failed'));
 });
 const legacy=await open('TextVideoEditerAssets',8);
 const rows=await getAll(legacy,'assetLibrary');
 const common=await open('TextVideoEditerRepository');
 const assets={};
 for(const name of names){
  const row=rows.find(x=>x&&String(x.name)===name);
  if(!row){assets[name]={found:false};continue;}
  const item=await get(common,'items','asset:'+encodeURIComponent(String(row.id)));
  assets[name]={
   found:true,id:String(row.id),type:String(row.type||''),mimeType:String(row.mimeType||''),
   size:Number(row.size)||0,duration:Number(row.duration)||0,
   width:Number(row.width)||0,height:Number(row.height)||0,
   previewVersion:Number(row.previewVersion)||0,previewError:String(row.previewError||''),
   waveformCount:Array.isArray(row.waveform)?row.waveform.length:0,
   commonItem:item?{
    itemId:String(item.itemId||''),displayName:String(item.displayName||''),
    itemType:String(item.itemType||''),storageAdapter:String(item.storageRef?.adapter||''),
    storageKey:String(item.storageRef?.key||'')
   }:null
  };
 }
 common.close();legacy.close();
 return {assets};
}"""

READ_FULL = r"""async names => {
 const open=(name,version)=>new Promise((resolve,reject)=>{
  const req=version?indexedDB.open(name,version):indexedDB.open(name);
  req.onsuccess=()=>resolve(req.result);
  req.onerror=()=>reject(req.error||new Error(name+' open failed'));
  req.onblocked=()=>reject(new Error(name+' open blocked'));
 });
 const get=(db,storeName,key)=>new Promise((resolve,reject)=>{
  const tx=db.transaction(storeName,'readonly'),done=new Promise((res,rej)=>{
   tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error||new Error(storeName+' read aborted'));
  });
  const req=tx.objectStore(storeName).get(key);
  req.onsuccess=async()=>{try{const value=req.result??null;await done;resolve(value)}catch(e){reject(e)}};
  req.onerror=()=>reject(req.error||new Error(storeName+' get failed'));
 });
 const digest=async blob=>{
  if(!(blob instanceof Blob))return '';
  const raw=await blob.arrayBuffer(),sum=new Uint8Array(await crypto.subtle.digest('SHA-256',raw));
  return Array.from(sum).map(x=>x.toString(16).padStart(2,'0')).join('');
 };
 const legacy=await open('TextVideoEditerAssets',8);
 const common=await open('TextVideoEditerRepository');
 const rows=(await new Promise((resolve,reject)=>{
  const tx=legacy.transaction('assetLibrary','readonly'),done=new Promise((res,rej)=>{tx.oncomplete=res;tx.onerror=()=>rej(tx.error);tx.onabort=()=>rej(tx.error)});
  const req=tx.objectStore('assetLibrary').getAll();
  req.onsuccess=async()=>{try{await done;resolve(req.result||[])}catch(e){reject(e)}};
  req.onerror=()=>reject(req.error);
 }));
 const assets={};
 for(const name of names){
  const row=rows.find(x=>x&&String(x.name)===name);
  if(!row){assets[name]={found:false};continue;}
  const blob=await get(legacy,'blobs',row.id);
  const thumb=await get(legacy,'blobs','__tved_asset_preview__:'+row.id);
  const item=await get(common,'items','asset:'+encodeURIComponent(String(row.id)));
  assets[name]={
   found:true,id:String(row.id),type:String(row.type||''),mimeType:String(row.mimeType||''),
   rowSize:Number(row.size)||0,blobExists:blob instanceof Blob,
   blobSize:blob instanceof Blob?blob.size:0,blobType:blob instanceof Blob?blob.type:'',
   blobSha256:await digest(blob),
   duration:Number(row.duration)||0,width:Number(row.width)||0,height:Number(row.height)||0,
   previewVersion:Number(row.previewVersion)||0,previewError:String(row.previewError||''),
   waveformCount:Array.isArray(row.waveform)?row.waveform.length:0,
   thumbnailExists:thumb instanceof Blob,thumbnailSize:thumb instanceof Blob?thumb.size:0,
   thumbnailType:thumb instanceof Blob?thumb.type:'',
   commonItem:item?{
    itemId:String(item.itemId||''),storageAdapter:String(item.storageRef?.adapter||''),
    storageKey:String(item.storageRef?.key||''),displayName:String(item.displayName||'')
   }:null
  };
 }
 common.close();legacy.close();
 return {assets};
}"""

def start_server(directory):
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)
        def log_message(self, fmt, *args):
            pass
    server=ThreadingHTTPServer(("127.0.0.1",0),QuietHandler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,"http://127.0.0.1:"+str(server.server_port)+"/"

def generate_image_fixtures(folder):
    width,height=160,90
    base=Image.new("RGB",(width,height))
    pixels=base.load()
    for y in range(height):
        for x in range(width):
            pixels[x,y]=((x*7)%256,(y*11)%256,((x+y)*3)%256)
    jpg=folder/"extended-image.jpg"
    webp=folder/"extended-image.webp"
    gif=folder/"extended-animation.gif"
    base.save(jpg,"JPEG",quality=88,optimize=True)
    base.save(webp,"WEBP",quality=82,method=4)
    frame2=Image.new("RGB",(width,height),(30,90,170))
    ImageDraw.Draw(frame2).rectangle((25,20,130,70),fill=(230,140,20))
    base.save(gif,"GIF",save_all=True,append_images=[frame2],duration=120,loop=0,optimize=True)
    return [jpg,webp,gif]

def generate_wav(path,seconds=3.0,sample_rate=44100):
    frames=int(seconds*sample_rate)
    with wave.open(str(path),"wb") as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(sample_rate)
        chunk=bytearray()
        for i in range(frames):
            sample=int(9000*math.sin(2*math.pi*440*i/sample_rate))
            chunk.extend(struct.pack("<h",sample))
        out.writeframes(bytes(chunk))
    return path

def generate_large_wav(path,data_bytes=LARGE_WAV_BYTES,sample_rate=8000):
    if data_bytes%2: data_bytes+=1
    with wave.open(str(path),"wb") as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(sample_rate)
        block=bytes(1024*1024)
        remaining=data_bytes
        while remaining:
            take=min(len(block),remaining)
            out.writeframesraw(block[:take])
            remaining-=take
    return path

def run_ffmpeg(args):
    command=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y",*args]
    result=subprocess.run(command,capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError("ffmpeg failed: "+result.stderr[-2000:])
    return command

def generate_audio_video_fixtures(folder):
    wav=generate_wav(folder/"extended-audio.wav",seconds=3.5)
    mp3=folder/"extended-audio.mp3"
    run_ffmpeg(["-i",str(wav),"-vn","-c:a","libmp3lame","-b:a","96k",str(mp3)])
    mp4=folder/"extended-video.mp4"
    run_ffmpeg([
        "-f","lavfi","-i","testsrc=size=320x180:rate=15",
        "-t","2.0","-an","-c:v","libx264","-profile:v","baseline",
        "-level","3.0","-preset","ultrafast","-pix_fmt","yuv420p",
        "-movflags","+faststart",str(mp4)
    ])
    large=generate_large_wav(folder/"extended-large-audio.wav")
    return [mp3,wav,mp4,large]

def wait_for_import(page,names,timeout_seconds=120):
    deadline=time.time()+timeout_seconds
    latest={}
    while time.time()<deadline:
        latest=page.evaluate(READ_METADATA,names)
        rows=latest.get("assets",{})
        if all(rows.get(name,{}).get("found") and rows[name].get("commonItem") for name in names):
            return latest
        page.wait_for_timeout(500)
    raise TimeoutError("Imported asset metadata/common items did not appear: "+json.dumps(latest,ensure_ascii=False))

def wait_for_previews(page,names,timeout_seconds=120):
    deadline=time.time()+timeout_seconds
    latest={}
    while time.time()<deadline:
        latest=page.evaluate(READ_METADATA,names)
        rows=latest.get("assets",{})
        if all(rows.get(name,{}).get("found") and rows[name].get("previewVersion",0)>=2 for name in names):
            return latest
        page.wait_for_timeout(500)
    raise TimeoutError("Media preview queue did not finish: "+json.dumps(latest,ensure_ascii=False))

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",required=True,choices=["chromium","firefox","webkit"])
    args=parser.parse_args()
    engine=args.browser
    report_path=RESULTS/("V3.0.095_extended_media_import_"+engine+".json")
    report={
        "version":"3.0.095",
        "kind":"extended-media-formats-and-large-file-import",
        "engine":engine,
        "startedAt":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
        "tests":[],
        "notes":[
            "A fresh temporary persistent browser profile is used for each engine.",
            "Only synthetic JPEG, WebP, animated GIF, MP3, WAV, MP4, and a 32 MiB WAV fixture are imported.",
            "A synthetic migration-complete marker is seeded only inside the disposable test profile.",
            "The real application file input and normal import path are used; Playwright file chooser supplies the fixtures.",
            "Large-file case tests a 32 MiB WAV Blob, not native browser quota exhaustion.",
            "No existing browser profile, production database, or user data is opened."
        ]
    }
    fixtures=Path(tempfile.mkdtemp(prefix="tve095-extended-media-fixtures-"))
    profile=Path(tempfile.mkdtemp(prefix="tve095-extended-media-profile-"))
    webroot=Path(tempfile.mkdtemp(prefix="tve095-extended-media-webroot-"))
    context=None
    server=None
    page_errors=[]
    try:
        if not SOURCE.exists(): raise RuntimeError("V3.0.095 app source missing")
        image_files=generate_image_fixtures(fixtures)
        other_files=generate_audio_video_fixtures(fixtures)
        files=image_files+other_files
        expected={
            "extended-image.jpg":{"type":"image","mime":"image/jpeg","preview":"image"},
            "extended-image.webp":{"type":"image","mime":"image/webp","preview":"image"},
            "extended-animation.gif":{"type":"image","mime":"image/gif","preview":"image"},
            "extended-audio.mp3":{"type":"audio","mime":"audio/mpeg","preview":"audio"},
            "extended-audio.wav":{"type":"audio","mime":["audio/wav","audio/vnd.wave","audio/x-wav"],"preview":"audio"},
            "extended-video.mp4":{"type":"video","mime":"video/mp4","preview":"video"},
            "extended-large-audio.wav":{"type":"audio","mime":["audio/wav","audio/vnd.wave","audio/x-wav"],"preview":"large-audio"}
        }
        names=[p.name for p in files]
        manifest={}
        for path in files:
            manifest[path.name]={"size":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
        if manifest["extended-large-audio.wav"]["size"]<16*1024*1024:
            raise RuntimeError("Large WAV fixture is unexpectedly small")
        shutil.copy2(SOURCE,webroot/APP_NAME)
        (webroot/"blank.html").write_text("<!doctype html><meta charset=utf-8><title>bootstrap</title>",encoding="utf-8")
        server,base_url=start_server(webroot)
        with sync_playwright() as p:
            browser_type=getattr(p,engine)
            launch_args={
                "user_data_dir":str(profile),"headless":True,
                "viewport":{"width":1365,"height":900},
                "locale":"ja-JP","accept_downloads":True
            }
            if engine=="chromium": launch_args["args"]=["--no-sandbox","--disable-dev-shm-usage"]
            context=browser_type.launch_persistent_context(**launch_args)
            page=context.pages[0] if context.pages else context.new_page()
            report["browserVersion"]=context.browser.version if context.browser else None
            page.on("pageerror",lambda error:page_errors.append(str(error)))
            seed_response=page.goto(base_url+"blank.html",wait_until="domcontentloaded",timeout=60000)
            if not seed_response or seed_response.status!=200:
                raise RuntimeError("Could not load test bootstrap page")
            seed=page.evaluate(SEED_REPOSITORY)
            report["syntheticMigrationMarker"]=seed.get("syntheticMigrationMarker") is True

            app_response=page.goto(base_url+APP_NAME,wait_until="domcontentloaded",timeout=90000)
            if not app_response or app_response.status!=200:
                raise RuntimeError("Application HTTP response was not 200")
            page.wait_for_function(
                "()=>!!document.getElementById('hubCreateProjectBtn')&&"
                "!!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            status=page.evaluate("()=>window.TextVideoEditerAssetHubOrganization.getStatus()")
            report["commonRepositoryActive"]=bool(status and status.get("active") is True)

            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function(
                "()=>document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",
                timeout=20000
            )
            with page.expect_file_chooser(timeout=15000) as chooser:
                page.locator("#hubNavAddMediaLabel").click()
            chooser.value.set_files([str(path) for path in files])

            imported=wait_for_import(page,names,timeout_seconds=150)
            report["importedFiles"]=manifest
            report["importedCount"]=sum(1 for name in names if imported["assets"].get(name,{}).get("found"))
            report["metadataAtImport"]=imported["assets"]

            # The app's preview worker is asynchronous. Wait for each record to reach
            # its preview version before collecting hashes and final metadata.
            preview_state=wait_for_previews(page,names,timeout_seconds=180)
            report["metadataAfterPreview"]=preview_state["assets"]

            def record(name,passed,detail=""):
                row={"name":name,"passed":bool(passed),"detail":str(detail),
                     "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())}
                report["tests"].append(row)
                print(("PASS" if passed else "FAIL")+" | "+engine+" | "+name+" | "+str(detail),flush=True)

            record("新規一時プロファイルと合成移行マーカー",
                   report["syntheticMigrationMarker"],"migrationRunsに合成完了マーカーを投入")
            record("V3.0.095アプリと共通管理APIの起動",
                   report["commonRepositoryActive"],"共通リポジトリがactive")
            record("素材追加UIから7形式を一括入力",
                   report["importedCount"]==len(names),
                   json.dumps({"expected":len(names),"imported":report["importedCount"]},ensure_ascii=False))

            # Import state and common metadata for every file.
            for name in names:
                row=preview_state["assets"].get(name,{})
                exp=expected[name]
                allowed_mimes=exp["mime"] if isinstance(exp["mime"],list) else [exp["mime"]]
                mime_ok=any(row.get("mimeType","").startswith(value) for value in allowed_mimes)
                record(name+" の種類・MIME・容量メタデータ",
                       row.get("found") and row.get("type")==exp["type"] and mime_ok and row.get("size")==manifest[name]["size"],
                       json.dumps({"type":row.get("type"),"mime":row.get("mimeType"),"size":row.get("size")},ensure_ascii=False))
                item=row.get("commonItem") or {}
                common_ok=(item.get("storageAdapter")=="assetLibrary" and item.get("storageKey")==row.get("id"))
                record(name+" の共通items保存先参照",
                       common_ok,json.dumps(item,ensure_ascii=False))
            # Hashes are computed from the actual IndexedDB Blob values, including the 32 MiB case.
            full_state=page.evaluate(READ_FULL,names)
            for name in names:
                row=full_state["assets"].get(name,{})
                expected_hash=manifest[name]["sha256"]
                record(name+" のBlob保存・SHA-256一致",
                       row.get("blobExists") and row.get("blobSize")==manifest[name]["size"] and row.get("blobSha256")==expected_hash,
                       json.dumps({"exists":row.get("blobExists"),"blobSize":row.get("blobSize"),
                                   "sha256Match":row.get("blobSha256")==expected_hash},ensure_ascii=False))

            # Additional image formats must expose their actual dimensions.
            for name in ["extended-image.jpg","extended-image.webp","extended-animation.gif"]:
                row=full_state["assets"].get(name,{})
                record(name+" の画像プレビュー生成",
                       row.get("previewVersion",0)>=2 and row.get("width")==160 and row.get("height")==90 and not row.get("previewError"),
                       json.dumps({"previewVersion":row.get("previewVersion"),"width":row.get("width"),
                                   "height":row.get("height"),"error":row.get("previewError")},ensure_ascii=False))

            # Small audio formats must produce duration and waveform metadata where Web Audio is available.
            for name in ["extended-audio.mp3","extended-audio.wav"]:
                row=full_state["assets"].get(name,{})
                record(name+" の再生時間・波形メタデータ",
                       row.get("previewVersion",0)>=2 and row.get("duration",0)>1 and row.get("waveformCount",0)>=48 and not row.get("previewError"),
                       json.dumps({"duration":row.get("duration"),"waveformBars":row.get("waveformCount"),
                                   "previewVersion":row.get("previewVersion"),"error":row.get("previewError")},ensure_ascii=False))

            # The 32 MiB WAV is intentionally above the app's 8 MiB / 90 s waveform decode cap.
            large=full_state["assets"].get("extended-large-audio.wav",{})
            record("32 MiB大容量WAVの保存・再生時間メタデータ",
                   large.get("blobSize")==manifest["extended-large-audio.wav"]["size"] and large.get("duration",0)>90 and large.get("previewVersion",0)>=2 and not large.get("previewError"),
                   json.dumps({"blobSize":large.get("blobSize"),"duration":large.get("duration"),
                               "previewVersion":large.get("previewVersion"),"error":large.get("previewError")},ensure_ascii=False))
            record("大容量音声では波形デコードを回避",
                   large.get("waveformCount",0)==0,
                   "アプリの8 MiB／90秒ガードにより大容量ファイルのdecodeAudioDataを実行しない")

            # MP4 metadata and thumbnail are verified separately to make codec-specific failures visible.
            video=full_state["assets"].get("extended-video.mp4",{})
            record("MP4動画の再生時間・映像寸法メタデータ",
                   video.get("duration",0)>0 and video.get("width")==320 and video.get("height")==180 and not video.get("previewError"),
                   json.dumps({"duration":video.get("duration"),"width":video.get("width"),
                               "height":video.get("height"),"previewError":video.get("previewError")},ensure_ascii=False))
            record("MP4動画サムネイルの生成・保存",
                   video.get("thumbnailExists") and video.get("thumbnailSize",0)>0 and video.get("thumbnailType")=="image/jpeg",
                   json.dumps({"exists":video.get("thumbnailExists"),"size":video.get("thumbnailSize"),
                               "type":video.get("thumbnailType")},ensure_ascii=False))

            # Reload persistence: re-open the page and compare every stored Blob and common reference.
            page.reload(wait_until="domcontentloaded",timeout=90000)
            page.wait_for_function(
                "()=>!!document.getElementById('hubCreateProjectBtn')&&"
                "!!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            page.locator('[data-hub-tab="library"]').click()
            page.wait_for_function(
                "()=>document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",
                timeout=20000
            )
            page.wait_for_function(
                """names=>names.every(name=>[...document.querySelectorAll('.hub-asset-card')]
                .some(card=>card.querySelector('.hub-asset-name')?.textContent===name))""",
                arg=names,timeout=45000
            )
            after=page.evaluate(READ_FULL,names)
            reload_ok=all(
                after["assets"].get(name,{}).get("blobSha256")==manifest[name]["sha256"] and
                after["assets"].get(name,{}).get("commonItem") is not None and
                after["assets"].get(name,{}).get("previewVersion",0)>=2
                for name in names
            )
            record("再読み込み後の7件のBlob・メタデータ・共通items保持",
                   reload_ok,json.dumps({name:{
                       "blobSha256Match":after["assets"].get(name,{}).get("blobSha256")==manifest[name]["sha256"],
                       "commonItem":bool(after["assets"].get(name,{}).get("commonItem")),
                       "previewVersion":after["assets"].get(name,{}).get("previewVersion")
                   } for name in names},ensure_ascii=False))
            displayed_names=page.locator(".hub-asset-card .hub-asset-name").all_text_contents()
            record("再読み込み後の素材カード再表示",
                   all(name in displayed_names for name in names),
                   json.dumps({"expected":names,"displayed":displayed_names},ensure_ascii=False))
            record("未処理JavaScript例外なし",len(page_errors)==0,
                   "; ".join(page_errors[:8]) or "no uncaught page errors")
    except Exception as error:
        report["fatalError"]=repr(error)
        report["pageErrors"]=page_errors
        report["tests"].append({
            "name":"拡張メディア受け入れ試験の実行",
            "passed":False,"detail":repr(error),
            "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        })
        print("FATAL | "+engine+" | "+repr(error),flush=True)
    finally:
        if context:
            try: context.close()
            except Exception: pass
        if server:
            try: server.shutdown();server.server_close()
            except Exception: pass
        shutil.rmtree(profile,ignore_errors=True)
        shutil.rmtree(webroot,ignore_errors=True)
        shutil.rmtree(fixtures,ignore_errors=True)
        report["cleanup"]={
            "temporaryProfileRemoved":not profile.exists(),
            "temporaryWebrootRemoved":not webroot.exists(),
            "syntheticFixturesRemoved":not fixtures.exists()
        }
    def add_cleanup_record(name,passed,detail):
        report["tests"].append({"name":name,"passed":bool(passed),"detail":detail,
                                "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())})
        print(("PASS" if passed else "FAIL")+" | "+engine+" | "+name+" | "+detail,flush=True)
    for key,label in [
        ("temporaryProfileRemoved","一時ブラウザープロファイルを削除"),
        ("temporaryWebrootRemoved","一時Webrootを削除"),
        ("syntheticFixturesRemoved","合成メディアファイルを削除")
    ]:
        add_cleanup_record(label,report["cleanup"].get(key) is True,str(report["cleanup"].get(key)))
    report["finishedAt"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    passed=sum(1 for row in report["tests"] if row["passed"])
    total=len(report["tests"])
    report["summary"]={"passed":passed,"total":total,"failed":total-passed}
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("EXTENDED_MEDIA_IMPORT_SUMMARY="+json.dumps(report["summary"]),flush=True)
    if report.get("fatalError") or total==0 or passed!=total:
        raise SystemExit(1)

if __name__=="__main__":
    main()
