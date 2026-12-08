#!/usr/bin/env python3
"""TinyLaser release tool (plan B2), after TinyMakerWiFi scripts/release.py.

    python t1/release.py --dry-run            # checks + build + assets, nothing pushed or published
    python t1/release.py --beta               # tag vX.Y.Z, GitHub Release marked prerelease (not "Latest")
    python t1/release.py                      # tag vX.Y.Z, GitHub Release as the latest stable
    python t1/release.py --promote 0.1.0      # a published beta becomes the stable one (no build)
    python t1/release.py --doctor 0.1.0       # checks a published release

Version: TINYLASER_VERSION in t1/t1.ini. Notes: the "## X.Y.Z" section of t1/CHANGELOG.md.
Assets (TinyFlash profile site/profiles/tinylaser.json expects these names):
  firmware.bin       - the app, for OTA (http://tinylaser.local/updatefw)
  firmware-full.bin  - merged 8 MB image for the first USB flash at 0x0 (with LittleFS: config.yaml)
  builds.json        - {"<ELF SHA-256>": "X.Y.Z"} so the flasher can name the version it reads back
Run from PowerShell (PlatformIO does not build under Git Bash); GitHub through the `gh` CLI.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / ".pio" / "build" / "t1"
OUT = ROOT / ".pio" / "release"
PENV = ROOT / ".pio" / "core" / "penv" / "Scripts"
REPO = "slibbinas/TinyLaser"
FULL_SIZE = 8 * 1024 * 1024
APP_MAX = 0x2F0000  # app0/app1 in FluidNC/ld/esp32/app3M_spiffs1M_8MB.csv


def run(cmd, capture=False, check=True):
    env = dict(os.environ, PATH=str(PENV) + os.pathsep + os.environ.get("PATH", ""))
    if cmd[0] == "pio":  # Windows resolves the program with the caller's PATH, not env's
        cmd = [str(PENV / "pio.exe")] + cmd[1:]
    r = subprocess.run(cmd, cwd=ROOT, env=env, text=True, capture_output=capture)
    if check and r.returncode != 0:
        fail(f"{' '.join(map(str, cmd))} failed\n{(r.stdout or '')[-1500:]}{(r.stderr or '')[-1500:]}")
    return (r.stdout or "") if capture else r


def fail(msg):
    print(f"!! {msg}")
    sys.exit(1)


def version():
    m = re.search(r'TINYLASER_VERSION=\\"([^"\\]+)', (ROOT / "t1" / "t1.ini").read_text(encoding="utf-8"))
    if not m:
        fail("TINYLASER_VERSION not found in t1/t1.ini")
    v = m.group(1)
    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
        fail(f"version '{v}' is not X.Y.Z")
    return v


def notes(v):
    log = ROOT / "t1" / "CHANGELOG.md"
    text = log.read_text(encoding="utf-8") if log.exists() else ""
    m = re.search(rf"^## {re.escape(v)}\b.*?$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m or not m.group(1).strip():
        fail(f"t1/CHANGELOG.md has no '## {v}' section with text")
    return m.group(1).strip()


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_assets(v):
    print("-- building (pio run -e t1, build_merged)")
    run(["pio", "run", "-e", "t1"])
    run(["pio", "run", "-e", "t1", "-t", "build_merged"])
    fw, full, elf = BUILD / "firmware.bin", BUILD / "merged-flash.bin", BUILD / "firmware.elf"
    for p in (fw, full, elf):
        if not p.exists():
            fail(f"missing {p}")
    if fw.stat().st_size > APP_MAX:
        fail(f"firmware.bin {fw.stat().st_size} B does not fit the app partition ({APP_MAX} B)")
    if full.stat().st_size != FULL_SIZE:
        fail(f"merged-flash.bin is {full.stat().st_size} B, expected {FULL_SIZE}")
    OUT.mkdir(parents=True, exist_ok=True)
    out_fw, out_full, out_builds = OUT / "firmware.bin", OUT / "firmware-full.bin", OUT / "builds.json"
    out_fw.write_bytes(fw.read_bytes())
    out_full.write_bytes(full.read_bytes())
    out_builds.write_text(json.dumps({sha256(elf): v}, indent=1) + "\n", encoding="utf-8")
    page = (ROOT / "t1" / "modules" / "generated" / "web_ui_gz.h").read_text()
    if "TL_UI_GZ_LEN" not in page:
        fail("web page was not generated")
    print(f"   firmware.bin      {out_fw.stat().st_size:>9} B  {100 * out_fw.stat().st_size / APP_MAX:.1f} % of the app partition")
    print(f"   firmware-full.bin {out_full.stat().st_size:>9} B")
    print(f"   builds.json       ELF {sha256(elf)[:16]}... -> {v}")
    return [out_fw, out_full, out_builds]


def doctor(v):
    tag = f"v{v}"
    info = json.loads(run(["gh", "release", "view", tag, "-R", REPO, "--json", "tagName,isPrerelease,isDraft,assets,body"],
                          capture=True))
    names = {a["name"]: a["size"] for a in info["assets"]}
    problems = []
    for need in ("firmware.bin", "firmware-full.bin", "builds.json"):
        if need not in names:
            problems.append(f"asset {need} missing")
    if names.get("firmware-full.bin") not in (None, FULL_SIZE):
        problems.append(f"firmware-full.bin is {names['firmware-full.bin']} B, expected {FULL_SIZE}")
    if names.get("firmware.bin", 0) > APP_MAX:
        problems.append("firmware.bin larger than the app partition")
    if info["isDraft"]:
        problems.append("release is a draft")
    if not info["body"].strip():
        problems.append("release notes are empty")
    latest = run(["gh", "release", "view", "-R", REPO, "--json", "tagName"], capture=True, check=False)
    kind = "beta (prerelease)" if info["isPrerelease"] else "stable"
    print(f"{tag}: {kind}; latest stable on GitHub: {json.loads(latest)['tagName'] if latest.strip() else 'none'}")
    for n, s in names.items():
        print(f"   {n:<18} {s:>9} B")
    if problems:
        fail("; ".join(problems))
    print("doctor: OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="checks, build and assets only")
    ap.add_argument("--beta", action="store_true", help="publish as a prerelease, not the latest")
    ap.add_argument("--promote", metavar="X.Y.Z", help="turn a published beta into the stable release")
    ap.add_argument("--doctor", metavar="X.Y.Z", help="check a published release")
    ap.add_argument("--yes", action="store_true", help="no confirmation prompt")
    a = ap.parse_args()

    if a.doctor:
        doctor(a.doctor)
        return
    if a.promote:
        tag = f"v{a.promote}"
        run(["gh", "release", "edit", tag, "-R", REPO, "--prerelease=false", "--latest"])
        print(f"== {tag} is now the stable release ==")
        doctor(a.promote)
        return

    v = version()
    tag = f"v{v}"
    print(f"== TinyLaser release {tag}{' (beta)' if a.beta else ''}{' - dry run' if a.dry_run else ''} ==")
    body = notes(v)
    if run(["git", "status", "--porcelain", "--untracked-files=no"], capture=True).strip():
        fail("working tree has uncommitted changes")
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture=True).strip()
    if branch != "main":
        fail(f"on branch '{branch}', releases are cut from main")
    if run(["git", "tag", "-l", tag], capture=True).strip():
        fail(f"tag {tag} already exists - raise TINYLASER_VERSION in t1/t1.ini first")
    assets = build_assets(v)
    if a.dry_run:
        print(f"== dry run done: {OUT} ==")
        return
    if not a.yes and input(f"Tag {tag}, push and publish the GitHub Release{' as a beta' if a.beta else ''}? [y/N] ").lower() != "y":
        fail("cancelled")
    run(["git", "tag", tag])
    run(["git", "push", "origin", "main", tag])
    cmd = ["gh", "release", "create", tag, "-R", REPO, "--title", tag, "--notes", body] + [str(p) for p in assets]
    cmd += ["--prerelease", "--latest=false"] if a.beta else ["--latest"]
    run(cmd)
    print(f"== released {tag} ==")
    doctor(v)


if __name__ == "__main__":
    main()
