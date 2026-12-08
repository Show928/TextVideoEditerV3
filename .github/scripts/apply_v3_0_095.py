from pathlib import Path
import subprocess

ROOT = Path.cwd()
MARKER = ROOT / ".github/patches/v3.0.095.ready"
BASE = ROOT / "TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html"
OUTPUT = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"

if not MARKER.exists():
    print("No pending V3.0.095 release.")
    raise SystemExit(0)
if not BASE.exists() or OUTPUT.exists():
    raise SystemExit("V3.0.094 source is missing or V3.0.095 output already exists.")

source = BASE.read_text(encoding="utf-8")
if source.count("3.0.094") < 6:
    raise SystemExit("Unexpected V3.0.094 version-reference count; refusing to patch.")

def replace_once(value, old, new, label):
    count = value.count(old)
    if count != 1:
        raise RuntimeError(label + ": expected exactly one match, got " + str(count))
    return value.replace(old, new, 1)

old_state = """const projectLinkSyncTimers = new Map();
const projectLinkSyncPending = new Map();
const projectLinkSyncRunning = new Map();
const projectLinkSyncSignatures = new Map();
"""
new_state = """const projectLinkSyncTimers = new Map();
const projectLinkSyncRetryTimers = new Map();
const projectLinkSyncPending = new Map();
const projectLinkSyncRunning = new Map();
const projectLinkSyncSignatures = new Map();
const projectLinkSyncRetryAttempts = new Map();
const PROJECT_LINK_SYNC_MAX_RETRIES = 3;
const PROJECT_LINK_SYNC_RETRY_DELAYS = [400, 1200, 3000];

function clearProjectLinkSyncRetryTimer(id) {
 const timer = projectLinkSyncRetryTimers.get(id);
 if (timer) clearTimeout(timer);
 projectLinkSyncRetryTimers.delete(id);
}

function scheduleProjectLinkSyncRetry(id, prepared) {
 const attempts = projectLinkSyncRetryAttempts.get(id) || 0;
 if (attempts > PROJECT_LINK_SYNC_MAX_RETRIES) return false;
 if (projectLinkSyncRetryTimers.has(id)) return true;
 const delay = PROJECT_LINK_SYNC_RETRY_DELAYS[Math.max(0, attempts - 1)] || PROJECT_LINK_SYNC_RETRY_DELAYS[PROJECT_LINK_SYNC_RETRY_DELAYS.length - 1];
 const timer = setTimeout(() => {
  projectLinkSyncRetryTimers.delete(id);
  const latest = projectLinkSyncPending.get(id);
  if (!latest) return;
  if (latest.signature !== prepared.signature) {
   projectLinkSyncRetryAttempts.delete(id);
   if (!projectLinkSyncTimers.has(id) && !projectLinkSyncRunning.has(id)) {
    const nextTimer = setTimeout(() => {
     projectLinkSyncTimers.delete(id);
     void flushProjectLinkSync(id);
    }, 250);
    projectLinkSyncTimers.set(id, nextTimer);
   }
   return;
  }
  void flushProjectLinkSync(id);
 }, delay);
 projectLinkSyncRetryTimers.set(id, timer);
 return true;
}
"""

