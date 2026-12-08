from pathlib import Path
import subprocess

ROOT=Path.cwd()
MARKER=ROOT/".github/patches/v3.0.092.ready"
BASE=ROOT/"TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html"
OUT=ROOT/"TextVideoEditer_Ver.3.0.092_UnifiedManagementUI.html"
if not MARKER.exists():
    print("No pending V3.0.092 release.")
    raise SystemExit(0)
if not BASE.exists() or OUT.exists():
    raise SystemExit("Missing V3.0.091 source or V3.0.092 output already exists.")
s=BASE.read_text(encoding="utf-8")
def rep(old,new,label):
    global s
    n=s.count(old)
    if n!=1: raise RuntimeError(label+": expected one match, got "+str(n))
    s=s.replace(old,new,1)
if s.count("3.0.091")!=6: raise RuntimeError("Unexpected source version references.")
s=s.replace("3.0.091","3.0.092")
rep(
 '<button class="subtle-btn small" id="hubProjectDeleteFolderBtn" type="button" disabled>削除</button>',
 '<button class="subtle-btn small" id="hubProjectDeleteFolderBtn" type="button" disabled>削除</button><button class="subtle-btn small" id="hubProjectSelectionModeBtn" type="button" aria-pressed="false">複数選択モード</button>',
 "project selection button")
rep(
 '<button class="subtle-btn small" id="hubLibraryLabelManageBtn" type="button">共通ラベル管理</button>',
 '<button class="subtle-btn small" id="hubLibraryLabelManageBtn" type="button">共通ラベル管理</button><button class="subtle-btn small" id="hubLibrarySelectionModeBtn" type="button" aria-pressed="false">複数選択モード</button>',
 "library selection button")
rep("選択中のフォルダー内にサブフォルダーを作成。ドラッグで素材・フォルダーを移動できます。",
    "一覧のフォルダーカードから階層移動できます。ツリーは補助ナビゲーションとドラッグ移動に使えます。",
    "folder help")
rep('<div class="hub-library-bulkbar" id="hubLibraryBulkbar">',
    '<div class="hub-library-bulkbar" id="hubLibraryBulkbar" hidden>',
    "initial asset bulkbar")
rep("const selectedProjectHubIds=new Set();",
    "const selectedProjectHubIds=new Set();\nlet hubProjectSelectionModeActive=false;",
    "project mode state")
rep("let hubLibraryViewMode=readHubLibraryViewMode();",
    "let hubLibraryViewMode=readHubLibraryViewMode();\nlet hubLibrarySelectionModeActive=false;",
    "asset mode state")
project_helper="""function syncProjectHubSelectionMode(){
 const host=$('#hubProjectList'),button=$('#hubProjectSelectionModeBtn'),bar=$('#hubProjectBulkbar');
 if(host)host.dataset.selectionMode=String(hubProjectSelectionModeActive);
 if(button){button.setAttribute('aria-pressed',String(hubProjectSelectionModeActive));button.textContent=hubProjectSelectionModeActive?'複数選択モードを終了':'複数選択モード';}
 if(bar)bar.hidden=!hubProjectSelectionModeActive;
}
"""
rep("function updateProjectHubBulkUi(",project_helper+"function updateProjectHubBulkUi(","project mode helper")
asset_helper="""function syncHubLibrarySelectionMode(){
 const host=$('#hubAssetGrid'),button=$('#hubLibrarySelectionModeBtn'),bar=$('#hubLibraryBulkbar');
 if(host)host.dataset.selectionMode=String(hubLibrarySelectionModeActive);
 if(button){button.setAttribute('aria-pressed',String(hubLibrarySelectionModeActive));button.textContent=hubLibrarySelectionModeActive?'複数選択モードを終了':'複数選択モード';}
 if(bar)bar.hidden=!hubLibrarySelectionModeActive;
}
"""
rep("function syncHubLibraryViewControls(){",asset_helper+"function syncHubLibraryViewControls(){","asset mode helper")
rep("if (bar) bar.hidden = selected.length === 0;","if (bar) bar.hidden = !hubProjectSelectionModeActive;","project bulkbar visibility")
rep("async function renderProjectHub(){","async function renderProjectHub(){\n syncProjectHubSelectionMode();","project render sync")
rep("async function renderHubLibrary(){","async function renderHubLibrary(){\n syncHubLibrarySelectionMode();","asset render sync")

