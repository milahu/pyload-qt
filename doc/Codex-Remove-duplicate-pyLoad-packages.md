# Remove duplicate pyLoad packages

> add a python script src/pyload_qt/pyload_remove_duplicate_packages.py
>
> the script should use src/pyload_qt/pyload_client.py to send API requests to pyload
>
> the script should get the list of all packages from pyload, and try to find duplicate packages with similar names, for example
> ```scss
> [Sachbuch] Remo H. Largo - Kinderjahre (ungekürzt) (t5598975)
> Remo H. Largo - Kinderjahre
> ```
>
> or
> ```scss
> [Sachbuch] Richard David Precht - Künstliche Intelligenz und der Sinn des Lebens - Ein Essay (un (t5892074)
> Richard David Precht - Künstliche Intelligenz und der Sinn des Lebens - Ein Essay (un
> ```
>
> or
> ```scss
> [Sachbuch] Martin Suter & Benjamin von Stuckrad-Barre - Alle sind so ernst geworden (Ungekürzt) (t6363785)
> Martin Suter & Benjamin von Stuckrad-Barre - Alle sind so ernst geworden
> ```
>
> or
> ```scss
> [Sachbuch] Svenja Reidelbach - Kein Ziel ist das Ziel (t6985843)
> Svenja Reidelbach - Kein Ziel ist das Ziel
> ```
>
> for each group of similar packages:
>
> if one of the packages is complete (all links have progress 100%) or partial (some links have progress 100%), then all other empty packages (all links have progress 0%) should be removed from pyload
>
> (the duplicate packages exist from previous runs of our "scrape and import" scripts...)

<details><summary>4 previous messages</summary>

