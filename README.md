# Xfce Kazakh translations

Run these commands from this folder with the [Transifex CLI](https://developers.transifex.com/docs/cli) on PATH.
Use the CLI's saved credentials or set `TX_TOKEN` in your session.

## Daily workflow

Save a copy of any local edits before pulling. Pull Kazakh files with `tx pull -l kk`.
Edit `translations/<project>.<resource>/kk.po` and review your changes.

## Upload reviewed translations

Use `python upload.py --dry-run` to preview changes and `python upload.py` to
preview and confirm an upload. Install the Python dependency with
`python -m pip install polib` if needed. Use `--tx` to specify the executable path.

The script compares tracked Kazakh PO files with Git HEAD, including staged and
unstaged edits. Stage new files first. Keep a baseline commit of downloaded
translations and commit reviewed edits after upload.

Ready counts changed nonempty translations without a fuzzy flag, including
entries approved by clearing that flag. Fuzzy counts all fuzzy entries in each
changed file. Files without ready changes are skipped. The CLI sends **whole
selected files** and Transifex ignores fuzzy entries. Check the CLI output for
files skipped because the remote version is newer.

## Refresh project and release mappings

Run `python update_config.py` when Xfce adds projects or release branches, then
run `tx pull -l kk` to download their translations. The script uses Python's
`requests` package and the official CLI. Use `--tx` to specify the executable path.

The refresh updates existing mappings and adds newly discovered resources.
It excludes numbered Xfce branches below `MIN_RELEASE` (currently 4.20).
Adjust that value when the oldest release you maintain changes. Run
`python update_config.py --offline` to filter the existing config without contacting
Transifex. Neither mode deletes local PO files.
