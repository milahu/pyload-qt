#!/usr/bin/env python3

"""Remove unstarted duplicate packages from the pyLoad queue and collector."""

import argparse
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtNetwork import QNetworkReply

if __package__:
    from .pyload_client import PyLoadClient, RateLimitExceeded
else:
    from pyload_client import PyLoadClient, RateLimitExceeded


def package_key(name):
    name = unicodedata.normalize("NFC", name).strip().casefold()
    name = re.sub(r"^\[[^\[\]]+\]\s+", "", name)
    name = re.sub(r"\s+\(t[0-9]+\)$", "", name)
    name = re.sub(r"\s+\(ungekürzt\)$", "", name)
    return " ".join(name.split())


def request(method, *args, **kwargs):
    while True:
        result = request_once(method, *args, **kwargs)
        if not isinstance(result, RateLimitExceeded):
            return result
        delay = result.retry_after
        print(f"{method.__name__} rate limited. Retrying in {delay}s.", file=sys.stderr)
        time.sleep(delay)


def request_once(method, *args, **kwargs):
    loop = QEventLoop()
    result = []

    def receive(data):
        result.append(data)
        loop.quit()

    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(30_000)
    method(receive, *args, **kwargs)
    if not result:
        loop.exec()
    timer.stop()
    if not result:
        raise RuntimeError(f"{method.__name__} timed out")
    if isinstance(result[0], QNetworkReply.NetworkError):
        raise RuntimeError(f"{method.__name__} failed ({result[0].name})")
    return result[0]


def find_duplicates(client):
    queue = request(client.get_queue_data)
    collector = request(client.get_collector_data)
    # A package moved from the queue to the collector can appear in both replies.
    packages = {package["pid"]: package for package in queue + collector}
    groups = defaultdict(list)
    for package in packages.values():
        key = package_key(package["name"])
        if key:
            groups[key].append(package)

    candidates = [group for group in groups.values() if len(group) > 1]
    if not candidates:
        return []

    # Package details do not report live byte counts reliably.
    active = {link["fid"]: link for link in request(client.status_downloads)}
    duplicates = []
    for group in candidates:
        empty = []
        keepers = []
        for package in group:
            links = package["links"]
            if any(
                link["status"] in (0, 13)
                or (
                    link["fid"] in active
                    and active[link["fid"]]["status"] == 12
                    and active[link["fid"]]["percent"] == 100
                    and active[link["fid"]]["size"] > 0
                    and active[link["fid"]]["bleft"] == 0
                )
                for link in links
            ):
                keepers.append(package)
            elif links and all(
                link["status"] in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 14)
                and link["fid"] not in active
                for link in links
            ):
                empty.append(package)
        if keepers:
            duplicates.extend((package, keepers[0]) for package in empty)
    return duplicates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="pyLoad base URL (defaults to the client's local URL)")
    parser.add_argument("--username", default=os.getenv("PYLOAD_USERNAME", "pyload"))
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

        duplicates = find_duplicates(client)
        if not duplicates:
            print("No empty duplicate packages found.")
            return 0

        action = "Would remove" if args.dry_run else "Removing"
        for package, keeper in duplicates:
            print(f"{action} [{package['pid']}] {package['name']!r} (keeping [{keeper['pid']}] {keeper['name']!r})")

        if not args.dry_run:
            result = request(client.delete_packages, package_ids=[package["pid"] for package, _ in duplicates])
            if result is not None:
                raise RuntimeError(f"Unexpected response from delete_packages: {result!r}")
            print(f"Removed {len(duplicates)} duplicate package(s).")
    except (RuntimeError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
