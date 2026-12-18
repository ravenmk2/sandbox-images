"""Validate images.yaml and emit GitHub Actions outputs from the repository root."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml


SHARED = {
    ".dockerignore", "images.yaml", ".github/scripts/images.py",
    ".github/workflows/build-all.yml", ".github/workflows/build-publish.yml",
}


class ManifestLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep)
        if len(mapping) != len(node.value):
            raise ValueError("Duplicate key in images.yaml")
        return mapping


def load_images(prefix="sandbox-", root=Path(".")):
    manifest = yaml.load((root / "images.yaml").read_text(encoding="utf-8"), Loader=ManifestLoader)
    if not isinstance(manifest, dict) or set(manifest) != {"images"}:
        raise ValueError("Expected an images mapping in images.yaml")
    entries = manifest["images"]
    if not isinstance(entries, dict) or not entries:
        raise ValueError("No images configured")
    if not re.fullmatch(r"[a-z0-9._-]*", prefix):
        raise ValueError("Invalid image prefix")

    images = {}
    for name, options in entries.items():
        if (not isinstance(name, str) or name == "docs"
                or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name)
                or not re.fullmatch(r"[a-z0-9]+([._-][a-z0-9]+)*", prefix + name)):
            raise ValueError(f"Invalid image name: {name}")
        if not (root / name / "Dockerfile").is_file():
            raise ValueError(f"Missing {name}/Dockerfile")
        if not isinstance(options, dict) or options.keys() - {"base"}:
            raise ValueError(f"Invalid options for {name}")
        if "base" in options and not isinstance(options["base"], str):
            raise ValueError(f"Invalid base for {name}")
        images[name] = options.get("base")

    for name, base in images.items():
        if base is not None:
            if base not in images:
                raise ValueError(f"Unknown base for {name}: {base}")
            if images[base] is not None:
                raise ValueError(f"Cycle or more than two levels at {name} -> {base}")
    return images


def changed_files(before, head):
    # Dispatch, new branches and unavailable push bases require a full build.
    if not before or before == "0" * 40 or subprocess.run(
        ["git", "cat-file", "-e", f"{before}^{{commit}}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode:
        return None
    diff = subprocess.check_output([
        "git", "diff", "--name-only", "--no-renames", "-z", before, head,
    ])
    return os.fsdecode(diff).split("\0")


def plan(images, changes):
    selected = set(images)
    if changes is not None and not SHARED.intersection(changes):
        selected &= {path.partition("/")[0] for path in changes}
    bases = {base for base in images.values() if base}
    return {
        "independent": sorted(name for name in selected if not images[name] and name not in bases),
        "bases": sorted(bases & selected),
        "derived": [
            {"name": name, "built_base": base if base in selected else ""}
            for name, base in images.items() if base and (name in selected or base in selected)
        ],
    }


def resolve(images, name, prefix, owner, tag="", base_tag="latest", built_base=""):
    if name not in images:
        raise ValueError(f"Unregistered image: {name}")
    for value in [base_tag] + ([tag] if tag else []):
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", value):
            raise ValueError(f"Invalid tag: {value}")
    if tag == "latest":
        raise ValueError("Custom tag must not be latest")
    base = images[name]
    registry = f"ghcr.io/{owner.lower()}/{prefix}"
    result = {"name": registry + name}
    if built_base:
        if built_base != base:
            raise ValueError("Unexpected base artifact")
        digest = Path("base-output/digest").read_text(encoding="ascii").strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("Invalid base digest")
        result["base"] = f"{registry}{base}@{digest}"
    elif base:
        result["base"] = f"{registry}{base}:{base_tag}"
    return result


def main(command):
    env = os.environ
    prefix = env.get("INPUT_PREFIX", "sandbox-")
    images = load_images(prefix)
    if command == "plan":
        outputs = plan(images, changed_files(env.get("BEFORE"), env["GITHUB_SHA"]))
    elif command == "packages":
        outputs = {"packages": [prefix + name for name in images]}
    elif command == "resolve":
        outputs = resolve(images, env["IMAGE_DIRECTORY"], prefix, env["GITHUB_REPOSITORY_OWNER"],
                          env["CUSTOM_TAG"], env["BASE_TAG"], env["BUILT_BASE"])
    else:
        raise ValueError(f"Unknown command: {command}")
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        for key, value in outputs.items():
            if not isinstance(value, str):
                value = json.dumps(value, separators=(",", ":"))
            print(f"{key}={value}", file=out)


if __name__ == "__main__":
    main(sys.argv[1])
