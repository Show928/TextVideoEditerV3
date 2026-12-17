from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
INDEX = ROOT / "index.html"

OPEN_REPLACEMENT = r"""async function openRepositoryDatabase() {
  await ensureTveRestoreRecovery();
  if (!('indexedDB' in window)) throw new Error('IndexedDBを利用できません。');
  if (databasePromise) return databasePromise;

  // Cache the promise before calling indexedDB.open(). A synchronous SecurityError
  // must not be overwritten by the outer assignment after the Promise executor returns.
  let resolveOpening, rejectOpening;
  const openingPromise = new Promise((resolve, reject) => {
   resolveOpening = resolve;
   rejectOpening = reject;
  });
  databasePromise = openingPromise;

  let request, settled = false, blockedTimer = 0;
  const clearCache = () => {
   if (databasePromise === openingPromise) databasePromise = null;
  };
  const fail = error => {
   if (settled) return;
   settled = true;
   if (blockedTimer) clearTimeout(blockedTimer);
   clearCache();
   rejectOpening(error || new Error('共通管理DBを開けませんでした。'));
  };

  try {
   request = indexedDB.open(DATABASE_NAME, DATABASE_VERSION);
  } catch (error) {
   fail(error);
   return openingPromise;
  }

  request.onupgradeneeded = () => {
   const db = request.result;
   if (!db.objectStoreNames.contains('items')) {
    const store = db.createObjectStore('items', { keyPath: 'itemId' });
    store.createIndex('byType', 'itemType', { unique: false });
    store.createIndex('byFolder', 'folderId', { unique: false });
    store.createIndex('byFavorite', 'isFavorite', { unique: false });
    store.createIndex('byUpdatedAt', 'updatedAt', { unique: false });
    store.createIndex('byLegacyId', 'legacyId', { unique: false });
   }
   if (!db.objectStoreNames.contains('folders')) {
    const store = db.createObjectStore('folders', { keyPath: 'id' });
    store.createIndex('byParent', 'parentId', { unique: false });
   }
   if (!db.objectStoreNames.contains('labels')) {
    const store = db.createObjectStore('labels', { keyPath: 'id' });
    store.createIndex('byName', 'name', { unique: false });
   }
   if (!db.objectStoreNames.contains('links')) {
    const store = db.createObjectStore('links', { keyPath: 'id' });
    store.createIndex('byProject', 'projectItemId', { unique: false });
    store.createIndex('byAsset', 'assetItemId', { unique: false });
   }
   if (!db.objectStoreNames.contains('migrationRuns')) {
    const store = db.createObjectStore('migrationRuns', { keyPath: 'id' });
    store.createIndex('byStartedAt', 'startedAt', { unique: false });
   }
  };
  request.onsuccess = () => {
   const db = request.result;
   if (settled) { try { db.close(); } catch {} return; }
   settled = true;
   if (blockedTimer) clearTimeout(blockedTimer);
   db.onversionchange = () => {
    try { db.close(); } catch {}
    clearCache();
   };
   db.onclose = clearCache;
   resolveOpening(db);
  };
  request.onerror = () => fail(request.error || new Error('共通管理DBを開けませんでした。'));
  request.onblocked = () => {
   if (!blockedTimer) {
    blockedTimer = setTimeout(
     () => fail(new Error('共通管理DBが別タブで使用中のため開けませんでした。対象タブを閉じて再試行してください。')),
     12000
    );
   }
  };
  return openingPromise;
 }"""

