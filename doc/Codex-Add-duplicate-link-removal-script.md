# Add duplicate link removal script

> add a python script src/pyload_qt/pyload_remove_duplicate_links.py, similar to src/pyload_qt/pyload_remove_duplicate_packages.py
>
> the script should call the API methods get_queue_data to get the package data of all packages
>
> the script should only process packages which are "active" (in the pyload "download queue", not in the pyload "link collector") and which have progress=0% (all links of the package have progress=0%)
>
> if such a package contains multiple download links, then the script should try to remove most download links.
> in the simple case, the download is a single-part RAR archive, so we can remove all links except one (i would prefer named download links with names like "Some.Download.rar" instead of rapidgator.net file hashes like "07ff3b9ea3a7666120857b8cdbf978b7")
> in the complex case, the download is a multi-part RAR archive, so we have to keep multiple links to all the archive parts. here we can decide only for named download links like "Some.Download.part1.rar" and "Some.Download.part2.rar", but not for rapidgator.net file hashes. if a download package contains multiple multi-part RAR archives, then we keep only one archive (simply keep the first one).
>
> the script has an optional CLI parameter "--min-package-id ID" to filter packages by their package ID

<details><summary>2 previous messages</summary>

> I’ll inspect the existing duplicate-package script and queue API, then add the link cleanup script and verify which links it keeps.
>
> <details><summary>Explored 2 files, a search, 2 lists, ran 5 commands</summary>
>
> - Ran `mkdir -p /tmp/nix-shell-4016726-2201180301`
>
> - Ran `git status --short; rg --files -g '*duplicate*' -g 'AGENTS.md' -g '*api*'; cat src/pyload_qt/pyload_remove_duplicate_packages.py; rg -n 'get_queue_data|delete_files' src pyproject.toml`
>
> - Ran `ls -a; rg -n 'percent|queue_data|status_downloads|bytes' src/pyload_qt/{pyload_client.py,ui/links.py,ui/packages.py} doc; command -v python3; python3 -c 'import PySide6'`
>
> <details><summary>Explored 2 files, a search, 2 lists</summary>
>
> - Listed files in `.agents`
> - Read `./src/pyload_qt/ui/links.py`
> - Read `./src/pyload_qt/ui/packages.py`
> - Listed files in `pyload_remove_duplicate_packages.py`
> - Searched for `progress|bleft` in `Codex-Remove-duplicate-pyLoad-packages.md`
>
> </details>
>
> - Ran `cat > src/pyload_qt/pyload_remove_duplicate_links.py <<'PY'
> #!/usr/bin/env python3
>
> """Remove alternate RAR links from unstarted packages in the pyLoad download queue."""
>
> import argparse
> import os
> import re
> import sys
>
> from PySide6.QtCore import QCoreApplication
>
> if __package__:
>     from .pyload_client import PyLoadClient
>     from .pyload_remove_duplicate_packages import request
> else:
>     from pyload_client import PyLoadClient
>     from pyload_remove_duplicate_packages import request
>
>
> PART_RAR = re.compile(r"(.+)\.part([0-9]+)\.rar", re.IGNORECASE)
> LEGACY_VOLUME = re.compile(r"(.+)\.r([0-9]{2})", re.IGNORECASE)
>
>
> def links_to_keep(links):
>     """Return keeper IDs, or None if the archive layout cannot be determined."""
>     archives = {}
>     single_parts = []
>     for link in links:
>         name = link["name"].casefold()
>         part = PART_RAR.fullmatch(name)
>         if part:
>             parts = archives.setdefault(part[1], {})
>             parts.setdefault(int(part[2]), link["fid"])
>         elif name.endswith(".rar"):
>             single_parts.append(link)
>         elif LEGACY_VOLUME.fullmatch(name):
>             # A .rar may be the first volume of an old-style split archive.
>             return None
>
>     if archives:
>         parts = next(iter(archives.values()))
>         if len(parts) >= 2 and min(parts) == 1 and max(parts) == len(parts):
>             return set(parts.values())
>         return None
>
>     if single_parts:
>         return {single_parts[0]["fid"]}
>     return None
>
>
> def has_zero_progress(link):
>     if link["status"] in (0, 13) or link.get("percent", 0) != 0 or link.get("progress", 0) != 0:
>         return False
>     if "bleft" in link:
>         return link["bleft"] == link["size"]
>     return link["status"] != 12
>
>
> def find_duplicates(client, min_package_id=None):
>     candidates = []
>     for package in request(client.get_queue_data):
>         if not package.get("queue", True):
>             continue
>         if min_package_id is not None and package["pid"] < min_package_id:
>             continue
>         links = package["links"]
>         if len(links) < 2 or not all(has_zero_progress(link) for link in links):
>             continue
>         keep = links_to_keep(links)
>         if keep is not None:
>             duplicates = [link for link in links if link["fid"] not in keep]
>             if duplicates:
>                 candidates.append((package, duplicates))
>
>     if not candidates:
>         return []
>
>     # Queue data can omit live byte counts.
>     live = {link["fid"]: link for link in request(client.status_downloads)}
>     return [
>         (package, duplicates)
>         for package, duplicates in candidates
>         if all(
>             link["fid"] not in live or has_zero_progress(live[link["fid"]])
>             for link in package["links"]
>         )
>     ]
>
>
> def main():
>     parser = argparse.ArgumentParser(description=__doc__)
>     parser.add_argument("--url", help="pyLoad base URL (defaults to the client's local URL)")
>     parser.add_argument("--username", default=os.getenv("PYLOAD_USERNAME", "pyload"))
>     parser.add_argument("--min-package-id", type=int, metavar="ID", help="Minimum package ID to process (inclusive)")
>     parser.add_argument("--dry-run", action="store_true", help="List duplicates without deleting them")
>     args = parser.parse_args()
>
>     app = QCoreApplication.instance() or QCoreApplication([sys.argv[0]])
>     client = PyLoadClient(report_rate_limits=True)
>     if args.url:
>         client.base_url = args.url.rstrip("/")
>
>     try:
>         if not request(client._get_csrf_token):
>             raise RuntimeError("Could not get a pyLoad CSRF token")
>         if request(
>             client.login,
>             username=args.username,
>             password=[REDACTED_SECRET]"PYLOAD_PASSWORD", "pyload"),
>         ) is not True:
>             raise RuntimeError("Could not log in to pyLoad")
>
>         duplicates = find_duplicates(client, args.min_package_id)
>         if not duplicates:
>             print("No duplicate links found in unstarted queue packages.")
>             return 0
>
>         action = "Would remove" if args.dry_run else "Removing"
>         file_ids = []
>         for package, links in duplicates:
>             for link in links:
>                 print(f"{action} link [{link['fid']}] {link['name']!r} from package [{package['pid']}] {package['name']!r}")
>                 file_ids.append(link["fid"])
>
>         if not args.dry_run:
>             result = request(client.delete_files, file_ids=file_ids)
>             if result is not None:
>                 raise RuntimeError(f"Unexpected response from delete_files: {result!r}")
>             print(f"Removed {len(file_ids)} duplicate link(s).")
>     except (RuntimeError, KeyError, TypeError) as error:
>         print(f"Error: {error}", file=sys.stderr)
>         return 1
>     return 0
>
>
> if __name__ == "__main__":
>     sys.exit(main())
> PY
> chmod +x src/pyload_qt/pyload_remove_duplicate_links.py
> python3 src/pyload_qt/pyload_remove_duplicate_links.py --help`
>
> - Ran `PYTHONPATH=src python3 - <<'PY'
> from pyload_qt.pyload_remove_duplicate_links import find_duplicates, links_to_keep
>
> def link(fid, name, **extra):
>     return dict(fid=fid, name=name, status=3, size=100, **extra)
>
> opaque = "07ff3b9ea3a7666120857b8cdbf978b7"
> single = [link(1, opaque), link(2, "Some.Download.rar"), link(3, "Some.Download.rar")]
> multi = [link(4, "First.part02.rar"), link(5, "FIRST.part1.RAR"), link(6, "First.part2.rar"),
>          link(7, "Other.part1.rar"), link(8, "Other.part2.rar"), link(9, opaque)]
> assert links_to_keep(single) == {2}
> assert links_to_keep(multi) == {4, 5}
> assert links_to_keep([link(10, "Gap.part1.rar"), link(11, "Gap.part3.rar")]) is None
> assert links_to_keep([link(12, opaque), link(13, opaque)]) is None
>
> class Client:
>     def get_queue_data(self, callback):
>         callback([
>             dict(pid=1, links=single),
>             dict(pid=2, links=single, queue=0),
>             dict(pid=3, links=multi, queue=1),
>             dict(pid=4, links=[link(14, "Started.rar"), link(15, opaque)]),
>             dict(pid=5, links=[link(16, "Progress.rar", progress=1), link(17, opaque)]),
>         ])
>
>     def status_downloads(self, callback):
>         callback([dict(fid=15, status=12, size=100, bleft=99, percent=0)])
>
> assert [(pkg["pid"], [item["fid"] for item in removed])
>         for pkg, removed in find_duplicates(Client(), 2)] == [(3, [6, 7, 8, 9])]
> print("Queue and archive selection checks passed")
> PY
> git diff --check
> git status --short -- src/pyload_qt/pyload_remove_duplicate_links.py`
>
> </details>
</details>

Added [pyload_remove_duplicate_links.py](./src/pyload_qt/pyload_remove_duplicate_links.py). It uses `get_queue_data` and checks live download progress before selecting packages for cleanup. It prefers a named `.rar` link for single-part downloads and keeps one link per part of the first named multipart archive.

The script skips packages whose archive layout is ambiguous, including hash-only packages and multipart sets with gaps in their numbering.

Preview changes with an inclusive minimum package ID:

```bash
python3 src/pyload_qt/pyload_remove_duplicate_links.py --min-package-id 123 --dry-run
```

Verified archive selection, progress filtering, and the ID cutoff with mocked API responses. No live deletions were performed.