old_functions = """function scheduleProjectLinkSync(project) {
 const prepared = projectLinkSyncSnapshot(project);
 if (!prepared) return false;
 const id = prepared.snapshot.id;
 if (projectLinkSyncSignatures.get(id) === prepared.signature && !projectLinkSyncPending.has(id)) return false;
 projectLinkSyncPending.set(id, prepared);
 if (projectLinkSyncTimers.has(id)) clearTimeout(projectLinkSyncTimers.get(id));
 if (projectLinkSyncRunning.has(id)) return true;
 const timer = setTimeout(() => {
  projectLinkSyncTimers.delete(id);
  void flushProjectLinkSync(id);
 }, 1200);
 projectLinkSyncTimers.set(id, timer);
 return true;
}

async function flushProjectLinkSync(projectId) {
 const id = String(projectId || '');
 if (!id) return {ok:true,skipped:true};
 if (projectLinkSyncTimers.has(id)) {
  clearTimeout(projectLinkSyncTimers.get(id));
  projectLinkSyncTimers.delete(id);
 }
 if (projectLinkSyncRunning.has(id)) return projectLinkSyncRunning.get(id);
 const prepared = projectLinkSyncPending.get(id);
 if (!prepared) return {ok:true,skipped:true};
 projectLinkSyncPending.delete(id);
 const task = (async () => {
  const result = await syncProjectLinks(prepared.snapshot);
  if (result.ok && result.active !== false) projectLinkSyncSignatures.set(id, prepared.signature);
  else if (!result.ok && !projectLinkSyncPending.has(id)) {
   projectLinkSyncPending.set(id, prepared);
   try { OperationDiagnostics?.error?.('editor-common-project-links', new Error(result.reason || 'Common project links were not synchronized'), {projectId:id}); } catch {}
  }
  return result;
 })();
 projectLinkSyncRunning.set(id, task);
 try {
  return await task;
 } finally {
  if (projectLinkSyncRunning.get(id) === task) projectLinkSyncRunning.delete(id);
  const newer = projectLinkSyncPending.get(id);
  if (newer && newer.signature !== prepared.signature && !projectLinkSyncTimers.has(id)) {
   const timer = setTimeout(() => {
    projectLinkSyncTimers.delete(id);
    void flushProjectLinkSync(id);
   }, 250);
   projectLinkSyncTimers.set(id, timer);
  }
 }
}
"""
new_functions = """function scheduleProjectLinkSync(project) {
 const prepared = projectLinkSyncSnapshot(project);
 if (!prepared) return false;
 const id = prepared.snapshot.id;
 const pending = projectLinkSyncPending.get(id);
 if (pending && pending.signature !== prepared.signature) {
  clearProjectLinkSyncRetryTimer(id);
  projectLinkSyncRetryAttempts.delete(id);
 } else if (pending && pending.signature === prepared.signature && projectLinkSyncRetryTimers.has(id)) {
  return true;
 } else if (pending && pending.signature === prepared.signature &&
  (projectLinkSyncRetryAttempts.get(id) || 0) > PROJECT_LINK_SYNC_MAX_RETRIES &&
  !projectLinkSyncRunning.has(id)) {
  projectLinkSyncRetryAttempts.delete(id);
 }
 if (projectLinkSyncSignatures.get(id) === prepared.signature && !pending) return false;
 projectLinkSyncPending.set(id, prepared);
 if (projectLinkSyncRunning.has(id)) return true;
 if (projectLinkSyncRetryTimers.has(id)) return true;
 if (projectLinkSyncTimers.has(id)) clearTimeout(projectLinkSyncTimers.get(id));
 const timer = setTimeout(() => {
  projectLinkSyncTimers.delete(id);
  void flushProjectLinkSync(id);
 }, 1200);
 projectLinkSyncTimers.set(id, timer);
 return true;
}

async function flushProjectLinkSync(projectId) {
 const id = String(projectId || '');
 if (!id) return {ok:true,skipped:true};
 if (projectLinkSyncTimers.has(id)) {
  clearTimeout(projectLinkSyncTimers.get(id));
  projectLinkSyncTimers.delete(id);
 }
 clearProjectLinkSyncRetryTimer(id);
 if (projectLinkSyncRunning.has(id)) return projectLinkSyncRunning.get(id);
 const prepared = projectLinkSyncPending.get(id);
 if (!prepared) return {ok:true,skipped:true};
 projectLinkSyncPending.delete(id);
 const task = (async () => {
  const result = await syncProjectLinks(prepared.snapshot);
  if (result.ok) {
   if (result.active !== false) projectLinkSyncSignatures.set(id, prepared.signature);
   const latest = projectLinkSyncPending.get(id);
   if (latest && latest.signature === prepared.signature) projectLinkSyncPending.delete(id);
   projectLinkSyncRetryAttempts.delete(id);
  } else {
   const latest = projectLinkSyncPending.get(id);
   if (!latest || latest.signature === prepared.signature) {
    const retryPrepared = latest || prepared;
    if (!latest) projectLinkSyncPending.set(id, prepared);
    const attempts = (projectLinkSyncRetryAttempts.get(id) || 0) + 1;
    projectLinkSyncRetryAttempts.set(id, attempts);
    const error = new Error(result.reason || 'Common project links were not synchronized');
    try {
     OperationDiagnostics?.error?.(
      attempts <= PROJECT_LINK_SYNC_MAX_RETRIES ? 'editor-common-project-links-retry' : 'editor-common-project-links-retry-exhausted',
      error,
      {projectId:id,attempts,maxAttempts:PROJECT_LINK_SYNC_MAX_RETRIES + 1}
     );
    } catch {}
    if (attempts <= PROJECT_LINK_SYNC_MAX_RETRIES) scheduleProjectLinkSyncRetry(id, retryPrepared);
   } else {
    projectLinkSyncRetryAttempts.delete(id);
   }
  }
  return result;
 })();
 projectLinkSyncRunning.set(id, task);
 try {
  return await task;
 } finally {
  if (projectLinkSyncRunning.get(id) === task) projectLinkSyncRunning.delete(id);
  const newer = projectLinkSyncPending.get(id);
  if (newer && newer.signature !== prepared.signature &&
   !projectLinkSyncTimers.has(id) && !projectLinkSyncRetryTimers.has(id)) {
   projectLinkSyncRetryAttempts.delete(id);
   const timer = setTimeout(() => {
    projectLinkSyncTimers.delete(id);
    void flushProjectLinkSync(id);
   }, 250);
   projectLinkSyncTimers.set(id, timer);
  }
 }
}
"""