LEGACY_BRIDGE = r"""
window.TextVideoEditerLegacyReadOnly = Object.freeze({
 readStore: async storeName => {
  const name = String(storeName);
  let db = null;
  try { db = await openDB(); } catch {}
  if (!db) return { ok: false, rows: [], reason: 'legacy-db-unavailable' };
  if (!db.objectStoreNames.contains(name)) return { ok: false, rows: [], reason: 'store-missing' };
  return new Promise(resolve => {
   let settled = false, timer = 0, rows = [];
   const finish = result => {
    if (settled) return;
    settled = true;
    if (timer) clearTimeout(timer);
    resolve(result);
   };
   timer = setTimeout(() => finish({ ok: false, rows: [], reason: 'read-timeout' }), 12000);
   try {
    const tx = db.transaction(name, 'readonly');
    const request = tx.objectStore(name).getAll();
    request.onsuccess = () => { rows = Array.isArray(request.result) ? request.result : []; };
    request.onerror = () => finish({ ok: false, rows: [], reason: 'request-error' });
    tx.oncomplete = () => finish({ ok: true, rows, reason: '' });
    tx.onerror = () => finish({ ok: false, rows: [], reason: 'transaction-error' });
    tx.onabort = () => finish({ ok: false, rows: [], reason: 'transaction-abort' });
   } catch (error) {
    finish({ ok: false, rows: [], reason: String(error?.message || 'read-failed') });
   }
  });
 },
 readKeys: async storeName => {
  const name = String(storeName);
  let db = null;
  try { db = await openDB(); } catch {}
  if (!db) return { ok: false, keys: [], reason: 'legacy-db-unavailable' };
  if (!db.objectStoreNames.contains(name)) return { ok: false, keys: [], reason: 'store-missing' };
  return new Promise(resolve => {
   let settled = false, timer = 0, keys = [];
   const finish = result => {
    if (settled) return;
    settled = true;
    if (timer) clearTimeout(timer);
    resolve(result);
   };
   timer = setTimeout(() => finish({ ok: false, keys: [], reason: 'read-timeout' }), 12000);
   try {
    const tx = db.transaction(name, 'readonly');
    const request = tx.objectStore(name).getAllKeys();
    request.onsuccess = () => { keys = Array.from(request.result || [], value => String(value)); };
    request.onerror = () => finish({ ok: false, keys: [], reason: 'request-error' });
    tx.oncomplete = () => finish({ ok: true, keys, reason: '' });
    tx.onerror = () => finish({ ok: false, keys: [], reason: 'transaction-error' });
    tx.onabort = () => finish({ ok: false, keys: [], reason: 'transaction-abort' });
   } catch (error) {
    finish({ ok: false, keys: [], reason: String(error?.message || 'read-failed') });
   }
  });
 },
 getProjectDocument: id => getProjectDocument(String(id))
});
"""

BACKUP_BRIDGE = r"""
window.TextVideoEditerBackupBridge = Object.freeze({
 create: options => exportFullApplicationBackup(options),
 validate: archive => validateFullBackupPackage(archive),
 download: (blob, filename) => downloadBlob(blob, filename)
});
"""

def require_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)

