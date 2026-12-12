from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, shutil, tempfile, threading, time

from playwright.sync_api import sync_playwright

ROOT = Path.cwd()
SOURCE = ROOT / "TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html"
RESULTS = ROOT / "test-results"
RESULTS.mkdir(exist_ok=True)
REPORT = RESULTS / "V3.0.095_db_open_recovery.json"

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def start_server(root):
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(root), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/"

def main():
    report = {"tests": [], "errors": [], "cleanup": {}}
    temp = Path(tempfile.mkdtemp(prefix="v3095-db-open-"))
    webroot = temp / "web"
    profile = temp / "profile"
    webroot.mkdir()
    app = SOURCE.read_text(encoding="utf-8")
    marker = "const DATABASE_VERSION = 1;"
    if app.count(marker) != 1:
        raise RuntimeError("expected exactly one repository DB version marker")
    (webroot / "index.html").write_text(app.replace(marker, "const DATABASE_VERSION = 2;"), encoding="utf-8")
    (webroot / "blocker.html").write_text("<!doctype html><title>IndexedDB blocker</title>", encoding="utf-8")
    server, origin = start_server(webroot)

    def check(name, ok, detail=""):
        report["tests"].append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS" if ok else "FAIL") + " | " + name + " | " + str(detail), flush=True)
        if not ok:
            report["errors"].append(name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch_persistent_context(
                str(profile), headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.add_init_script("""(() => {
              const nativeOpen = IDBFactory.prototype.open;
              window.__dbOpenFaultEnabled = true;
              IDBFactory.prototype.open = function(dbName, ...args) {
                if (window.__dbOpenFaultEnabled && dbName === 'TextVideoEditerRepository') {
                  const request = {error: new DOMException('synthetic persistent open denial', 'SecurityError'),
                    onerror: null, onsuccess: null, onupgradeneeded: null, onblocked: null};
                  setTimeout(() => request.onerror?.(new Event('error')), 0);
                  return request;
                }
                return nativeOpen.call(this, dbName, ...args);
              };
            })();""")
            page.goto(origin, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("!!window.TextVideoEditerRepository", timeout=30000)
            page.wait_for_timeout(1500)
            check("V3.0.095 test-copy app booted", page.title() != "", page.title())

            # Permanent synchronous open failure: verify rejection clears the cached promise.
            failed = page.evaluate("""async () => {
              let rejected = false, name = '', message = '';
              try { await window.TextVideoEditerRepository.open(); }
              catch (error) { rejected = true; name = error.name; message = error.message; }
              return {rejected, name, message};
            }""")
            check("permanent open denial is surfaced as SecurityError", failed["rejected"] and failed["name"] == "SecurityError", failed)
            recovered = page.evaluate("""async () => {
              window.__dbOpenFaultEnabled = false;
              const db = await window.TextVideoEditerRepository.open();
              const result = {name: db.name, version: db.version, stores: [...db.objectStoreNames]};
              db.close();
              return result;
            }""")
            check("retry after permanent open denial succeeds", recovered["name"] == "TextVideoEditerRepository" and recovered["version"] == 2, recovered)
            check("recovered repository contains required stores", all(x in recovered["stores"] for x in ["items","folders","labels","links","migrationRuns"]), recovered["stores"])

            # A separate fresh profile reproduces a blocked version upgrade and retry.
            browser.close()
            shutil.rmtree(profile, ignore_errors=True)
            profile2 = temp / "blocked-profile"
            ctx = p.chromium.launch_persistent_context(
                str(profile2), headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
            )
            blocker = ctx.new_page()
            blocker.goto(origin + "blocker.html", wait_until="domcontentloaded", timeout=60000)
            blocker.wait_for_function("!!window.indexedDB", timeout=10000)
            blocker_result = blocker.evaluate("""async () => {
              const req = indexedDB.open('TextVideoEditerRepository', 1);
              const db = await new Promise((resolve, reject) => {
                req.onupgradeneeded = () => {
                  const d = req.result;
                  for (const [name, keyPath] of [['items','itemId'],['folders','id'],['labels','id'],['links','id'],['migrationRuns','id']]) {
                    if (!d.objectStoreNames.contains(name)) d.createObjectStore(name, {keyPath});
                  }
                };
                req.onsuccess = () => resolve(req.result);
                req.onerror = () => reject(req.error);
              });
              window.__blockedDb = db;
              return {name: db.name, version: db.version};
            }""")
            check("blocker holds repository DB v1", blocker_result["version"] == 1, blocker_result)
            app_page = ctx.new_page()
            app_page.on("pageerror", lambda error: page_errors.append(str(error)))
            app_page.goto(origin, wait_until="domcontentloaded", timeout=60000)
            app_page.wait_for_function("!!window.TextVideoEditerRepository", timeout=30000)
            start = time.time()
            blocked = app_page.evaluate("""async () => {
              let rejected = false, name = '', message = '';
              try { await window.TextVideoEditerRepository.open(); }
              catch (error) { rejected = true; name = error.name; message = error.message; }
              return {rejected, name, message};
            }""")
            elapsed = time.time() - start
            check("blocked upgrade returns explicit user-facing error", blocked["rejected"] and "別タブで使用中" in blocked["message"], {"elapsedSeconds": round(elapsed,2), **blocked})
            blocker.evaluate("window.__blockedDb.close(); window.__blockedDb = null;")
            retried = app_page.evaluate("""async () => {
              const db = await window.TextVideoEditerRepository.open();
              const value = {name: db.name, version: db.version, stores: [...db.objectStoreNames]};
              db.close();
              return value;
            }""")
            check("retry after blocker closes succeeds", retried["name"] == "TextVideoEditerRepository" and retried["version"] == 2, retried)
            check("blocked recovery preserves required schema", all(x in retried["stores"] for x in ["items","folders","labels","links","migrationRuns"]), retried["stores"])
            check("no uncaught page errors", not page_errors, page_errors)
            ctx.close()
    except Exception as error:
        report["errors"].append(str(error))
        print("ERROR | " + repr(error), flush=True)
    finally:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        shutil.rmtree(temp, ignore_errors=True)
        report["cleanup"] = {"temporaryProfileAndWebrootDeleted": not temp.exists(), "serverClosed": True}
    report["passed"] = sum(1 for row in report["tests"] if row["passed"])
    report["total"] = len(report["tests"])
    report["failed"] = report["total"] - report["passed"]
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if report["failed"] or report["errors"] or not report["cleanup"]["temporaryProfileAndWebrootDeleted"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