source = BASE.read_text(encoding="utf-8")
source = replace_once(source, old_state, new_state, "project link sync state")
source = replace_once(source, old_functions, new_functions, "project link sync retry controller")
source = source.replace("3.0.094", "3.0.095")
required = [
    "PROJECT_LINK_SYNC_MAX_RETRIES = 3",
    "PROJECT_LINK_SYNC_RETRY_DELAYS = [400, 1200, 3000]",
    "projectLinkSyncRetryTimers",
    "editor-common-project-links-retry-exhausted"
]
missing = [item for item in required if item not in source]
if missing:
    raise SystemExit("V3.0.095 retry controller is incomplete: " + ", ".join(missing))

OUTPUT.write_text(source, encoding="utf-8")
(ROOT / "index.html").write_text(source, encoding="utf-8")

release_dir = ROOT / "docs/releases/V3.0.095"
release_dir.mkdir(parents=True, exist_ok=True)
(release_dir / "implementation-plan.md").write_text("""# TextVideoEditer V3.0.095 実装計画

## 目的
V3.0.094で確認された、共通プロジェクトリンクのIndexedDB書き込み失敗時に同じスナップショットが自動再試行されない経路を修正する。

## 実装
- 同期失敗時に同じプロジェクトスナップショットを保留キューへ残す。
- 初回失敗後、400ms・1,200ms・3,000msの段階的バックオフで最大3回再試行する（初回を含め最大4回）。
- 新しい編集スナップショットが来た場合は古い再試行タイマーを解除し、新しい状態を優先する。
- 再試行成功時は保留スナップショットと試行回数をクリアする。
- 上限到達時は無限ループを避け、保留データを保持して診断ログに記録する。
- 上限到達後の新しい編集または明示flushによって再送できるようにする。
- 同期失敗時も従来の本文・素材Blob・autosave・recovery保存経路は置き換えない。

## データ保護
- 既存DBのスキーマ・Store・キーは変更しない。
- 本番DBや実ユーザーデータを使った試験・移行は実施しない。
- CIの新規一時Chromiumプロファイルにのみテストデータを作る。

## 受け入れ試験
- 一度のtransaction abort後に自動再試行が成功すること。
- 継続的なtransaction abort時は初回を含め4回で停止すること。
- 上限到達時も保留スナップショットが残り、障害解除後の明示flushで回復できること。
- JavaScript例外が発生しないこと。
""", encoding="utf-8")
(release_dir / "development-rules.md").write_text("""# TextVideoEditer V3.0.095 開発継続ルール

- GitHubは main へ直接コミットし、ブランチは作成しない。
- index.html は常に最新バージョン別HTMLと同一内容にする。
- 既存DBスキーマ、Object Store、プロジェクト本文、素材Blob、autosave、recoveryを変更しない。
- 共通links同期は管理用メタデータだけを対象にする。
- 書き込み失敗時は上限付きバックオフを使い、保留データを消さない。
- 再試行上限後は無限ループを避け、診断ログを残す。新しい編集・明示flushで再送できる。
- テストは新規一時ブラウザープロファイルとダミーデータだけを使い、終了時に破棄する。
- 静的検査、障害注入、ブラウザー試験、実データ移行の結果を区別して記録する。
""", encoding="utf-8")

status_path = ROOT / "docs/current/status.md"
status = status_path.read_text(encoding="utf-8")
status += """

## V3.0.095 同期失敗時の再試行（実装・CI検証中）

- 共通links同期の失敗時に、同じスナップショットを保持して段階的に再試行する制御を追加。
- 初回を含む最大4回で自動試行を止め、保留データを残す。
- 失敗注入によるChromium受け入れ試験を追加。実行結果はCI完了後に追記する。
- 既存DBスキーマ、プロジェクト本文、素材Blob、自動保存、復旧データは変更しない。
"""
status_path.write_text(status, encoding="utf-8")
MARKER.unlink()

validation = subprocess.run(["python3", ".github/scripts/validate_site.py"], cwd=ROOT, text=True, capture_output=True)
if validation.returncode:
    raise SystemExit("V3.0.095 static validation failed:\n" + validation.stdout + "\n" + validation.stderr)

subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
    raise SystemExit("V3.0.095 generated no staged changes.")
subprocess.run([
    "git", "-c", "user.name=github-actions[bot]",
    "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
    "commit", "-m", "Generate TextVideoEditer V3.0.095 bounded sync retry"
], cwd=ROOT, check=True)
subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=ROOT, check=True)
print("V3.0.095 created, versioned app and index.html synchronized.")
print(validation.stdout.strip())
