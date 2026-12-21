"""Verify every public Git package against a separately reviewed file inventory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE = "glimake-marketplace"
MANIFEST = Path(".agents/plugins/marketplace.json")
LOCK = ROOT / "packages.lock.json"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = value
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


def entries(doc):
    if (doc["name"] != MARKETPLACE or doc["interface"]["displayName"] != "Glimake Marketplace"
            or not isinstance(doc["plugins"], list) or not doc["plugins"]):
        raise ValueError("Keep the existing marketplace identity and plugin list")
    result = {}
    for item in doc["plugins"]:
        name = item["name"]
        if name in result or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError(f"Duplicate or invalid plugin name: {name!r}")
        source = item["source"]
        if (not re.fullmatch("[0-9a-f]{40}", source["sha"]) or source != {
                "source": "git-subdir", "url": f"https://github.com/HonkyMan/{name}.git",
                "path": f"./packages/{name}", "sha": source["sha"]}):
            raise ValueError(f"Expected a pinned HonkyMan package for {name}")
        if (not item["category"].strip() or item["policy"] != {
                "installation": "AVAILABLE", "authentication": "ON_INSTALL"}):
            raise ValueError(f"Invalid installation policy for {name}")
        result[name] = item
    return result


def read_git(name, source, version):
    """Fetch an exact release tag without a checkout, inherited credentials or submodules."""
    if not re.fullmatch(VERSION, version):
        raise ValueError(f"Invalid version for {name}")
    prefix = f"packages/{name}/"
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_ALLOW_PROTOCOL="https",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "core.hooksPath=/dev/null", "-c", "http.followRedirects=false",
                 "-c", "http.version=HTTP/1.1", "-c", "fetch.unpackLimit=1",
                 "-c", "http.lowSpeedLimit=1024", "-c", "http.lowSpeedTime=45", *args],
                cwd=tmp, env=env, timeout=240, stdin=subprocess.DEVNULL,
            )

        git("init", "--quiet", "--bare", "--template=")
        for attempt in range(2):
            try:
                git("fetch", "--quiet", "--depth=1", "--no-tags", source["url"],
                    f"refs/tags/codex-package-v{version}")
                break
            except subprocess.CalledProcessError:
                if attempt:
                    raise
                print(f"Retrying failed Git fetch for {name}", file=sys.stderr)
        if git("rev-parse", "FETCH_HEAD^{commit}").decode().strip() != source["sha"]:
            raise ValueError(f"{name}: catalog SHA does not match the package tag")
        tree = git("ls-tree", "-r", "-z", "--long", "FETCH_HEAD")
        seen = set()
        total = 0
        for record in tree.split(b"\0"):
            if not record:
                continue
            meta, path = record.decode().split("\t", 1)
            mode, kind, oid, size = meta.split()
            if not path.startswith(prefix) or kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError(f"Unexpected path, link or submodule: {path}")
            relative = path[len(prefix):]
            if (not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._-]*(?:/[a-zA-Z0-9_-][a-zA-Z0-9._-]*)*", relative)
                    or relative.casefold() in seen):
                raise ValueError(f"Unsafe or ambiguous package path: {path}")
            seen.add(relative.casefold())
            total += int(size)
            if int(size) > 100 * 1024**2 or total > 512 * 1024**2:
                raise ValueError(f"Unexpected package size: {name}")
            yield relative, mode, git("cat-file", "blob", oid)


def inventory(name, version, files):
    rows = {}
    manifest = None
    sums = None
    for path, mode, data in files:
        rows[path] = mode + ":" + hashlib.sha256(data).hexdigest()
        if path == "plugin.json":
            manifest = decode(data)
        if path == "SHA256SUMS":
            sums = data.decode().splitlines()
    if not manifest or manifest.get("name") != name or manifest.get("version") != version:
        raise ValueError(f"Missing package or mismatched name/version for {name}")
    ext = manifest["extensions"]["com.openai"]
    refs = [ext.get("hooks"), ext.get("onboardingSkill")]
    refs.extend(ext["interface"].get(k) for k in ("logo", "logoDark", "composerIcon", "composerIconDark"))
    for ref in filter(None, refs):
        if ref.removeprefix("./") not in rows:
            raise ValueError(f"Missing referenced file in {name}: {ref}")
    clients = {p for p in rows if p.startswith("bin/")}
    if clients:
        expected = {f"{rows[p].split(':')[1]}  {p}" for p in clients}
        if (not sums or len(sums) != len(expected) or set(sums) != expected
                or any(not rows[p].startswith("100755:") for p in clients)):
            raise ValueError(f"Invalid native executables or SHA256SUMS for {name}")
    return {"version": version, "files": rows}


def verify(item, approved):
    name = item["name"]
    version = approved["version"]
    actual = inventory(name, version, read_git(name, item["source"], version))
    if actual != approved:
        raise ValueError(f"{name}: files, permissions or digests differ from the approved release")
    print(f"Verified {name} {version}, {len(actual['files'])} files", flush=True)


def check_cache(root, approved):
    files = {}
    directories = {d for name in approved["files"] for d in Path(name).parents}
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Missing or linked plugin cache")
    for path in root.rglob("*"):
        if path.is_dir() and path.relative_to(root) not in directories:
            raise ValueError("Unexpected directory in plugin cache")
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Unexpected installed link or device")
        if path.is_file():
            mode = "100755" if path.stat().st_mode & 0o111 else "100644"
            files[path.relative_to(root).as_posix()] = mode + ":" + hashlib.sha256(path.read_bytes()).hexdigest()
    if files != approved["files"]:
        raise ValueError("Unexpected installed package contents")


def clean_install(name, approved):
    """Use a disposable home. Never opt into hooks or start an MCP session."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        state = home / ".codex"
        state.mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=tmp, CODEX_HOME=str(state), USERPROFILE=tmp,
                   XDG_CONFIG_HOME=tmp, XDG_STATE_HOME=tmp, GIT_ALLOW_PROTOCOL="https",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

        def cli(*args):
            return subprocess.check_output(["codex", "plugin", *args], env=env, cwd=home, text=True,
                                           stdin=subprocess.DEVNULL, timeout=240)

        selector = name + "@" + MARKETPLACE
        cli("marketplace", "add", str(ROOT))
        cli("add", selector)
        if selector not in cli("list"):
            raise ValueError(f"Codex could not discover {selector}")
        check_cache(state / "plugins/cache" / MARKETPLACE / name / approved["version"], approved)
        cli("remove", selector)
        print(f"Installed and verified {selector}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", nargs=2, metavar=("PLUGIN", "VERSION"),
                        help="Generate the candidate inventory for review. Never used by CI.")
    parser.add_argument("--install", action="append", default=[], metavar="PLUGIN")
    parser.add_argument("--changed-from", help="Smoke-test installations changed since this base commit")
    args = parser.parse_args()
    current = entries(decode((ROOT / MANIFEST).read_bytes()))
    lock = decode(LOCK.read_bytes()) if LOCK.is_file() else {}
    if args.record:
        name, version = args.record
        lock[name] = inventory(name, version, read_git(name, current[name]["source"], version))
        LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        print(f"Review the new inventory for {name} with git diff")
        return
    if current.keys() != lock.keys():
        raise ValueError("Catalog and reviewed package list differ")
    install = set(args.install)
    if args.changed_from:
        if not re.fullmatch("[0-9a-f]{40}", args.changed_from):
            raise ValueError("Expected the base commit SHA")
        data = subprocess.check_output(["git", "show", f"{args.changed_from}:{MANIFEST.as_posix()}"], cwd=ROOT)
        old = entries(decode(data))
        install.update(n for n, item in current.items() if old.get(n) != item)
    if not install <= current.keys():
        raise ValueError("Unknown plugin requested for install")
    for name, item in current.items():
        verify(item, lock[name])
    for name in sorted(install):
        clean_install(name, lock[name])


if __name__ == "__main__":
    main()