def main() -> None:
    if not APP.exists() or not INDEX.exists():
        raise RuntimeError("app HTML or index.html is missing")
    source = APP.read_text(encoding="utf-8")
    original_sha = hashlib.sha256(source.encode("utf-8")).hexdigest()

    if "window.TextVideoEditerLegacyReadOnly" in source:
        raise RuntimeError("read-only bridge already exists; refusing to apply twice")

    open_start = source.find("async function openRepositoryDatabase()")
    open_end = source.find("\n function readLegacyStore", open_start)
    if open_start < 0 or open_end < 0:
        raise RuntimeError("could not locate openRepositoryDatabase boundaries")
    source = source[:open_start] + OPEN_REPLACEMENT + source[open_end:]

    script_end = source.find("</script>", open_start)
    closure = source.rfind("\n})();", open_start, script_end)
    if script_end < 0 or closure < 0:
        raise RuntimeError("could not locate application IIFE closure")
    source = source[:closure] + "\n" + LEGACY_BRIDGE + "\n" + BACKUP_BRIDGE + source[closure:]

    source = require_once(
        source,
        "const pkg=await exportFullApplicationBackup({returnPackage:true,quiet:true});",
        "const pkg=await window.TextVideoEditerBackupBridge.create({returnPackage:true,quiet:true});",
        "backup package bridge"
    )
    source = require_once(
        source,
        "const verified=await validateFullBackupPackage(pkg.archive);",
        "const verified=await window.TextVideoEditerBackupBridge.validate(pkg.archive);",
        "backup validation bridge"
    )
    source = require_once(
        source,
        "downloadBlob(pkg.archive,pkg.filename);",
        "window.TextVideoEditerBackupBridge.download(pkg.archive,pkg.filename);",
        "backup download bridge"
    )

    migration_start = source.find("const TextVideoRepositoryMetadataMigration")
    migration_end = source.find("\nwindow.TextVideoEditerRepositoryMigration=", migration_start)
    if migration_start < 0 or migration_end < 0:
        raise RuntimeError("could not locate metadata migration module")
    migration = source[migration_start:migration_end]
    migration = require_once(
        migration,
        " const REPOSITORY = window.TextVideoEditerRepository;",
        " const REPOSITORY = window.TextVideoEditerRepository;\n const LEGACY = window.TextVideoEditerLegacyReadOnly;",
        "migration legacy API binding"
    )

    collect_start = migration.find(" async function collectSnapshot() {")
    collect_end = migration.find("\n function folderValidity", collect_start)
    if collect_start < 0 or collect_end < 0:
        raise RuntimeError("could not locate collectSnapshot boundaries")

    collect_replacement = r""" async function collectSnapshot() {
  if (!REPOSITORY) throw new Error('共通リポジトリ基盤が読み込まれていません。');
  if (!LEGACY || typeof LEGACY.readStore !== 'function' ||
      typeof LEGACY.readKeys !== 'function' ||
      typeof LEGACY.getProjectDocument !== 'function') {
   throw new Error('既存データの読み取り専用接続が利用できません。移行を中止しました。');
  }
  const [projectRead,assetRead,folderRead,linkRead,blobRead] = await Promise.all([
   LEGACY.readStore('projects'),
   LEGACY.readStore('assetLibrary'),
   LEGACY.readStore('assetFolders'),
   LEGACY.readStore('projectAssetLinks'),
   LEGACY.readKeys('blobs')
  ]);
  const projectFallback=localArray('textvideoediter.projectIndex.v2');
  const assetFallback=localArray('textvideoediter.assetLibraryIndex.v1');
  const folderFallback=localArray('textvideoediter.assetLibraryFolders.v1');
  if ((!projectRead.ok && !projectFallback.length) || (!assetRead.ok && !assetFallback.length)) throw new Error('プロジェクト一覧または素材一覧を読み取れません。IndexedDBと既存ローカル索引の両方を確認できないため、データ保護のため移行を中止しました。');
  const projectSource=projectRead.ok&&projectRead.rows.length?projectRead.rows:projectFallback;
  const assetSource=assetRead.ok&&assetRead.rows.length?assetRead.rows:assetFallback;
  const folderSource=folderRead.ok&&folderRead.rows.length?folderRead.rows:folderFallback;
  const linkSource=linkRead.ok?linkRead.rows:[];
  if (!blobRead.ok) throw new Error('素材Blobのキー一覧を確認できません。完全なデータ指紋を作成できないため移行を中止しました。');
  const issues=[];
  if (!projectRead.ok || (!projectRead.rows.length && projectFallback.length)) issues.push({level:'warning',code:'project-source-fallback',message:'プロジェクト一覧は既存のlocalStorage索引から読み取ります。IndexedDBの一覧との完全な同一性は別途確認してください。',count:1});
  if (!assetRead.ok || (!assetRead.rows.length && assetFallback.length)) issues.push({level:'warning',code:'asset-source-fallback',message:'素材一覧は既存のlocalStorage索引から読み取ります。IndexedDBの一覧との完全な同一性は別途確認してください。',count:1});
  if (!folderRead.ok && folderFallback.length===0) issues.push({level:'info',code:'folder-source-unavailable',message:'フォルダー一覧を読み取れません。フォルダーなしとして扱います。',count:1});
  if (!linkRead.ok) issues.push({level:'warning',code:'link-source-unavailable',message:'素材リンク索引を読み取れません。プロジェクト本文内の素材参照から関係を補います。',count:1});
  const p=uniqueById(projectSource,'project',issues), a=uniqueById(assetSource,'asset',issues), f=uniqueById(folderSource,'folder',issues);
  if (p.duplicates||a.duplicates||f.duplicates) throw new Error('ID重複が見つかったため移行を停止しました。読み取り検査の確認事項を先に解消してください。');
  const docs=new Map();
  for(let offset=0;offset<p.rows.length;offset+=16){
   const batch=p.rows.slice(offset,offset+16);
   const loaded=await Promise.all(batch.map(row=>LEGACY.getProjectDocument(row.id)));
   batch.forEach((row,index)=>docs.set(row.id,loaded[index]&&typeof loaded[index]==='object'?loaded[index]:null));
  }
  const assetIds=new Set(a.rows.map(row=>row.id));
  let missingProjectDocuments=0, embeddedRelations=0, orphanEmbeddedReferences=0;
  for(const doc of docs.values()){
   if(!doc){missingProjectDocuments++;continue;}
   for(const item of safeArray(doc.assets)) if(item?.id!=null){embeddedRelations++;if(!assetIds.has(asId(item.id)))orphanEmbeddedReferences++;}
  }
  if(missingProjectDocuments)issues.push({level:'warning',code:'project-document-missing',message:'プロジェクト本文を読み取れない項目が '+missingProjectDocuments+' 件あります。本文は変更せず、メタデータのみ「本文未確認」として登録します。',count:missingProjectDocuments});
  if(orphanEmbeddedReferences)issues.push({level:'warning',code:'embedded-asset-missing',message:'プロジェクト本文が参照する未登録素材が '+orphanEmbeddedReferences+' 件あります。該当リンクは共通管理へ登録しません。',count:orphanEmbeddedReferences});
  const fingerprintPayload={
   projects:p.rows.map(row=>({id:row.id,name:row.name,createdAt:row.createdAt,updatedAt:row.updatedAt,lastOpenedAt:row.lastOpenedAt,width:row.width,height:row.height,fps:row.fps,assetCount:row.assetCount,elementCount:row.elementCount,favorite:!!(row.favorite??row.isFavorite),folderId:asId(row.folderId),tags:tagNames(row.tags||row.labels).sort(),docAssets:safeArray(docs.get(row.id)?.assets).map(item=>asId(item?.id)).filter(Boolean).sort()})).sort((x,y)=>x.id.localeCompare(y.id)),
   assets:a.rows.map(row=>({id:row.id,name:row.name,type:row.type,mimeType:row.mimeType,size:row.size,addedAt:row.addedAt,updatedAt:row.updatedAt,duration:row.duration,width:row.width,height:row.height,folderId:row.folderId,tags:tagNames(row.tags).sort(),favorite:!!row.favorite,fingerprint:row.fingerprint})).sort((x,y)=>x.id.localeCompare(y.id)),
   folders:f.rows.map(row=>({id:row.id,name:row.name,parentId:row.parentId})).sort((x,y)=>x.id.localeCompare(y.id)),
   links:linkSource.map(row=>({projectId:asId(row?.projectId),assetId:asId(row?.assetId)})).sort((x,y)=>(x.projectId+'\0'+x.assetId).localeCompare(y.projectId+'\0'+y.assetId)),
   blobKeys:blobRead.keys.slice().sort()
  };
  const sourceFingerprint=hashText(JSON.stringify(fingerprintPayload));
  const blobKeys=new Set(blobRead.keys);
  return {
   sourceFingerprint, projects:p.rows, assets:a.rows, folders:f.rows, legacyLinks:linkSource, docs,
   sourceState:{projects:projectRead.ok&&projectRead.rows.length?'IndexedDB':projectFallback.length?'localStorage fallback':projectRead.ok?'IndexedDB (empty)':'unavailable',assets:assetRead.ok&&assetRead.rows.length?'IndexedDB':assetFallback.length?'localStorage fallback':assetRead.ok?'IndexedDB (empty)':'unavailable',folders:folderRead.ok&&folderRead.rows.length?'IndexedDB':folderFallback.length?'localStorage fallback':folderRead.ok?'IndexedDB (empty)':'unavailable',links:linkRead.ok?'IndexedDB':'project-document fallback',blobs:'IndexedDB keys'},
   blobInventoryAvailable:true,blobKeys,issues,
   counts:{projects:p.rows.length,projectDocuments:p.rows.length-missingProjectDocuments,missingProjectDocuments,assets:a.rows.length,folders:f.rows.length,legacyLinks:linkSource.length,embeddedRelations,orphanEmbeddedReferences}
  };
 }"""
    migration = migration[:collect_start] + collect_replacement + migration[collect_end:]
    source = source[:migration_start] + migration + source[migration_end:]

    if "await openDB()" in migration or "batch.map(row=>getProjectDocument(row.id))" in migration:
        raise RuntimeError("migration module still contains private-scope legacy DB calls")
    if "window.TextVideoEditerLegacyReadOnly" not in source:
        raise RuntimeError("read-only bridge was not inserted")
    if "window.TextVideoEditerBackupBridge" not in source:
        raise RuntimeError("backup bridge was not inserted")
    if "const pkg=await exportFullApplicationBackup({returnPackage:true,quiet:true});" in source:
        raise RuntimeError("migration UI still calls backup helper across script scope")
    if "databasePromise = openingPromise;" not in source:
        raise RuntimeError("cached promise assignment is missing")

    INDEX.write_text(source, encoding="utf-8")
    APP.write_text(source, encoding="utf-8")
    digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
    print(f"PATCHED_APP_SHA256={digest}")
    print(f"ORIGINAL_APP_SHA256={original_sha}")
    print(f"APP_BYTES={APP.stat().st_size}")
    print("index.html and versioned app HTML written from the same source")

if __name__ == "__main__":
    main()
