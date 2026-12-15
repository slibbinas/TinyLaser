#!/usr/bin/env python3
"""TinyLaser release tool (plan B2), after TinyMakerWiFi scripts/release.py.

    python t1/release.py --dry-run            # checks + build + assets, nothing pushed or published
    python t1/release.py --beta               # tag vX.Y.Z, GitHub Release marked prerelease (not "Latest")
    python t1/release.py                      # tag vX.Y.Z, GitHub Release as the latest stable
    python t1/release.py --promote 0.1.0      # a published beta becomes the stable one (no build)
    python t1/release.py --doctor 0.1.0       # checks a published release
    python t1/release.py --demo               # publishes only the live demo (gh-pages demo/), see t1/demo

Version: TINYLASER_VERSION in t1/t1.ini. Notes: the "## X.Y.Z" section of t1/CHANGELOG.md.
Assets (TinyFlash profile site/profiles/tinylaser.json expects these names):
  firmware.bin       - the app, for OTA (http://tinylaser.local/updatefw)
  firmware-full.bin  - merged 8 MB image for the first USB flash at 0x0 (with LittleFS: config.yaml)
  builds.json        - {"<ELF SHA-256>": "X.Y.Z"} so the flasher can name the version it reads back
Update from GitHub (t1/modules/SelfUpdate.h), after TinyMakerWiFi scripts/release.py: gh-pages of this repo
(https://slibbinas.github.io/TinyLaser/) gets firmware-X.Y.Z.bin and its SIGNED manifest firmware-X.Y.Z.json,
update-beta.json (the newest release of any kind), update.json (the newest stable; a beta leaves it alone) and
versions.txt (newest first: newer betas, the stable and two stable releases before it). The manifests are signed
with the private key "tinylaser-fw-signing" from the Claude KeePassXC (ClaudeRaktai/raktas.py,
t1/tools/gen_fw_signing_key.py made it); --dry-run signs too and checks the signature against update_pubkey.h.
Run from PowerShell (PlatformIO does not build under Git Bash); GitHub through the `gh` CLI.
"""
import argparse
import base64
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
PAGES = "https://slibbinas.github.io/TinyLaser"  # SelfUpdate.cpp BASE
FULL_SIZE = 8 * 1024 * 1024
APP_MAX = 0x2F0000  # app0/app1 in FluidNC/ld/esp32/app3M_spiffs1M_8MB.csv
GHP = ROOT / ".pio" / "gh-pages"  # git worktree of the gh-pages branch
RAKTAI = Path(r"C:\Users\SViktoras\Documents\TinyOwl\Kompiuteris\ClaudeRaktai")
KEY_NAME = "tinylaser-fw-signing"
KEEP_OLDER_STABLE = 2  # versions.txt keeps the stable release, everything newer and this many stable ones before it


def run(cmd, capture=False, check=True):
    env = dict(os.environ, PATH=str(PENV) + os.pathsep + os.environ.get("PATH", ""))
    if cmd[0] == "pio":  # Windows resolves the program with the caller's PATH, not env's
        cmd = [str(PENV / "pio.exe")] + cmd[1:]
    # gh and git print UTF-8 (release notes with "·"); the Windows default code page would break on it
    r = subprocess.run(cmd, cwd=ROOT, env=env, text=True, encoding="utf-8", errors="replace", capture_output=capture)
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


# ---------- signed manifests (the engraver checks them in SelfUpdate.cpp sigOk) ----------
def signing_key():
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    sys.path.insert(0, str(RAKTAI))
    from raktas import raktas
    return load_pem_private_key(raktas(KEY_NAME, atsarga=False), password=None)


def sign_manifest(v, data, key):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    sha = hashlib.sha256(data).hexdigest()
    sig = key.sign(f"tinylaser-fw-sig-v1\n{v}\n{sha}".encode(), ec.ECDSA(hashes.SHA256()))  # DER
    return {"version": v, "sha256": sha, "sig": base64.b64encode(sig).decode()}