folderMap="const folderMap=new Map(folders.map(f=>[f.id,getLibraryFolderPath(f.id,folders)]));"
folderPrep=folderMap+"""
  const flattenedFolders=flattenLibraryFolders(folders);
  const currentFolderForCards=folderFilter==='all'?'':folderFilter;
  const folderCards=(!query&&filter==='all'&&labelFilter==='all'&&folderFilter!=='unfiled')
   ?flattenedFolders.filter(folder=>String(folder.parentId||'')===String(currentFolderForCards)):[];
"""
rep(folderMap,folderPrep.rstrip(),"folder source")
oldSummary="$('#hubLibrarySummary').textContent="+chr(96)+"$"+"{filtered.length} / "+"$"+"{rows.length} 素材 · 動画 "+"$"+"{countBy('video')}"
newSummary="$('#hubLibrarySummary').textContent="+chr(96)+"$"+"{filtered.length} / "+"$"+"{rows.length} 素材 · フォルダー "+"$"+"{folderCards.length} · 動画 "+"$"+"{countBy('video')}"
rep(oldSummary,newSummary,"folder summary")

rs=s.index("async function renderHubLibrary(){")
e=s.index("  if(!filtered.length){",rs)
f=s.index("  const fragment=document.createDocumentFragment();",e)
if e<0 or f<0: raise RuntimeError("Unable to locate asset empty state.")
folderUI="""  const folderFragment=document.createDocumentFragment();
  for(const folder of folderCards){
   const assetCount=rows.filter(asset=>String(asset?.folderId||'')===String(folder.id)).length;
   const childCount=flattenedFolders.filter(child=>String(child.parentId||'')===String(folder.id)).length;
   const card=document.createElement('article');card.className='hub-project-folder-card hub-asset-folder-card';
   const button=document.createElement('button');button.type='button';button.className='hub-project-folder-open';button.dataset.openLibraryFolder=String(folder.id);
   const icon=document.createElement('span');icon.className='hub-project-folder-icon';icon.setAttribute('aria-hidden','true');icon.textContent='▱';
   const copy=document.createElement('span');copy.className='hub-project-folder-copy';
   const name=document.createElement('strong');name.textContent=String(folder.name||'名称未設定フォルダー');
   const detail=document.createElement('small');detail.textContent=assetCount+'素材 · '+childCount+'サブフォルダー';
   const arrow=document.createElement('span');arrow.className='hub-project-folder-chevron';arrow.setAttribute('aria-hidden','true');arrow.textContent='›';
   copy.append(name,detail);button.append(icon,copy,arrow);card.append(button);folderFragment.append(card);
  }
  if(folderFragment.childNodes.length)host.append(folderFragment);
  if(!filtered.length){
   if(!folderCards.length){
    const empty=document.createElement('div');empty.className='hub-empty';
    empty.textContent=query?'一致する素材がありません。':filter==='duplicates'?'重複候補は見つかりませんでした。':filter==='large'?'指定容量以上の素材はありません。':folderFilter!=='all'?'このフォルダーに素材はありません。':'素材はまだ登録されていません。「素材を追加」またはファイルのドラッグ＆ドロップで登録できます。';
    host.append(empty);
   }
   updateLibraryBulkUi([]);return true;
  }
  const fragment=document.createDocumentFragment();"""
s=s[:e]+folderUI+s[f+len("  const fragment=document.createDocumentFragment();"):]

projectLabel="$('#hubProjectLabelManageBtn')?.addEventListener('click',event=>openHubLabelManager('both',[],event.currentTarget));"
rep(projectLabel,projectLabel+"""
$('#hubProjectSelectionModeBtn')?.addEventListener('click',()=>{
 hubProjectSelectionModeActive=!hubProjectSelectionModeActive;
 if(!hubProjectSelectionModeActive)selectedProjectHubIds.clear();
 syncProjectHubSelectionMode();renderProjectHub();
});""","project selection listener")
assetLabel="$('#hubLibraryLabelManageBtn')?.addEventListener('click',event=>openHubLabelManager('both',[],event.currentTarget));"
rep(assetLabel,assetLabel+"""
$('#hubLibrarySelectionModeBtn')?.addEventListener('click',()=>{
 hubLibrarySelectionModeActive=!hubLibrarySelectionModeActive;
 if(!hubLibrarySelectionModeActive)selectedLibraryAssetIds.clear();
 syncHubLibrarySelectionMode();renderHubLibrary();
});
$('#hubLibraryToolsDetails')?.addEventListener('toggle',event=>{
 if(!event.currentTarget.open&&hubLibrarySelectionModeActive){
  hubLibrarySelectionModeActive=false;selectedLibraryAssetIds.clear();
  syncHubLibrarySelectionMode();renderHubLibrary();
 }
});""","asset selection listeners")

