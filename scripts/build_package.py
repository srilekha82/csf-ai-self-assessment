"""
Builds the package for people who only run the tool: one zip with the client-run scripts, the banks, rules and templates
they read, a start file for Windows, Mac and Linux, and a short guide.

Why:       someone who only answers a questionnaire needs neither git, Claude nor the maintenance scripts. The zip holds
           only what data/package.json lists, so nothing of the maintenance work, and never a client's run, ends up in it.
Called by: you, from the shell (maintenance); .github/workflows/package.yml
Input:     data/package.json (what goes in, and the settings that differ); templates/package/ (start files, guide);
           with --with-model, the local model's folder (data/common/local_model.json)
Output:    dist/<name>-<version>.zip (--out for another folder). The same files give the same zip

Usage: .venv/bin/python ./scripts/build_package.py [--out DIR] [--with-model]

  --with-model  also puts the local model's folder in, for computers without internet. The zip is then several GB and
                for one kind of computer only, that of the llama.cpp program in the folder

Exit 1, writing nothing, if a listed file is missing, or, with --with-model, the model is not set or not complete.
"""

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import DATA_AUDIT, DIST, METADATA, PACKAGE, PACKAGE_FILES, REPO_ROOT, RUNS, read_json  # noqa: E402
import audit  # noqa: E402
import local_model as LM  # noqa: E402

A_DATE = (2020, 1, 1, 0, 0, 0)      # every file's date in the zip, so that the same files give the same zip


def tracked(folder: str) -> list[str]:
    """The files git tracks in a folder: never a log or a temporary file lying there."""
    r = subprocess.run(["git", "ls-files", "--", folder], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    return r.stdout.splitlines()


def with_settings(path: Path, changes: dict) -> bytes:
    data = json.loads(path.read_text(encoding="utf-8"))
    for dotted, value in changes.items():
        *parents, last = dotted.split(".")
        at = data
        for p in parents:
            at = at[p]
        if last not in at:
            raise KeyError(dotted)
        at[last] = value
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def contents(cfg: dict, version: str) -> tuple[dict, list[str]]:
    """({path in the package: its bytes}, problems)."""
    paths = {f"scripts/{s}.py": f"scripts/{s}.py" for s in cfg["scripts"]}
    problems = []
    for f in cfg["files"]:
        inside = tracked(f) if f.endswith("/") else [f]
        problems += [] if inside else [f"{f} holds no file git tracks"]
        paths.update({x: x for x in inside})
    paths.update(cfg["samples"])
    if (REPO_ROOT / "LICENSE").is_file():
        paths["LICENSE"] = "LICENSE"
    out = {}
    for target, source in sorted(paths.items()):
        path = REPO_ROOT / source
        if not path.is_file():
            problems.append(f"{source} not found")
        elif path.resolve().is_relative_to(RUNS.resolve()):
            problems.append(f"{source} is client data")
        else:
            out[target] = with_settings(path, cfg["settings"][source]) if source in cfg["settings"] else path.read_bytes()
    for name in cfg["start_files"]:
        path = PACKAGE_FILES / name
        if not path.is_file():
            problems.append(f"{path.relative_to(REPO_ROOT)} not found")
            continue
        text = path.read_text(encoding="utf-8").replace("{version}", version)
        out[name] = text.replace("\n", "\r\n" if name.endswith(".bat") else "\n").encode()
    return out, problems


def add(z: zipfile.ZipFile, name: str, runs: bool, data: bytes | None = None, path: Path | None = None) -> None:
    """One file, marked as a program where it is one (the start files, llama.cpp's)."""
    info = zipfile.ZipInfo(name, A_DATE)
    info.create_system = 3                     # so that Mac and Linux read the marks below
    info.external_attr = (0o100755 if runs else 0o100644) << 16
    info.compress_type = zipfile.ZIP_STORED if path else zipfile.ZIP_DEFLATED
    if path is None:
        z.writestr(info, data)
        return
    info.file_size = path.stat().st_size
    with open(path, "rb") as f, z.open(info, "w") as t:
        while chunk := f.read(1 << 20):
            t.write(chunk)


def main():
    ap = argparse.ArgumentParser(description="Build the package for people who only run the tool (one zip).")
    ap.add_argument("--out", type=Path, default=DIST, help="where to write it (default: dist/)")
    ap.add_argument("--with-model", action="store_true", help="also put the local model's folder in (several GB)")
    args = ap.parse_args()
    ev = audit.begin(DATA_AUDIT, "build_package", {"with_model": args.with_model})
    cfg, version = read_json(PACKAGE), read_json(METADATA)["release"]["version"]
    files, problems = contents(cfg, version)
    model, settings = [], LM.settings()
    if args.with_model:
        try:
            LM.find_model(settings)
            LM.find_server(settings)
            model = sorted(p for p in LM.folder(settings).rglob("*") if p.is_file() and p.suffix != ".part")
        except LM.ModelError as e:
            problems.append(str(e))
    if problems:
        ev.reject(problems, "the package")
    args.out.mkdir(parents=True, exist_ok=True)
    top = f"{cfg['name']}-{version}"
    target = args.out / f"{top}{'-with-model' if model else ''}.zip"
    part = target.with_name(target.name + ".part")
    with zipfile.ZipFile(part, "w") as z:
        for name, data in files.items():
            add(z, f"{top}/{name}", name.endswith((".sh", ".command")), data)
        for p in model:
            inside = p.relative_to(LM.folder(settings)).as_posix()
            add(z, f"{top}/{settings['folder']}/{inside}", p.suffix not in (".gguf", ".md", ".txt"), path=p)
    part.replace(target)
    detail = f"{len(files) + len(model)} files, {target.stat().st_size / 1e6:.1f} MB"
    ev.finish(inputs=[PACKAGE], outputs=[target], detail=detail)
    print(f"[build_package] {detail} → {target}")
    if "LICENSE" not in files:
        print("[build_package] note: the repository has no LICENSE file, so the package has none: people may not reuse it.")
    if not settings["model_file"]:
        print("[build_package] note: no local model is set (data/common/local_model.json), so the package runs without one.")


if __name__ == "__main__":
    main()