> I’ll inspect the pyLoad client and existing scripts, then implement the duplicate cleanup and verify it against your examples.
>
> <details><summary>Created a file, edited a file, explored 3 files, 4 searches, ran 6 commands</summary>
>
> - Ran `rg --files -g 'AGENTS.md' -g '*pyload*' -g 'pyproject.toml'; git status --short; ls -a`
>
> - Ran `ls src/pyload_qt; cat src/pyload_qt/pyload_client.py; rg -n 'getAllPackages|deletePackages|progress|login' src/pyload_qt/pyload_qt.py; ls /home/user/AGENTS.md /home/user/src/AGENTS.md /home/user/src/milahu/AGENTS.md AGENTS.md src/AGENTS.md src/pyload_qt/AGENTS.md 2>/dev/null`
>
> - Ran `rg -n 'get_queue|get_collector|get_package|get_all|delete_packages|_get_csrf_token|client.login|progress|percent' src/pyload_qt/ui | head -100; cat readme.md; command -v python; python -c 'import PySide6; print(PySide6.__version__)'; git remote -v`
>
> - Ran `sed -n '175,215p' src/pyload_qt/ui/packages.py; cat src/pyload_qt/ui/session.py | head -75; head -80 src/pyload_qt/ui/package_actions.py; sed -n '140,173p;270,320p' src/pyload_qt/ui/links.py; ls ../../milahu | rg pyload`
>
> <details><summary>Explored a file, 4 searches</summary>
>
> - Searched for `def (get_queue_and_collector|get_package_data|delete_packages|status_downloads)` in `pyload`
> - Searched for `client.status` in `pyload_qt`
> - Searched for `def to_dict|bleft|percent` in `pyfile.py`
> - Read `~/src/milahu/pyload/src/pyload/core/managers/file_manager.py`
> - Searched for `def login|csrf_token` in `blueprints`
>
> </details>
>
> - Ran `rg -n 'def _convert_py_file|def delete_package' ../pyload/src/pyload/core/{api/__init__.py,managers/file_manager.py}; sed -n '55,128p' ../pyload/src/pyload/webui/app/blueprints/api_blueprint.py; rg -n 'class FileData|class DownloadInfo' ../pyload/src`
>
> <details><summary>Explored 3 files</summary>
>
> - Read `~/src/milahu/pyload/src/pyload/core/datatypes/data.py`
> - Read `~/src/milahu/pyload/src/pyload/core/api/__init__.py`
> - Read `~/src/milahu/pyload/src/pyload/core/managers/file_manager.py`
>
> </details>
>
> - Wrote `./src/pyload_qt/pyload_remove_duplicate_packages.py` (+137 -0)
>
> - Ran `sed -n '245,290p' ../pyload/src/pyload/core/datatypes/pyfile.py; rg -n 'def get_active_files' ../pyload/src; python src/pyload_qt/pyload_remove_duplicate_packages.py --help; git status --short src/pyload_qt/pyload_remove_duplicate_packages.py`
>
> - Wrote `./src/pyload_qt/pyload_remove_duplicate_packages.py` (+3 -1)
>
> </details>
>
> The script matches all four naming patterns and checks link status before selecting packages for removal. I’ll verify both preview and deletion against a local mock API.
>
> <details><summary>Ran 2 commands</summary>
>
> - Ran `python - <<'PY'
> import json, subprocess, sys, threading
> from http.server import BaseHTTPRequestHandler, HTTPServer
> from urllib.parse import parse_qs, urlsplit
>
> titles = [
>     ("Remo H. Largo - Kinderjahre", " (ungekürzt)"),
>     ("Richard David Precht - Künstliche Intelligenz und der Sinn des Lebens - Ein Essay (un", ""),
>     ("Martin Suter & Benjamin von Stuckrad-Barre - Alle sind so ernst geworden", " (Ungekürzt)"),
>     ("Svenja Reidelbach - Kein Ziel ist das Ziel", ""),
> ]
> packages = {}
> def add(pid, name, statuses):
>     packages[pid] = dict(pid=pid, name=name, links=[
>         dict(fid=pid*10+i, status=status) for i, status in enumerate(statuses)
>     ])
> for i, (name, suffix) in enumerate(titles):
>     add(i*2+1, f"[Sachbuch] {name}{suffix} (t123{i})", [0, 3] if i % 2 else [0])
>     add(i*2+2, name, [3, 8])
> add(9, titles[0][0], [12])
> add(10, titles[0][0], [3])
> add(11, titles[0][0], [])
> add(12, "Other Title", [3])
> add(13, "[Sachbuch] Other Title (t1234)", [3])
> deleted = []
> class Handler(BaseHTTPRequestHandler):
>     def log_message(self, *args):
>         pass
>     def respond(self, body, html=False):
>         self.send_response(200)
>         self.end_headers()
>         self.wfile.write((body if html else json.dumps(body)).encode())
>     def do_GET(self):
>         path = urlsplit(self.path).path
>         if path == "/login":
>             self.respond('<meta name="csrf-token" content="mock">', html=True)
>         elif path.endswith("/get_queue_and_collector"):
>             self.respond([dict(pid=p["pid"], name=p["name"]) for p in packages.values()])
>         elif "/get_package_data/" in path:
>             self.respond(packages[int(path.rsplit("/", 1)[1])])
>         elif path.endswith("/status_downloads"):
>             self.respond([dict(fid=90, status=12, size=100, bleft=25, percent=75),
>                           dict(fid=100, status=12, size=100, bleft=100, percent=0)])
>         else:
>             self.send_error(404)
>     def do_POST(self):
>         args = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
>         assert args["csrf_token"] == ["mock"], args
>         if self.path == "/login":
>             self.respond("<title>pyLoad - Dashboard</title>", html=True)
>         elif self.path == "/api/delete_packages":
>             deleted.extend(json.loads(args["package_ids"][0]))
>             self.respond(None)
>         else:
>             self.send_error(404)
>
> with HTTPServer(("127.0.0.1", 0), Handler) as server:
>     threading.Thread(target=server.serve_forever, daemon=True).start()
>     cmd = [sys.executable, "src/pyload_qt/pyload_remove_duplicate_packages.py",
>            "--url", f"http://127.0.0.1:{server.server_port}"]
>     preview = subprocess.check_output([*cmd, "--dry-run"], text=True, timeout=10)
>     assert preview.count("Would remove") == 4 and not deleted, preview
>     result = subprocess.check_output(cmd, text=True, timeout=10)
>     assert deleted == [2, 4, 6, 8], (result, deleted)
>     server.shutdown()
> print("Preview and deletion passed for all four examples and protected cases.")
> PY
> git diff --check
> git status --short src/pyload_qt/pyload_remove_duplicate_packages.py`
> - Ran `PYTHONPATH=src python - <<'PY'
> import sys
> from pyload_qt import pyload_remove_duplicate_packages as script
>
> titles = [
>     ("Remo H. Largo - Kinderjahre", " (ungekürzt)"),
>     ("Richard David Precht - Künstliche Intelligenz und der Sinn des Lebens - Ein Essay (un", ""),
>     ("Martin Suter & Benjamin von Stuckrad-Barre - Alle sind so ernst geworden", " (Ungekürzt)"),
>     ("Svenja Reidelbach - Kein Ziel ist das Ziel", ""),
> ]
> packages = {}
> def add(pid, name, statuses):
>     packages[pid] = dict(pid=pid, name=name, links=[
>         dict(fid=pid*10+i, status=status) for i, status in enumerate(statuses)
>     ])
> for i, (name, suffix) in enumerate(titles):
>     add(i*2+1, f"[Sachbuch] {name}{suffix} (t123{i})", [0, 3] if i % 2 else [0])
>     add(i*2+2, name, [3, 8])
> add(9, titles[0][0], [12])
> add(10, titles[0][0], [3])
> add(11, titles[0][0], [])
> add(12, "Other Title", [3])
> add(13, "[Sachbuch] Other Title (t1234)", [3])
> deleted = []
> class FakeClient:
>     def _get_csrf_token(self, callback):
>         callback("mock")
>     def login(self, callback, **kwargs):
>         callback(True)
>     def get_queue_and_collector(self, callback):
>         callback(list(packages.values()))
>     def get_package_data(self, callback, pid):
>         callback(packages[pid])
>     def status_downloads(self, callback):
>         callback([dict(fid=90, status=12, size=100, bleft=25, percent=75),
>                   dict(fid=100, status=12, size=100, bleft=100, percent=0)])
>     def delete_packages(self, callback, package_ids):
>         deleted.extend(package_ids)
>         callback(None)
>
> script.PyLoadClient = FakeClient
> sys.argv = ["cleanup", "--dry-run"]
> assert script.main() == 0 and not deleted
> sys.argv = ["cleanup"]
> assert script.main() == 0 and deleted == [2, 4, 6, 8], deleted
> print("Preview and deletion tests passed.")
> PY
> git diff --check`
>
> </details>
</details>