clickStart=s.index("$('#hubAssetGrid').addEventListener('click'")
clickEnd=s.index("$('#hubPreviewClose')",clickStart)
if clickStart<0 or clickEnd<0: raise RuntimeError("Unable to locate asset click delegation.")
clickBlock="""$('#hubAssetGrid').addEventListener('click',async event=>{
 const retry=event.target.closest('[data-retry-hub-library]');
 if(retry){hubLibraryInitialLoadDone=false;await renderHubLibrary();return;}
 const folder=event.target.closest('[data-open-library-folder]');
 if(folder){
  resetLibrarySelection();
  const filterSelect=$('#hubLibraryFolderFilter');
  if(filterSelect){filterSelect.value=folder.dataset.openLibraryFolder;filterSelect.dispatchEvent(new Event('change',{bubbles:true}));}
  return;
 }
 const preview=event.target.closest('[data-preview-asset]'),details=event.target.closest('[data-asset-details]'),add=event.target.closest('[data-add-asset-to-project]'),del=event.target.closest('[data-delete-library-asset]'),fav=event.target.closest('[data-toggle-asset-favorite]'),tags=event.target.closest('[data-edit-asset-tags]');
 if(fav)await toggleAssetFavorite(fav.dataset.toggleAssetFavorite);else if(tags)await editAssetTags(tags.dataset.editAssetTags);else if(details)await showAssetDetails(details.dataset.assetDetails);else if(preview)await previewHubAsset(preview.dataset.previewAsset);else if(add)await addLibraryAssetToProject(add.dataset.addAssetToProject);else if(del)await removeLibraryAsset(del.dataset.deleteLibraryAsset);
});
"""
s=s[:clickStart]+clickBlock+s[clickEnd:]

css="""<style id="tve-v3092-ui-unification">
#hubProjectList[data-selection-mode="false"] .hub-project-select{display:none}
#hubProjectList[data-selection-mode="true"] .hub-project-select{display:inline-flex}
#hubAssetGrid[data-selection-mode="false"] .hub-asset-select{display:none}
#hubAssetGrid[data-selection-mode="true"] .hub-asset-select{display:flex}
.hub-library-bulkbar[hidden]{display:none!important}
.hub-asset-grid[data-view-mode="list"] .hub-asset-folder-card{min-height:76px}
.hub-asset-grid[data-view-mode="list"] .hub-asset-folder-card .hub-project-folder-open{min-height:76px;padding:10px 12px}
.hub-asset-folder-card .hub-project-folder-open:hover{background:var(--panel2)}
.hub-asset-folder-card .hub-project-folder-open:focus-visible{outline:2px solid var(--accent);outline-offset:-3px}
</style>
"""
rep("</head>",css+"</head>","unification CSS")
for x in ("hubProjectSelectionModeBtn","hubLibrarySelectionModeBtn"):
    if s.count('id="'+x+'"')!=1: raise RuntimeError("Unexpected ID count: "+x)
if s.count("3.0.092")!=6: raise RuntimeError("Unexpected V3.0.092 version count.")
if "data-open-library-folder" not in s: raise RuntimeError("Folder card routing is missing.")

OUT.write_text(s,encoding="utf-8")
MARKER.unlink()
subprocess.run(["git","add",str(OUT.relative_to(ROOT)),str(MARKER.relative_to(ROOT))],cwd=ROOT,check=True)
if subprocess.run(["git","diff","--cached","--quiet"],cwd=ROOT).returncode==0:
    raise SystemExit("No generated files to commit.")
subprocess.run(["git","-c","user.name=github-actions[bot]","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com","commit","-m","Generate TextVideoEditer V3.0.092 unified management UI"],cwd=ROOT,check=True)
subprocess.run(["git","push","origin","HEAD:main"],cwd=ROOT,check=True)
print("Created "+OUT.name+" ("+str(len(s))+" characters).")
