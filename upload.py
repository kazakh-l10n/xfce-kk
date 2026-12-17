"""Preview and confirm Kazakh PO uploads for files changed since HEAD."""
import argparse
import configparser
from pathlib import Path
import re
import shutil
import subprocess
import sys

import polib


ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / ".tx" / "config"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def mappings(data):
    config = configparser.ConfigParser(interpolation=None)
    config.read_string(data.decode("utf-8-sig"))
    result = {}
    for section in config.sections():
        match = re.fullmatch(r"o:xfce:p:([\w.-]+):r:([\w.-]+)", section)
        if match:
            path = Path(config[section]["file_filter"].replace("<lang>", "kk")).as_posix()
            if path in result:
                raise ValueError(f"Duplicate resource mapping for {path}")
            result[path] = ".".join(match.groups())
    return result


def counts(current, previous):
    # Clearing fuzzy makes an unchanged translation eligible for upload.
    def approved(po):
        return {(e.msgctxt, e.msgid, e.msgid_plural): (e.msgstr, e.msgstr_plural)
                for e in po.translated_entries()}

    baseline = approved(previous)
    ready = sum(baseline.get(key) != value for key, value in approved(current).items())
    return ready, len(current.fuzzy_entries())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Preview without prompting or uploading")
    parser.add_argument("--tx", help="Path to the Transifex executable")
    args = parser.parse_args()
    config = CONFIG.read_bytes()
    resources = mappings(config)
    if git("ls-files", "-u", "--", "translations"):
        sys.exit("Resolve translation merge conflicts before uploading.")
    changed = git("-c", "core.safecrlf=false", "diff", "--no-renames",
                  "--name-status", "-z", "--diff-filter=AM", "HEAD", "--", "translations")
    fields = iter(changed.rstrip("\0").split("\0") if changed else [])
    selected = []
    snapshots = {CONFIG: config}
    total_ready = total_fuzzy = 0
    print(f"{'Resource':50} {'Ready':>6} {'Fuzzy':>6}  Action")
    for status, name in zip(fields, fields, strict=True):
        if not name.endswith("/kk.po"):
            continue
        if name not in resources:
            print(f"Skipping unconfigured file {name}")
            continue
        path = ROOT / name
        data = path.read_bytes()
        current = polib.pofile(data.decode("utf-8-sig"), check_for_duplicates=True)
        previous = (polib.POFile() if status == "A"
                    else polib.pofile(git("show", f"HEAD:{name}").removeprefix("\ufeff")))
        ready, fuzzy = counts(current, previous)
        resource = resources[name]
        print(f"{resource:50} {ready:6} {fuzzy:6}  {'Upload' if ready else 'Skip'}")
        total_ready += ready
        total_fuzzy += fuzzy
        if ready:
            selected.append(resource)
            snapshots[path] = data

    print(f"Ready changes: {total_ready} | Fuzzy entries: {total_fuzzy} | Files to upload: {len(selected)}")
    if not selected:
        print("Nothing to upload.")
        return
    command = ["push", "-t", "-l", "kk", *selected]
    print("tx", *command)
    print("Transifex receives the entire selected PO files and ignores fuzzy entries.")
    if args.dry_run:
        return
    tx = Path(args.tx or shutil.which("tx") or ROOT / "tx.exe").resolve()
    if not tx.is_file():
        parser.error("Cannot find tx. Specify its path with --tx.")
    if input("Upload these files to Transifex? [y/N] ").strip().lower() not in {"y", "yes"}:
        print("Cancelled.")
        return
    if any(path.read_bytes() != data for path, data in snapshots.items()):
        sys.exit("Files changed after preview. Run upload.py again.")
    subprocess.run([tx, *command], cwd=ROOT, check=True)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("Cancelled.")
    except (OSError, ValueError, configparser.Error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
