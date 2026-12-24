# The package

Covers: `scripts/build_package.py`, `data/package.json`, `templates/package/`, `tests/check_package.py`,
`.github/workflows/package.yml`

One zip for people who only run the tool: no git, no Claude, no maintenance scripts. It needs Python 3.10 or later, and
the internet once, at the first start.

```bash
.venv/bin/python ./scripts/build_package.py
```
It writes `dist/csf-ai-self-assessment-<version>.zip` (the version: `data/metadata.json` `release`).

- **What goes in** is listed in `data/package.json`, nothing else; a missing file stops the build. A new client-run script or
  rule file is added there: `tests/check_package.py` runs a made-up company from the intake to the reports in the unpacked zip.
- **What differs:** questions past their age limit warn instead of stopping, as the person cannot rebuild them.
- **Start files:** `start.bat` (Windows), `start.command` (Mac), `start.sh` (Linux). The first start makes `.venv` and installs
  the libraries. `GUIDE.md` is the user's guide.
- **On GitHub,** the Package workflow tries the start file on Windows, Mac and Linux, then keeps the zip as the run's
  artifact. It runs on a `v*` tag, by hand, and on a pull request that changes the package. A person publishes the release.

**The model** ([The local model](Local-model.md)) is not in the zip. Either the person runs `./start.sh model` (Windows:
`start.bat model`), which downloads what `local_model.json` `downloads` lists and checks each file's SHA-256; or, for a
computer without internet, you build with `--with-model`, which gives a zip of several GB for one kind of computer.

**Before giving it to others:** the repository has no licence, so nobody may reuse the package. When a `LICENSE` file is
added, the package includes it.