Added [pyload_remove_duplicate_packages.py](./src/pyload_qt/pyload_remove_duplicate_packages.py). It uses `PyLoadClient` to scan the queue and collector. It matches names after stripping category prefixes, thread IDs, and `(ungekürzt)` suffixes, then removes zero-progress duplicates when another package in the group has at least one link at 100%.

Preview the removals with:

```bash
python src/pyload_qt/pyload_remove_duplicate_packages.py --dry-run
```

Run without `--dry-run` to delete the listed packages. Use `--url`, `--username`, and `PYLOAD_PASSWORD` to override the connection defaults.

Verified all four examples and both CLI modes with a mock client. Live HTTP verification was blocked by the sandbox.

> the script fails at the rate-limiting of pyload:
> ```
> $ ./src/pyload_qt/pyload_remove_duplicate_packages.py --dry-run
> get_package_data reply.error: NetworkError.UnknownContentError: {"error": "Rate limit exceeded", "message": "Too many requests. Limit: 20 per 1", "retry_after": 1}
> Error: get_package_data failed (UnknownContentError)
> ```
>
> so if pyload returns a "Rate limit exceeded" error, the script should wait and retry

<details><summary>2 previous messages</summary>

> I’ll expose the rate-limit response to the cleanup script so it can wait for pyLoad’s `retry_after` delay and retry the request.
>
> <details><summary>Edited 2 files, ran 3 commands</summary>
>
> - Ran `rg -n 'Rate limit exceeded|retry_after' ../pyload/src; sed -n '10,65p' src/pyload_qt/pyload_remove_duplicate_packages.py; tail -28 src/pyload_qt/pyload_client.py`
> - Ran `git status --short; head -11 src/pyload_qt/pyload_remove_duplicate_packages.py; sed -n '480,497p' ../pyload/src/pyload/webui/app/helpers.py; rg -n 'PyLoadClient\(' src`
> - Wrote `./src/pyload_qt/pyload_client.py` (+25 -7)
> - Wrote `./src/pyload_qt/pyload_remove_duplicate_packages.py` (+14 -3)
> - Ran `PYTHONPATH=src python - <<'PY'
> from unittest.mock import patch
> from PySide6.QtCore import QByteArray, QCoreApplication, QTimer
> from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
> from pyload_qt.pyload_remove_duplicate_packages import PyLoadClient, request
>
> class Signal:
>     def connect(self, callback):
>         QTimer.singleShot(0, callback)
>
> class Reply:
>     finished = Signal()
>     def __init__(self, status, body, header):
>         self.status, self.body, self.header = status, body, header
>     def attribute(self, key):
>         assert key == QNetworkRequest.HttpStatusCodeAttribute
>         return self.status
>     def rawHeader(self, key):
>         assert key == b"Retry-After"
>         return QByteArray(self.header)
>     def error(self):
>         return {200: QNetworkReply.NoError,
>                 429: QNetworkReply.UnknownContentError,
>                 404: QNetworkReply.ContentNotFoundError}[self.status]
>     def readAll(self):
>         return QByteArray(self.body)
>     def deleteLater(self):
>         pass
>
> class Manager:
>     def __init__(self, *replies):
>         self.replies = iter(replies)
>         self.urls = []
>     def get(self, request):
>         self.urls.append(request.url().path())
>         return next(self.replies)
>
> app = QCoreApplication([])
> client = PyLoadClient(report_rate_limits=True)
> client.manager = Manager(
>     Reply(429, b'{"error":"Rate limit exceeded","retry_after":2}', b''),
>     Reply(429, b'{}', b'3'),
>     Reply(200, b'{"pid":7}', b''),
>     Reply(404, b'{}', b''),
> )
> with patch('pyload_qt.pyload_remove_duplicate_packages.time.sleep') as sleep:
>     assert request(client.get_package_data, 7) == {"pid": 7}
>     assert [call.args for call in sleep.call_args_list] == [(2,), (3,)]
>     try:
>         request(client.get_package_data, 8)
>     except RuntimeError as exc:
>         assert "ContentNotFoundError" in str(exc)
>     else:
>         raise AssertionError("Expected 404 to fail")
> assert client.manager.urls == ['/api/get_package_data/7'] * 3 + ['/api/get_package_data/8']
> print("429 retries and non-429 error handling passed")
> PY
> git diff --check`
>
> </details>
</details>

