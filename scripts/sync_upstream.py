#!/usr/bin/env python3
"""Sync the Home Assistant core `proxmoxve` integration into custom_components/.

- picks the latest *stable* core tag (e.g. 2026.11.1), never dev/beta
- sparse-clones only homeassistant/components/proxmoxve at that tag
- turns it into a custom integration (adds "version", generates translations/en.json)
- re-applies your own changes from patches/*.patch
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPSTREAM = "https://github.com/home-assistant/core.git"
COMPONENT = "proxmoxve"

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "custom_components" / COMPONENT
VERSION_FILE = ROOT / ".upstream-version"
PATCH_DIR = ROOT / "patches"

TAG_RE = re.compile(r"^\d{4}\.\d{1,2}\.\d+$")  # stable only (no 2026.12.0b1)
REF_RE = re.compile(r"\[%key:([^%\]]+)%\]")


def run(cmd: list[str], cwd: Path | None = None, capture: bool = False) -> str:
    res = subprocess.run(
        cmd, cwd=cwd, check=True, text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return res.stdout if capture else ""


def tag_key(tag: str) -> tuple[int, ...]:
    return tuple(int(p) for p in tag.split("."))


def latest_tag() -> str:
    out = run(["git", "ls-remote", "--tags", "--refs", UPSTREAM], capture=True)
    tags = []
    for line in out.splitlines():
        ref = line.split("\t")[1].removeprefix("refs/tags/")
        if TAG_RE.match(ref):
            tags.append(ref)
    if not tags:
        sys.exit("No stable tag found upstream")
    return max(tags, key=tag_key)


def set_output(**values: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as fh:
        for key, val in values.items():
            fh.write(f"{key}={val}\n")


class Resolver:
    """Resolve [%key:common::...%] / [%key:component::x::...%] references."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self.cache: dict[str, dict | None] = {}

    def _load(self, rel: str) -> dict | None:
        if rel not in self.cache:
            path = self.repo / rel
            if not path.exists() and rel.startswith("homeassistant/components/"):
                run(["git", "-C", str(self.repo), "sparse-checkout", "add",
                     str(Path(rel).parent)])
            self.cache[rel] = (
                json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            )
        return self.cache[rel]

    def lookup(self, ref: str) -> str | None:
        parts = ref.split("::")
        if parts[0] == "common":
            root = self._load("homeassistant/strings.json")
            data = (root or {}).get("common")
            path = parts[1:]
        elif parts[0] == "component" and len(parts) > 2:
            data = self._load(f"homeassistant/components/{parts[1]}/strings.json")
            path = parts[2:]
        else:
            return None
        for key in path:
            if not isinstance(data, dict) or key not in data:
                return None
            data = data[key]
        return data if isinstance(data, str) else None

    def resolve(self, value: str, depth: int = 0) -> str:
        def sub(match: re.Match) -> str:
            target = self.lookup(match.group(1))
            if target is None:
                print(f"  ! unresolved reference: {match.group(0)}")
                return match.group(0)
            return self.resolve(target, depth + 1) if depth < 10 else target

        return REF_RE.sub(sub, value)

    def walk(self, obj):
        if isinstance(obj, str):
            return self.resolve(obj)
        if isinstance(obj, list):
            return [self.walk(i) for i in obj]
        if isinstance(obj, dict):
            return {k: self.walk(v) for k, v in obj.items()}
        return obj


def patch_manifest(path: Path, tag: str) -> None:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["version"] = tag  # mandatory to override a core integration
    manifest.pop("quality_scale", None)
    # hassfest rejects "pkg==x" for packages core already pins: use ">=" instead
    manifest["requirements"] = [
        req.replace("==", ">=") for req in manifest.get("requirements", [])
    ]

    repo = os.environ.get("GITHUB_REPOSITORY")  # "owner/name" inside Actions
    if repo:
        manifest["documentation"] = f"https://github.com/{repo}"
        manifest["issue_tracker"] = f"https://github.com/{repo}/issues"
        manifest["codeowners"] = [f"@{repo.split('/')[0]}"]
    else:
        manifest.setdefault("issue_tracker", "https://github.com/OWNER/REPO/issues")

    ordered = {"domain": manifest.pop("domain"), "name": manifest.pop("name")}
    ordered.update(dict(sorted(manifest.items())))
    path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def build_translations(upstream: Path, comp_dir: Path) -> None:
    strings = comp_dir / "strings.json"
    if not strings.exists():
        return
    data = json.loads(strings.read_text(encoding="utf-8"))
    resolved = Resolver(upstream).walk(data)
    out = comp_dir / "translations"
    out.mkdir(exist_ok=True)
    (out / "en.json").write_text(
        json.dumps(resolved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def apply_patches() -> None:
    for patch in sorted(PATCH_DIR.glob("*.patch")):
        print(f"Applying {patch.name}")
        try:
            run(["git", "apply", "--whitespace=nowarn", str(patch)], cwd=ROOT)
        except subprocess.CalledProcessError:
            sys.exit(f"Patch {patch.name} no longer applies to the new upstream "
                     "version - rebase it by hand.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", help="sync this core tag instead of the latest stable")
    ap.add_argument("--force", action="store_true", help="re-sync even if up to date")
    args = ap.parse_args()

    tag = args.tag or latest_tag()
    if not TAG_RE.match(tag):
        sys.exit(f"Refusing unexpected tag format: {tag!r}")

    current = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else None
    print(f"upstream tag: {tag} | currently synced: {current}")
    if current == tag and not args.force:
        print("Already up to date.")
        set_output(changed="false", tag=tag)
        return

    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "core"
        run(["git", "clone", "--depth", "1", "--branch", tag, "--filter=blob:none",
             "--sparse", UPSTREAM, str(clone)])
        run(["git", "-C", str(clone), "sparse-checkout", "set",
             f"homeassistant/components/{COMPONENT}"])

        src = clone / "homeassistant" / "components" / COMPONENT
        if not src.is_dir():
            sys.exit(f"{COMPONENT} not found in core {tag}")

        if TARGET.exists():
            shutil.rmtree(TARGET)
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, TARGET, ignore=shutil.ignore_patterns("__pycache__"))

        (TARGET / "quality_scale.yaml").unlink(missing_ok=True)  # core-only
        patch_manifest(TARGET / "manifest.json", tag)
        build_translations(clone, TARGET)

    apply_patches()
    VERSION_FILE.write_text(tag + "\n")
    set_output(changed="true", tag=tag)
    print(f"Synced {COMPONENT} from core {tag}")


if __name__ == "__main__":
    main()
