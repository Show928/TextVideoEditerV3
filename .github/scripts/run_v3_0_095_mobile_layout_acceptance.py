#!/usr/bin/env python3
"""V3.0.095 responsive/touch acceptance at 390, 360 and 320 CSS pixels.

Uses an isolated temporary persistent browser profile with a synthetic migration
marker only. No existing profile or user data is read or modified.
"""
from pathlib import Path
import json
import shutil
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)

SEED_REPOSITORY = r"""async () => {
 const request = indexedDB.open('TextVideoEditerRepository', 1);
 const db = await new Promise((resolve,reject)=>{
  request.onupgradeneeded=()=>{
   const d=request.result;
   if(!d.objectStoreNames.contains('items')){
    const s=d.createObjectStore('items',{keyPath:'itemId'});
    s.createIndex('byType','itemType',{unique:false});
    s.createIndex('byFolder','folderId',{unique:false});
    s.createIndex('byFavorite','isFavorite',{unique:false});
    s.createIndex('byUpdatedAt','updatedAt',{unique:false});
    s.createIndex('byLegacyId','legacyId',{unique:false});
   }
   if(!d.objectStoreNames.contains('folders')){
    const s=d.createObjectStore('folders',{keyPath:'id'});
    s.createIndex('byParent','parentId',{unique:false});
   }
   if(!d.objectStoreNames.contains('labels')){
    const s=d.createObjectStore('labels',{keyPath:'id'});
    s.createIndex('byName','name',{unique:false});
   }
   if(!d.objectStoreNames.contains('links')){
    const s=d.createObjectStore('links',{keyPath:'id'});
    s.createIndex('byProject','projectItemId',{unique:false});
    s.createIndex('byAsset','assetItemId',{unique:false});
   }
   if(!d.objectStoreNames.contains('migrationRuns')){
    const s=d.createObjectStore('migrationRuns',{keyPath:'id'});
    s.createIndex('byStartedAt','startedAt',{unique:false});
   }
  };
  request.onsuccess=()=>resolve(request.result);
  request.onerror=()=>reject(request.error || new Error('repository open failed'));
  request.onblocked=()=>reject(new Error('repository open blocked'));
 });
 const now=new Date().toISOString();
 const tx=db.transaction('migrationRuns','readwrite');
 tx.objectStore('migrationRuns').put({
  id:'mobile-layout-'+crypto.randomUUID(),
  kind:'metadata-migration',phase:'phase2',status:'completed',
  startedAt:now,completedAt:now,
  sourceFingerprint:'synthetic-mobile-layout-only',
  note:'Synthetic marker in disposable browser profile.'
 });
 await new Promise((resolve,reject)=>{
  tx.oncomplete=resolve;
  tx.onerror=()=>reject(tx.error || new Error('marker transaction failed'));
  tx.onabort=()=>reject(tx.error || new Error('marker transaction aborted'));
 });
 db.close();
 localStorage.setItem('textvideoediter.repository.initialized.v1','1');
 return {syntheticMigrationMarker:true};
}"""

LAYOUT_METRICS = r"""() => {
 const vw=window.innerWidth;
 const root=document.documentElement;
 const body=document.body;
 const rect=id=>{
  const el=document.getElementById(id);
  if(!el)return null;
  const r=el.getBoundingClientRect();
  return {left:Math.round(r.left*10)/10,right:Math.round(r.right*10)/10,
          width:Math.round(r.width*10)/10,height:Math.round(r.height*10)/10};
 };
 const header=rect('projectHub') && document.querySelector('#projectHub .hub-header')?.getBoundingClientRect();
 const nav=document.querySelector('#projectHub .hub-navigation')?.getBoundingClientRect();
 const viewport=document.getElementById('hubViewViewport')?.getBoundingClientRect();
 const offenders=[...document.querySelectorAll('#projectHub *')].filter(el=>{
  const r=el.getBoundingClientRect(),s=getComputedStyle(el);
  return r.width>0 && r.height>0 && s.display!=='none' && s.visibility!=='hidden' &&
         r.right>vw+1 && !['hidden','clip','auto','scroll'].includes(s.overflowX);
 }).slice(0,8).map(el=>({
  tag:el.tagName.toLowerCase(),id:el.id||'',className:typeof el.className==='string'?el.className:'',
  right:Math.round(el.getBoundingClientRect().right*10)/10,
  width:Math.round(el.getBoundingClientRect().width*10)/10
 }));
 return {
  innerWidth:vw,rootScrollWidth:root.scrollWidth,bodyScrollWidth:body.scrollWidth,
  pageOverflow:root.scrollWidth>vw+1 || body.scrollWidth>vw+1,
  activeView:document.getElementById('hubViewsTrack')?.dataset.activeView||null,
  header:header?{left:header.left,right:header.right,width:header.width}:null,
  navigation:nav?{left:nav.left,right:nav.right,width:nav.width}:null,
  viewViewport:viewport?{left:viewport.left,right:viewport.right,width:viewport.width}:null,
  offenders
 };
}"""