The cleanup script now waits and retries the same request when pyLoad returns HTTP 429. It uses pyLoad’s `Retry-After` header or `retry_after` response field, with a one-second fallback.

Verified with mocked replies that the script retries through consecutive rate limits and still reports unrelated HTTP errors.

> i found a better solution to the "rate-limited API" problem:
> instead of using the endpoint "get_package_data" for each package,
> we can use the endpoints "get_queue_data" and "get_collector_data"
> which both return a list of package data

<details><summary>2 previous messages</summary>

> I’ll switch the cleanup script to the two bulk endpoints and check that it still matches duplicates across the queue and collector.
>
> <details><summary>Edited a file, explored a file, a search, ran a command</summary>
>
> <details><summary>Explored a file, a search</summary>
>
> - Searched for `def get_(queue|collector)_data` in `__init__.py`
> - Read `./src/pyload_qt/pyload_remove_duplicate_packages.py`
>
> </details>
>
> - Wrote `./src/pyload_qt/pyload_remove_duplicate_packages.py` (+6 -6)
>
> - Ran `PYTHONPATH=src python - <<'PY'
> from PySide6.QtCore import QCoreApplication
> from pyload_qt.pyload_remove_duplicate_packages import find_duplicates
>
> def package(pid, name, status):
>     return {"pid": pid, "name": name, "links": [{"fid": pid, "status": status}]}
>
> keeper = package(1, "[Sachbuch] Author - Title (Ungekürzt) (t123)", 0)
> duplicate = package(2, "Author - Title", 3)
> active = package(3, "Author - Title", 12)
> moved_old = package(4, "Moved title", 0)
> moved_new = package(4, "Moved title", 3)
> class Client:
>     def get_queue_data(self, cb):
>         calls.append("queue")
>         cb([keeper, duplicate, moved_old])
>     def get_collector_data(self, cb):
>         calls.append("collector")
>         cb([duplicate, active, moved_new])
>     def status_downloads(self, cb):
>         calls.append("active")
>         cb([{"fid": 3, "status": 12, "size": 100, "bleft": 25, "percent": 75}])
> app = QCoreApplication([])
> calls = []
> assert find_duplicates(Client()) == [(duplicate, keeper)]
> assert calls == ["queue", "collector", "active"], calls
> print("Bulk fetch, cross-list matching, moved package, and active download checks passed")
> PY
> git diff --check`
>
> </details>
</details>

The cleanup script now fetches package details in two bulk calls, `get_queue_data` and `get_collector_data`. It matches duplicates across both lists and still checks active downloads before selecting packages for removal. HTTP 429 retries remain enabled.

Mocked verification confirmed cross-list matching, active-download protection, and correct handling of a package that appeared in both responses.
