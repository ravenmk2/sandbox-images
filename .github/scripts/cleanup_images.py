"""Clean up GHCR versions for the sandbox images, using only the standard library."""

import base64
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from graphlib import TopologicalSorter
from urllib.request import HTTPRedirectHandler, Request, build_opener


INDEX_TYPES = {
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}
IMAGE_TYPES = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
}
ACCEPT = ", ".join(sorted(INDEX_TYPES | IMAGE_TYPES))


class NoRedirect(HTTPRedirectHandler):
    # Never forward credentials to another endpoint.
    def redirect_request(self, *args):
        return None


def request(url, auth, accept="application/json", method="GET"):
    headers = {"Accept": accept, "Authorization": auth}
    req = Request(url, headers=headers, method=method)
    with build_opener(NoRedirect).open(req, timeout=30) as response:
        if response.status != (204 if method == "DELETE" else 200):
            raise RuntimeError(f"Unexpected HTTP {response.status} for {method} {url}")
        return response.read()


@dataclass(frozen=True)
class Version:
    id: int
    tags: tuple[str, ...]
    updated: datetime


class Package:
    def __init__(self, owner, name, actor, token):
        self.api = f"https://api.github.com/users/{owner}/packages/container/{name}/versions"
        self.auth = f"Bearer {token}"
        self.registry = f"https://ghcr.io/v2/{owner}/{name}"
        credentials = base64.b64encode(f"{actor}:{token}".encode()).decode()
        url = f"https://ghcr.io/token?service=ghcr.io&scope=repository:{owner}/{name}:pull"
        self.bearer = "Bearer " + json.loads(request(url, f"Basic {credentials}"))["token"]

    def versions(self):
        versions = {}
        ids = set()
        page = 1
        while True:
            url = f"{self.api}?per_page=100&page={page}"
            rows = json.loads(request(url, self.auth))
            if not isinstance(rows, list):
                raise ValueError("Invalid package version list")
            for row in rows:
                digest = row["name"]
                tags = row["metadata"]["container"]["tags"]
                if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest) or digest in versions:
                    raise ValueError(f"Invalid or duplicate digest: {digest}")
                version_id = row["id"]
                if type(version_id) is not int or version_id <= 0 or version_id in ids:
                    raise ValueError(f"Invalid or duplicate version ID for {digest}")
                ids.add(version_id)
                if not isinstance(tags, list):
                    raise ValueError(f"Invalid version metadata for {digest}")
                updated = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
                versions[digest] = Version(version_id, tuple(sorted(tags)), updated)
            if len(rows) < 100:
                break
            page += 1

        # A stale or incomplete Packages listing must not hide an active tag.
        tags = {tag: d for d, version in versions.items() for tag in version.tags}
        registry_tags = json.loads(request(f"{self.registry}/tags/list", self.bearer))["tags"]
        if "latest" not in tags or set(registry_tags) != set(tags):
            raise RuntimeError("Missing latest or inconsistent GHCR tags")
        for tag, digest in tags.items():
            self.manifest(tag, digest)
        return versions

    def manifest(self, ref, digest):
        raw = request(f"{self.registry}/manifests/{ref}", self.bearer, ACCEPT)
        if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
            raise RuntimeError(f"Digest mismatch for {ref}")
        return json.loads(raw)

    def delete(self, version_id):
        request(f"{self.api}/{version_id}", self.auth, method="DELETE")


def children(manifest):
    if manifest["schemaVersion"] != 2:
        raise ValueError("Unsupported manifest schema")
    # Buildx attestations reference a platform manifest as their OCI subject.
    # Keep the subject with the attestation and delete it last if both expire.
    if "subject" in manifest:
        if manifest.get("artifactType") != "application/vnd.docker.attestation.manifest.v1+json":
            raise ValueError("Unknown OCI referrer, refusing to clean up")
        subject = {manifest["subject"]["digest"]}
    else:
        subject = set()
    media_type = manifest["mediaType"]
    if media_type in INDEX_TYPES:
        entries = manifest["manifests"]
        if isinstance(entries, list) and entries:
            return subject | {entry["digest"] for entry in entries}
    if media_type in IMAGE_TYPES and "manifests" not in manifest:
        return subject
    raise ValueError(f"Invalid or unsupported manifest: {media_type}")


def plan(versions, graph, cutoff):
    # Edges point from index to child. Reverse the dependency order so every
    # parent is visited before its children, even across shared/nested indexes.
    order = reversed(tuple(TopologicalSorter(graph).static_order()))
    keep = {}
    candidates = []
    for digest in order:
        if digest not in versions:
            raise ValueError(f"Referenced manifest missing from package: {digest}")
        version = versions[digest]
        if version.tags:
            keep[digest] = "tagged"
        elif version.updated >= cutoff:
            keep[digest] = "recent"
        if digest in keep:
            for child in graph[digest]:
                keep[child] = f"referenced by {digest[:19]}"
        else:
            candidates.append(digest)
    return keep, candidates


def cleanup(package, cutoff, apply, report):
    versions = package.versions()
    graph = {d: children(package.manifest(d, d)) for d in versions}
    keep, candidates = plan(versions, graph, cutoff)
    report(f"Kept {len(keep)} versions. Found {len(candidates)} expired candidates.")
    for digest, reason in keep.items():
        print(f"Keep {digest}: {reason}")

    for digest in candidates:
        version = versions[digest]
        if apply:
            # A new index could reference a previously unused child. Compare
            # the whole snapshot, allowing only our own successful deletes.
            if package.versions() != versions:
                raise RuntimeError("Package changed during cleanup. Stopping.")
            package.delete(version.id)
            del versions[digest]
        action = "Deleted" if apply else "Would delete"
        report(f"- {action} `{digest}` (ID {version.id}, updated {version.updated.isoformat()})")


def main():
    name = os.environ["PACKAGE_NAME"]
    owner = os.environ["GITHUB_REPOSITORY_OWNER"].lower()
    days = int(os.getenv("RETENTION_DAYS") or "7")
    if days < 1:
        raise ValueError("Retention must be at least one day")
    apply = os.getenv("APPLY") == "true"
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    def report(line):
        print(line, flush=True)
        if path := os.getenv("GITHUB_STEP_SUMMARY"):
            with open(path, "a", encoding="utf-8") as summary:
                print(line, file=summary)

    mode = "Delete" if apply else "Dry run"
    report(f"### {name} — {mode} · {days} days")
    package = Package(owner, name, os.environ["GITHUB_ACTOR"], os.environ["GITHUB_TOKEN"])
    cleanup(package, cutoff, apply, report)


if __name__ == "__main__":
    main()
