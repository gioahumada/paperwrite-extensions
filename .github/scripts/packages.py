#!/usr/bin/env python3
"""The repository's packages: every folder at its root with a `package.toml`.

    packages.py check [--base REF]        check every package; with REF, also that each
                                          package changed since REF raised its version
    packages.py index OUT [--commit SHA]  write OUT/index.json, the store's listing
    packages.py commits RANGE [--title T] check commit messages (and a pull request's
                                          title) follow Conventional Commits

Only the standard library, Python 3.11 or later.
"""

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[2]
KIND = "extension"
FORMAT = 1
INDEX_FORMAT = 2
VERIFIED = ROOT / ".github" / "VERIFIED"
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
COMMIT = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(\([a-z0-9][a-z0-9-]*\))?!?: \S.*$"
)
# Files the repository keeps at its root, beside the packages.
ROOT_FILES = {"README.md", "CONTRIBUTING.md", "LICENSE"}


def hidden(path: pathlib.Path, folder: pathlib.Path) -> bool:
    return any(part.startswith(".") for part in path.relative_to(folder).parts)


def files(folder: pathlib.Path) -> list[pathlib.Path]:
    return sorted(
        (path for path in folder.rglob("*") if path.is_file() and not hidden(path, folder)),
        key=lambda path: path.relative_to(folder).as_posix(),
    )


def folders() -> list[pathlib.Path]:
    return sorted(
        path for path in ROOT.iterdir() if path.is_dir() and not path.name.startswith(".")
    )


def verified() -> list[str]:
    if not VERIFIED.is_file():
        return []
    lines = (line.split("#", 1)[0].strip() for line in VERIFIED.read_text().splitlines())
    return [line for line in lines if line]


def version(text: str) -> tuple[int, int, int] | None:
    match = VERSION.match(text)
    return tuple(map(int, match.groups())) if match else None


def problems(folder: pathlib.Path) -> list[str]:
    """What's wrong with the package in `folder`, if anything."""
    manifest_path = folder / "package.toml"
    if not manifest_path.is_file():
        return ["package.toml is missing: every folder here is a package"]
    try:
        manifest = tomllib.loads(manifest_path.read_text())
    except tomllib.TOMLDecodeError as error:
        return [f"package.toml can't be read: {error}"]
    found = []
    package = manifest.get("package", {})
    if manifest.get("format") != FORMAT:
        found.append(f"format must be {FORMAT}")
    if package.get("id") != folder.name or not ID.match(folder.name):
        found.append("id must be the folder's name, in a-z, 0-9 and hyphens")
    if package.get("kind") != KIND:
        found.append(f"kind must be {KIND!r} in this repository")
    if version(package.get("version", "")) is None:
        found.append("version must be like 1.0.0")
    for field in ("name", "description"):
        if "en" not in package.get(field, {}):
            found.append(f"{field} needs an English entry")
    if not package.get("authors"):
        found.append("authors can't be empty")
    if not package.get("license"):
        found.append("license must name an SPDX identifier")
    if "order" in package:
        found.append("order is no longer used: the store orders packages by name")
    if not (folder / "LICENSE").is_file():
        found.append("LICENSE is missing")
    if KIND == "template":
        entry = manifest.get("template", {}).get("entry", "")
        if not entry or ".." in entry or not (folder / entry).is_file():
            found.append(f"template.entry {entry!r} isn't in the folder")
    if KIND == "extension":
        if "extension" not in manifest:
            found.append("an [extension] table is required")
        if not (folder / "main.wasm").is_file():
            found.append("main.wasm is missing")
    return found


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout


def unraised(base: str) -> list[str]:
    """Packages changed since `base` that kept or lowered their version."""
    changed = {
        pathlib.PurePosixPath(path).parts[0]
        for path in git("diff", "--name-only", f"{base}...HEAD").splitlines()
        if len(pathlib.PurePosixPath(path).parts) > 1
    }
    found = []
    for name in sorted(changed):
        if not (ROOT / name / "package.toml").is_file():
            continue
        try:
            before = tomllib.loads(git("show", f"{base}:{name}/package.toml"))
        except subprocess.CalledProcessError:
            continue  # a new package
        now = tomllib.loads((ROOT / name / "package.toml").read_text())
        old = version(before.get("package", {}).get("version", ""))
        new = version(now.get("package", {}).get("version", ""))
        if old and new and new <= old:
            found.append(f"{name}: changed, so its version must rise above {'.'.join(map(str, old))}")
    return found


def check(base: str | None) -> None:
    errors = []
    names = set()
    for folder in folders():
        names.add(folder.name)
        errors += [f"{folder.name}: {problem}" for problem in problems(folder)]
    for path in ROOT.iterdir():
        if path.is_file() and not path.name.startswith(".") and path.name not in ROOT_FILES:
            errors.append(f"{path.name}: only package folders and {sorted(ROOT_FILES)} go at the root")
    for name in verified():
        if name not in names:
            errors.append(f".github/VERIFIED: {name!r} isn't a package here")
    if base:
        errors += unraised(base)
    if errors:
        sys.exit("\n".join(errors))
    print(f"{len(names)} packages are fine")


def item(folder: pathlib.Path, trusted: set[str]) -> dict:
    package = tomllib.loads((folder / "package.toml").read_text())["package"]
    whole = hashlib.sha256()
    listed = []
    for path in files(folder):
        data = path.read_bytes()
        relative = path.relative_to(folder).as_posix()
        whole.update(relative.encode() + b"\0" + data + b"\0")
        listed.append(
            {"path": relative, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        )
    return {
        "id": package["id"],
        "kind": package["kind"],
        "version": package["version"],
        "name": package["name"],
        "description": package.get("description", {}),
        "authors": package.get("authors", []),
        "license": package.get("license", ""),
        "tags": package.get("tags", []),
        "credits": package.get("credits", []),
        "verified": package["id"] in trusted,
        "path": folder.name,
        "sha256": whole.hexdigest(),
        "size": sum(entry["size"] for entry in listed),
        "files": listed,
    }


def index(out: pathlib.Path, commit: str) -> None:
    check(None)
    trusted = set(verified())
    listing = {
        "format": INDEX_FORMAT,
        "commit": commit,
        "items": [item(folder, trusted) for folder in folders()],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.json").write_text(json.dumps(listing, indent=2, ensure_ascii=False) + "\n")


def commits(range_: str, title: str | None) -> None:
    errors = []
    if title is not None and not COMMIT.match(title):
        errors.append(f"pull request title: {title!r}")
    for line in git("log", "--no-merges", "--format=%h %s", range_).splitlines():
        sha, _, subject = line.partition(" ")
        if not COMMIT.match(subject):
            errors.append(f"{sha}: {subject!r}")
    if errors:
        sys.exit(
            "Not Conventional Commits (type(scope): summary, such as "
            "'feat(ieee): add a two-column option'):\n" + "\n".join(errors)
        )
    print("commits are fine")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check")
    checking.add_argument("--base")
    indexing = commands.add_parser("index")
    indexing.add_argument("out", type=pathlib.Path)
    indexing.add_argument("--commit", default="main")
    messages = commands.add_parser("commits")
    messages.add_argument("range")
    messages.add_argument("--title")
    args = parser.parse_args()
    if args.command == "check":
        check(args.base)
    elif args.command == "index":
        index(args.out, args.commit)
    else:
        commits(args.range, args.title)


if __name__ == "__main__":
    main()
