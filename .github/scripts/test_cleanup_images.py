import hashlib
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from unittest.mock import patch

import cleanup_images as ghcr


CUTOFF = datetime(2026, 1, 1, tzinfo=timezone.utc)


class CleanupTest(unittest.TestCase):
    """Exercise discovery and deletion against in-memory Packages and GHCR responses."""

    def setUp(self):
        self.rows = {}
        self.manifests = {}
        self.tags = {}
        self.deleted = []
        self.reports = []
        self.before_list = lambda: None
        self.enterContext(patch.object(ghcr, "request", self.request))
        self.enterContext(redirect_stdout(StringIO()))
        self.package = ghcr.Package("owner", "sandbox-node", "actor", "token")
        self.shared = self.add()
        self.attestation = self.add(subject=self.shared)
        self.latest = self.add(self.shared, self.attestation, tag="latest")

    def add(self, *children, tag=None, subject=None, updated="2025-01-01T00:00:00Z"):
        version_id = len(self.rows) + 1
        manifest = {"schemaVersion": 2, "annotations": {"test": str(version_id)}}
        if children:
            manifest["mediaType"] = "application/vnd.oci.image.index.v1+json"
            manifest["manifests"] = [{"digest": d} for d in children]
        else:
            manifest["mediaType"] = "application/vnd.oci.image.manifest.v1+json"
        if subject:
            manifest["artifactType"] = "application/vnd.docker.attestation.manifest.v1+json"
            manifest["subject"] = {"digest": subject}
        raw = json.dumps(manifest).encode()
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
        self.manifests[digest] = raw
        if tag:
            self.tags[tag] = digest
        self.rows[digest] = {
            "name": digest,
            "id": version_id,
            "updated_at": updated,
            "metadata": {"container": {"tags": [tag] if tag else []}},
        }
        return digest

    def request(self, url, auth, accept="application/json", method="GET"):
        if url.startswith("https://ghcr.io/token?"):
            return b'{"token":"registry-token"}'
        if method == "DELETE":
            digest = next(d for d, row in self.rows.items()
                          if url == f"{self.package.api}/{row['id']}")
            self.deleted.append(digest)
            del self.rows[digest]
            return b""
        if url.startswith(self.package.api + "?"):
            self.before_list()
            start = (int(url.split("page=")[-1]) - 1) * 100
            return json.dumps(list(self.rows.values())[start:start + 100]).encode()
        if url.endswith("/tags/list"):
            return json.dumps({"tags": list(self.tags)}).encode()
        ref = url.rsplit("/", 1)[-1]
        return self.manifests[self.tags.get(ref, ref)]

    def clean(self, apply=True):
        ghcr.cleanup(self.package, CUTOFF, apply, self.reports.append)

    def test_shared_child_and_attestations(self):
        old_attestation = self.add(subject=self.shared)
        old = self.add(self.shared, old_attestation)
        self.clean()
        self.assertEqual(self.deleted, [old, old_attestation])

    def test_keep_subject_of_recent_attestation_and_delete_expired_subject_last(self):
        self.add(subject=self.add(), updated="2026-01-02T00:00:00Z")
        platform = self.add()
        proof = self.add(subject=platform)
        index = self.add(platform, proof)
        self.clean()
        self.assertEqual(self.deleted, [index, proof, platform])

    def test_unknown_referrer_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unknown OCI referrer"):
            ghcr.children({"schemaVersion": 2, "subject": {"digest": self.latest}})

    def test_nested_indexes_custom_tag_and_retention_boundary(self):
        self.add(self.add(self.add()), tag="release")
        self.add(self.add(), updated="2026-01-01T00:00:00Z")
        self.add(updated="2026-01-02T00:00:00Z")
        orphan = self.add()
        self.clean()
        self.assertEqual(self.deleted, [orphan])

    def test_multiple_expired_parents_before_shared_child(self):
        child = self.add()
        parents = {self.add(child), self.add(child)}
        self.clean()
        self.assertEqual(set(self.deleted[:-1]), parents)
        self.assertEqual(self.deleted[-1], child)

    def test_dry_run_and_pagination(self):
        old = self.add()
        for _ in range(100):
            self.add(updated="2026-01-02T00:00:00Z")
        self.add(self.add(), tag="v2")
        self.clean(apply=False)
        self.assertEqual(self.deleted, [])
        self.assertEqual(len(self.reports), 2)
        self.assertIn(old, self.reports[1])

    def test_incomplete_graph_aborts_before_any_delete(self):
        self.add()
        self.add("sha256:" + "0" * 64)
        with self.assertRaisesRegex(ValueError, "Referenced manifest missing"):
            self.clean()
        self.assertEqual(self.deleted, [])

    def test_duplicate_version_id_aborts_before_any_delete(self):
        old = self.add()
        self.rows[old]["id"] = self.rows[self.latest]["id"]
        with self.assertRaisesRegex(ValueError, "duplicate version ID"):
            self.clean()
        self.assertEqual(self.deleted, [])

    def test_failed_parent_delete_stops_before_children(self):
        parent = self.add(self.add())
        with patch.object(self.package, "delete", side_effect=PermissionError) as delete:
            with self.assertRaises(PermissionError):
                self.clean()
        delete.assert_called_once_with(self.rows[parent]["id"])

    def test_bad_digest_aborts_before_any_delete(self):
        old = self.add()
        self.manifests[old] = self.manifests[self.latest]
        with self.assertRaisesRegex(RuntimeError, "Digest mismatch"):
            self.clean()
        self.assertEqual(self.deleted, [])

    def test_registry_tag_moved(self):
        self.tags["latest"] = self.add()
        with self.assertRaisesRegex(RuntimeError, "Digest mismatch"):
            self.clean()
        self.assertEqual(self.deleted, [])

    def test_new_reference_between_deletions_stops_cleanup(self):
        child = self.add()
        parent = self.add(child)

        def publish():
            if self.deleted:
                self.add(child, tag="release")

        self.before_list = publish
        with self.assertRaisesRegex(RuntimeError, "Package changed"):
            self.clean()
        self.assertEqual(self.deleted, [parent])

    def test_reject_invalid_retention(self):
        env = {"PACKAGE_NAME": "sandbox-node", "GITHUB_REPOSITORY_OWNER": "owner", "RETENTION_DAYS": "0"}
        with patch("cleanup_images.os.environ", env):
            with self.assertRaises(ValueError):
                ghcr.main()

    def test_default_is_preview(self):
        self.add()
        env = {"PACKAGE_NAME": "sandbox-node", "GITHUB_REPOSITORY_OWNER": "owner",
               "GITHUB_ACTOR": "actor", "GITHUB_TOKEN": "token"}
        with patch("cleanup_images.os.environ", env):
            ghcr.main()
        self.assertEqual(self.deleted, [])