def start_server(directory):
    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory=str(directory),**kwargs)
        def log_message(self,fmt,*args):
            pass
    server=ThreadingHTTPServer(("127.0.0.1",0),QuietHandler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,"http://127.0.0.1:"+str(server.server_port)+"/"

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",required=True,choices=["chromium","firefox","webkit"])
    args=parser.parse_args()
    engine=args.browser
    report_path=RESULTS/f"V3.0.095_mobile_layout_{engine}.json"
    report={
      "version":"3.0.095",
      "kind":"responsive-touch-layout-acceptance",
      "engine":engine,
      "viewports":[{"width":390,"height":844},{"width":360,"height":800},{"width":320,"height":720}],
      "touchEmulation":True,
      "tests":[],
      "notes":[
        "Each engine uses a new temporary persistent profile and synthetic migration marker.",
        "Only responsive layout, touch-driven hub navigation, library controls and the new-project dialog are exercised.",
        "No project is submitted, no user files are imported, and no existing browser profile or user data is accessed.",
        "This is automated touch emulation, not physical-device or OS-level file-picker certification."
      ]
    }
    profile=Path(tempfile.mkdtemp(prefix=f"tve095-mobile-{engine}-profile-"))
    webroot=Path(tempfile.mkdtemp(prefix=f"tve095-mobile-{engine}-webroot-"))
    page_errors=[]
    context=None
    server=None
    failures=[]
    def record(name,passed,detail=""):
        row={"name":name,"passed":bool(passed),"detail":detail,
             "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())}
        report["tests"].append(row)
        print(("PASS" if passed else "FAIL")+" | "+engine+" | "+name+" | "+str(detail),flush=True)
        if not passed:
            failures.append(name)
            raise AssertionError(name+": "+str(detail))
    try:
        if not SOURCE.exists():
            raise RuntimeError("Application HTML missing: "+str(SOURCE))
        shutil.copy2(SOURCE,webroot/"app.html")
        (webroot/"seed.html").write_text("<!doctype html><meta charset=utf-8><title>seed</title>",encoding="utf-8")
        server,base_url=start_server(webroot)
        with sync_playwright() as p:
            browser_type=getattr(p,engine)
            context=browser_type.launch_persistent_context(
                user_data_dir=str(profile),
                headless=True,
                viewport={"width":390,"height":844},
                device_scale_factor=2,
                has_touch=True,
                locale="ja-JP"
            )
            browser=context.browser
            report["browserVersion"]=browser.version if browser else None
            page=context.pages[0] if context.pages else context.new_page()
            page.on("pageerror",lambda error:page_errors.append(str(error)))
            response=page.goto(base_url+"seed.html",wait_until="domcontentloaded",timeout=60000)
            if not response or response.status!=200:
                raise RuntimeError("Seed page HTTP response was not 200")
            seed=page.evaluate(SEED_REPOSITORY)
            record("新規一時プロファイルと合成移行マーカー",seed.get("syntheticMigrationMarker") is True,seed)
            response=page.goto(base_url+"app.html",wait_until="domcontentloaded",timeout=90000)
            if not response or response.status!=200:
                raise RuntimeError("Application HTTP response was not 200")
            page.wait_for_function(
                "() => !!document.getElementById('hubCreateProjectBtn') && "
                "!!window.TextVideoEditerRepository && "
                "!!window.TextVideoEditerAssetHubOrganization",
                timeout=60000
            )
            status=page.evaluate("() => window.TextVideoEditerAssetHubOrganization.getStatus()")
            record("アプリ起動と共通管理API",bool(status and status.get("active") is True),
                   {"title":page.title(),"status":status})

            for width,height in [(390,844),(360,800),(320,720)]:
                page.set_viewport_size({"width":width,"height":height})
                page.wait_for_timeout(180)
                metrics=page.evaluate(LAYOUT_METRICS)
                report.setdefault("viewportMetrics",[]).append({"width":width,"phase":"projects-initial",**metrics})
                record(f"{width}px：プロジェクト画面の横はみ出しなし",
                       metrics["pageOverflow"] is False,metrics)

                project_tab=page.locator('[data-hub-tab="projects"]')
                library_tab=page.locator('[data-hub-tab="library"]')
                library_tab.tap(timeout=15000)
                page.wait_for_function(
                    "() => document.getElementById('hubViewsTrack')?.dataset.activeView==='library'",
                    timeout=20000
                )
                page.wait_for_timeout(520)
                record(f"{width}px：タッチで素材ライブラリへ切替",
                       page.locator('[data-hub-tab="library"]').get_attribute("aria-selected")=="true",
                       page.evaluate("() => document.getElementById('hubViewsTrack').dataset.activeView"))

                metrics=page.evaluate(LAYOUT_METRICS)
                report["viewportMetrics"].append({"width":width,"phase":"library",**metrics})
                record(f"{width}px：素材ライブラリの横はみ出しなし",
                       metrics["pageOverflow"] is False,metrics)

                panel=page.locator("#hubLibrarySearchPanel")
                summary=panel.locator(":scope > summary")
                if not panel.evaluate("(el)=>el.open"):
                    summary.tap(timeout=15000)
                page.wait_for_function("() => document.getElementById('hubLibrarySearchPanel')?.open===true",timeout=10000)
                search=page.locator("#hubLibrarySearch")
                search.tap(timeout=10000)
                search.fill("mobile-layout-check")
                record(f"{width}px：検索パネルと入力のタッチ操作",
                       search.input_value()=="mobile-layout-check",
                       {"detailsOpen":True,"inputValue":search.input_value()})
                search.fill("")

                list_button=page.locator('[data-library-view="list"]')
                list_button.tap(timeout=10000)
                page.wait_for_function(
                    "() => document.querySelector('[data-library-view=\"list\"]')?.getAttribute('aria-pressed')==='true'",
                    timeout=10000
                )
                grid_button=page.locator('[data-library-view="grid"]')
                grid_button.tap(timeout=10000)
                page.wait_for_function(
                    "() => document.querySelector('[data-library-view=\"grid\"]')?.getAttribute('aria-pressed')==='true'",
                    timeout=10000
                )
                record(f"{width}px：リスト／グリッド切替",
                       page.locator('[data-library-view="grid"]').get_attribute("aria-pressed")=="true",
                       {"listAndGridToggled":True})

                project_tab.tap(timeout=15000)
                page.wait_for_function(
                    "() => document.getElementById('hubViewsTrack')?.dataset.activeView==='projects'",
                    timeout=20000
                )
                page.wait_for_timeout(520)
                create=page.locator("#hubCreateProjectBtn")
                create.tap(timeout=15000)
                modal=page.locator("#newProjectModal")
                modal.wait_for(state="visible",timeout=15000)
                modal_box=page.locator("#newProjectForm").evaluate("""el=>{
                  const r=el.getBoundingClientRect();
                  return {left:r.left,right:r.right,width:r.width,top:r.top,bottom:r.bottom,height:r.height,
                          viewportWidth:innerWidth,viewportHeight:innerHeight}
                }""")
                record(f"{width}px：新規作成ダイアログが画面内に収まる",
                       modal_box["left"]>=-1 and modal_box["right"]<=width+1 and modal_box["width"]<=width+1,
                       modal_box)
                name_input=page.locator("#newProjectName")
                name_input.tap(timeout=10000)
                name_input.fill("mobile-layout-synthetic-only")
                page.locator("#cancelNewProject").tap(timeout=10000)
                page.wait_for_function(
                    "() => !document.getElementById('newProjectModal')?.classList.contains('open')",
                    timeout=10000
                )
                record(f"{width}px：ダイアログのキャンセル操作",True,"作成処理は送信せず閉じた")

                metrics=page.evaluate(LAYOUT_METRICS)
                report["viewportMetrics"].append({"width":width,"phase":"projects-after-modal",**metrics})
                record(f"{width}px：操作後もページ横はみ出しなし",
                       metrics["pageOverflow"] is False,metrics)

            record("JavaScript未処理例外なし",len(page_errors)==0,
                   "; ".join(page_errors[:5]) or "no uncaught page errors")
    except Exception as error:
        report["fatalError"]=repr(error)
        report["failedChecks"]=failures
        report["tests"].append({
            "name":"レスポンシブ／タッチ操作フロー",
            "passed":False,"detail":repr(error),
            "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        })
        print("FAIL | "+engine+" | mobile flow | "+repr(error),flush=True)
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
        cleanup_ok=profile_removed and webroot_removed
        report["cleanup"]={"temporaryProfileRemoved":profile_removed,"temporaryWebrootRemoved":webroot_removed}
        report["tests"].append({
            "name":"一時プロファイルとテストWebrootを削除",
            "passed":cleanup_ok,
            "detail":report["cleanup"],
            "at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
        })
        print(("PASS" if cleanup_ok else "FAIL")+" | "+engine+" | 一時環境の削除 | "+str(report["cleanup"]),flush=True)
    report["finishedAt"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
    passed=sum(1 for t in report["tests"] if t["passed"])
    total=len(report["tests"])
    report["summary"]={"passed":passed,"total":total,"failed":total-passed}
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("MOBILE_LAYOUT_SUMMARY="+json.dumps(report["summary"]),flush=True)
    if report.get("fatalError") or report["summary"]["failed"]>0:
        raise SystemExit(1)

if __name__=="__main__":
    main()
