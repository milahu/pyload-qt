#!/usr/bin/env python3

"""Remove alternate RAR links from unstarted packages in the pyLoad download queue."""

import argparse
import os
import re
import sys

from PySide6.QtCore import QCoreApplication

if __package__:
    from .pyload_client import PyLoadClient
    from .pyload_remove_duplicate_packages import request
else:
    from pyload_client import PyLoadClient
    from pyload_remove_duplicate_packages import request


PART_RAR = re.compile(r"(.+)\.part([0-9]+)\.rar", re.IGNORECASE)
LEGACY_VOLUME = re.compile(r"(.+)\.r([0-9]{2})", re.IGNORECASE)


def links_to_keep(links):
    """Return keeper IDs, or None if the archive layout cannot be determined."""
    archives = {}
    single_parts = []
    for link in links:
        name = link["name"].casefold()
        part = PART_RAR.fullmatch(name)
        if part:
            parts = archives.setdefault(part[1], {})
            parts.setdefault(int(part[2]), link["fid"])
        elif name.endswith(".rar"):
            single_parts.append(link)
        elif LEGACY_VOLUME.fullmatch(name):
            # A .rar may be the first volume of an old-style split archive.
            return None

    if archives:
        parts = next(iter(archives.values()))
        if len(parts) >= 2 and min(parts) == 1 and max(parts) == len(parts):
            return set(parts.values())
        return None

    if single_parts:
        return {single_parts[0]["fid"]}
    return None


def has_zero_progress(link):
    if link["status"] in (0, 13) or link.get("percent", 0) != 0 or link.get("progress", 0) != 0:
        return False
    if "bleft" in link:
        return link["bleft"] == link["size"]
    return link["status"] != 12


def find_duplicates(client, min_package_id=None):
    candidates = []
    for package in request(client.get_queue_data):
        if not package.get("queue", True):
            continue
        if min_package_id is not None and package["pid"] < min_package_id:
            continue
        links = package["links"]
        if len(links) < 2 or not all(has_zero_progress(link) for link in links):
            continue
        keep = links_to_keep(links)
        if keep is not None:
            duplicates = [link for link in links if link["fid"] not in keep]
            if duplicates:
                candidates.append((package, duplicates))

    if not candidates:
        return []

    # Queue data can omit live byte counts.
    live = {link["fid"]: link for link in request(client.status_downloads)}
    return [
        (package, duplicates)
        for package, duplicates in candidates
        if all(
            link["fid"] not in live or has_zero_progress(live[link["fid"]])
            for link in package["links"]
        )
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="pyLoad base URL (defaults to the client's local URL)")
    parser.add_argument("--username", default=os.getenv("PYLOAD_USERNAME", "pyload"))
    parser.add_argument("--min-package-id", type=int, metavar="ID", help="Minimum package ID to process (inclusive)")
    parser.add_argument("--dry-run", action="store_true", help="List duplicates without deleting them")
    args = parser.parse_args()

    app = QCoreApplication.instance() or QCoreApplication([sys.argv[0]])
    client = PyLoadClient(report_rate_limits=True)
    if args.url:
        client.base_url = args.url.rstrip("/")

    try:
        if not request(client._get_csrf_token):
            raise RuntimeError("Could not get a pyLoad CSRF token")
        if request(
            client.login,
            username=args.username,
            password=os.getenv("PYLOAD_PASSWORD", "pyload"),
        ) is not True:
            raise RuntimeError("Could not log in to pyLoad")

        duplicates = find_duplicates(client, args.min_package_id)
        if not duplicates:
            print("No duplicate links found in unstarted queue packages.")
            return 0

        action = "Would remove" if args.dry_run else "Removing"
        file_ids = []
        for package, links in duplicates:
            for link in links:
                print(f"{action} link [{link['fid']}] {link['name']!r} from package [{package['pid']}] {package['name']!r}")
                file_ids.append(link["fid"])

        if not args.dry_run:
            result = request(client.delete_files, file_ids=file_ids)
            if result is not None:
                raise RuntimeError(f"Unexpected response from delete_files: {result!r}")
            print(f"Removed {len(file_ids)} duplicate link(s).")
    except (RuntimeError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