def check_manifest(m):
    # the same check the engraver does, with the public key that is built into it
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    hdr = (ROOT / "t1" / "modules" / "update_pubkey.h").read_text(encoding="utf-8")
    pub = load_pem_public_key(re.search(r'R"PEM\((.*?)\)PEM"', hdr, re.S).group(1).encode())
    pub.verify(base64.b64decode(m["sig"]), f"tinylaser-fw-sig-v1\n{m['version']}\n{m['sha256']}".encode(),
               ec.ECDSA(hashes.SHA256()))  # raises if it does not verify


def write_json(path, m):
    path.write_text(json.dumps(m, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


def vkey(v):
    return tuple(int(n) for n in v.split("."))


# ---------- gh-pages ----------
def ghp_open():
    if GHP.exists():
        run(["git", "worktree", "remove", "--force", str(GHP)], check=False)
    has = run(["git", "ls-remote", "--heads", "origin", "gh-pages"], capture=True).strip()
    if has:
        run(["git", "fetch", "origin", "gh-pages"])
        run(["git", "worktree", "add", "--force", str(GHP), "origin/gh-pages"])
        run(["git", "-C", str(GHP), "checkout", "-B", "gh-pages", "origin/gh-pages"])
    else:  # first release: an empty branch of its own
        run(["git", "worktree", "add", "--detach", str(GHP)])
        run(["git", "-C", str(GHP), "checkout", "--orphan", "gh-pages"])
        run(["git", "-C", str(GHP), "rm", "-rf", "--quiet", "."])
        (GHP / ".nojekyll").write_text("", encoding="utf-8")


def ghp_versions():
    p = GHP / "versions.txt"
    return [s.strip() for s in p.read_text(encoding="utf-8").splitlines() if re.fullmatch(r"\d+\.\d+\.\d+", s.strip())] if p.exists() else []


def ghp_stable():
    p = GHP / "update.json"
    return json.loads(p.read_text(encoding="utf-8"))["version"] if p.exists() else None


def ghp_finish(v, msg):
    # versions.txt: newest first, with a window around the stable one; older bins leave gh-pages
    # (they stay on their GitHub Release pages and can still be installed from a file)
    vs = sorted(set(ghp_versions() + [v]), key=vkey, reverse=True)
    stable = ghp_stable()
    if stable:
        older = [x for x in vs if vkey(x) < vkey(stable)][:KEEP_OLDER_STABLE]
        keep = [x for x in vs if vkey(x) >= vkey(stable) or x in older]
        for x in vs:
            if x not in keep:
                for suf in (".bin", ".json"):
                    (GHP / f"firmware-{x}{suf}").unlink(missing_ok=True)
        vs = keep
    (GHP / "versions.txt").write_text("\n".join(vs) + "\n", encoding="utf-8", newline="\n")
    run(["git", "-C", str(GHP), "add", "-A"])
    run(["git", "-C", str(GHP), "commit", "-q", "-m", msg])
    run(["git", "-C", str(GHP), "push", "origin", "gh-pages"])
    run(["git", "worktree", "remove", "--force", str(GHP)])
    # GitHub Pages from the gh-pages branch (once)
    if run(["gh", "api", f"repos/{REPO}/pages"], capture=True, check=False).strip().startswith("{\"url\""):
        return
    run(["gh", "api", "-X", "POST", f"repos/{REPO}/pages", "-f", "source[branch]=gh-pages", "-f", "source[path]=/"], check=False)


def write_demo():
    # the live demo (t1/demo): the real web page with a pretend engraver, as on tinymakerwifi.com/demo
    sys.path.insert(0, str(ROOT / "t1" / "demo"))
    from build_demo import build
    build(GHP / "demo" / "index.html")
    # the user manual (docs/manual) next to it: https://slibbinas.github.io/TinyLaser/manual/
    sys.path.insert(0, str(ROOT / "docs" / "manual"))
    import build_manual
    build_manual.build(GHP / "manual")
    # the one-page Quick Start (docs/quickstart, built by its build_quickstart.py): .../TinyLaser/quickstart/
    (GHP / "quickstart").mkdir(parents=True, exist_ok=True)
    (GHP / "quickstart" / "index.html").write_bytes((ROOT / "docs" / "quickstart" / "index.html").read_bytes())


def publish_demo():
    print("-- gh-pages: live demo and manual")
    ghp_open()
    write_demo()
    run(["git", "-C", str(GHP), "add", "-A"])
    run(["git", "-C", str(GHP), "commit", "-q", "-m", "gh-pages: live demo and manual"])
    run(["git", "-C", str(GHP), "push", "origin", "gh-pages"])
    run(["git", "worktree", "remove", "--force", str(GHP)])
    print(f"   {PAGES}/demo/")


def publish_pages(v, beta, key):
    print("-- gh-pages: signed update files")
    data = (OUT / "firmware.bin").read_bytes()
    m = sign_manifest(v, data, key)
    check_manifest(m)
    ghp_open()
    (GHP / f"firmware-{v}.bin").write_bytes(data)
    write_json(GHP / f"firmware-{v}.json", m)
    write_json(GHP / "update-beta.json", m)  # the beta channel offers the newest release of any kind
    if not beta:
        write_json(GHP / "update.json", m)
    write_demo()
    ghp_finish(v, f"gh-pages: {'beta ' if beta else ''}{v}")
    print(f"   {PAGES}/update{'-beta' if beta else ''}.json -> {v}")


def promote_pages(v):
    print("-- gh-pages: stable channel")
    ghp_open()
    man = GHP / f"firmware-{v}.json"
    if not man.exists():
        fail(f"{man.name} is not on gh-pages - publish the beta with this release.py first")
    m = json.loads(man.read_text(encoding="utf-8"))
    check_manifest(m)
    write_json(GHP / "update.json", m)  # the same signed manifest: the bytes that were tested are the ones that ship
    if not any(vkey(x) > vkey(v) for x in ghp_versions()):
        write_json(GHP / "update-beta.json", m)
    ghp_finish(v, f"gh-pages: promote {v} to stable")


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
    # what the engraver will fetch: the signed manifest and its bin on gh-pages
    import time
    import urllib.request
    # right after a release GitHub Pages needs a few minutes to build and its cache up to 10 more
    for _ in range(30):
        try:
            urllib.request.urlopen(f"{PAGES}/firmware-{v}.json", timeout=20).read()
            break
        except Exception:
            print("   waiting for GitHub Pages...")
            time.sleep(20)
    try:
        m = json.loads(urllib.request.urlopen(f"{PAGES}/firmware-{v}.json", timeout=20).read())
        check_manifest(m)
        b = urllib.request.urlopen(f"{PAGES}/firmware-{v}.bin", timeout=60).read()
        if hashlib.sha256(b).hexdigest() != m["sha256"]:
            problems.append(f"gh-pages firmware-{v}.bin is not the signed one")
        print(f"   gh-pages firmware-{v}.json signed, .bin matches")
    except Exception as e:  # Pages can take a minute after the first push
        problems.append(f"gh-pages update files: {e}")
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
    ap.add_argument("--demo", action="store_true", help="publish only the live demo and the manual (gh-pages demo/, manual/) from main")
    a = ap.parse_args()

    if a.demo:
        publish_demo()
        return

    if a.doctor:
        doctor(a.doctor)
        return
    if a.promote:
        tag = f"v{a.promote}"
        promote_pages(a.promote)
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
    key = signing_key()  # before anything is pushed: no key, no release
    m = sign_manifest(v, (OUT / "firmware.bin").read_bytes(), key)
    check_manifest(m)
    write_json(OUT / f"firmware-{v}.json", m)
    print(f"   firmware-{v}.json signed, signature checked against update_pubkey.h")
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
    publish_pages(v, a.beta, key)
    print(f"== released {tag} ==")
    doctor(v)


if __name__ == "__main__":
    main()
