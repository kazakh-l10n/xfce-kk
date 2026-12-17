"""Refresh Xfce resource mappings for the official Transifex CLI."""
import argparse
import configparser
import getpass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

import requests

ROOT = Path(__file__).resolve().parent
API = "https://rest.api.transifex.com/"
CONFIG = ROOT / ".tx" / "config"
MIN_RELEASE = (4, 20)


def filter_releases(data):
    """Keep original formatting and all resources except older Xfce branches."""
    blocks = re.split(rb"(?m)(?=^\[)", data)
    kept = []
    for block in blocks:
        match = re.match(rb"\[o:xfce:p:[^:]+:r:xfce-(\d+)-(\d+)\]", block)
        if match and tuple(map(int, match.groups())) < MIN_RELEASE:
            continue
        kept.append(block)
    return b"".join(kept)


def projects(token):
    url = API + "projects?filter[organization]=o:xfce"
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.api+json"}
    while url:
        if not url.startswith(API):
            sys.exit("Unexpected Transifex pagination URL.")
        response = requests.get(url, headers=headers, timeout=30, allow_redirects=False)
        response.raise_for_status()
        page = response.json()
        for item in page["data"]:
            slug = item["attributes"]["slug"]
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+", slug):
                sys.exit("Unexpected Transifex project slug.")
            yield slug
        url = page.get("links", {}).get("next")


def get_token():
    rc = configparser.ConfigParser(interpolation=None)
    rc.read(Path.home() / ".transifexrc", encoding="utf-8-sig")
    token = (os.getenv("TX_TOKEN")
             or rc.get("https://app.transifex.com", "token", fallback="")
             or rc.get("https://www.transifex.com", "token", fallback=""))
    if not token:
        token = getpass.getpass("Transifex API token (hidden, not saved): ").strip()
    if not token:
        sys.exit("A Transifex API token is required.")

    return token


def replace_config(data):
    # On Windows, a moved file retains its ACL. Create it beside the destination
    # so it inherits .tx permissions instead of the private staging directory's.
    with NamedTemporaryFile(dir=CONFIG.parent, delete=False) as output:
        path = Path(output.name)
    try:
        path.write_bytes(data)
        path.replace(CONFIG)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tx", help="Full path to tx.exe")
    parser.add_argument("--offline", action="store_true", help="Only filter existing mappings")
    args = parser.parse_args()
    original = CONFIG.read_bytes()
    # Stage all CLI writes so a failed refresh leaves the working config intact.
    with TemporaryDirectory(dir=CONFIG.parent) as folder:
        staged = Path(folder) / ".tx" / "config"
        staged.parent.mkdir()
        staged.write_bytes(original)
        if not args.offline:
            tx = Path(args.tx or shutil.which("tx") or ROOT / "tx.exe").resolve()
            if not tx.is_file():
                parser.error("Cannot find tx.exe. Specify its path with --tx.")
            token = get_token()
            slugs = sorted(set(projects(token)))
            if not slugs:
                sys.exit("No Xfce projects visible to this account.")
            for slug in slugs:
                print("Configuring", slug, flush=True)
                url = f"https://app.transifex.com/xfce/{slug}/dashboard/"
                subprocess.run([tx, "add", "remote", url], cwd=folder,
                               env=dict(os.environ, TX_TOKEN=token), check=True)
        updated = filter_releases(staged.read_bytes())
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(updated.decode("utf-8-sig"))
        resources = [s for s in config if s.startswith("o:xfce:p:")]
        if not resources or not config.has_section("main"):
            sys.exit("Invalid or empty Xfce configuration.")
        if updated != original:
            replace_config(updated)
        print(f"{len(resources)} Xfce resources configured.")


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
