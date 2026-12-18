from contextlib import chdir
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import images


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.manifest = self.root / "images.yaml"
        self.manifest.write_text(
            "images:\n  base: {}\n  aio: {base: base}\n  node: {}\n  python: {}\n"
        )
        for name in ("base", "aio", "node", "python", "unused", "docs"):
            (self.root / name).mkdir()
            (self.root / name / "Dockerfile").touch()
        self.images = images.load_images(root=self.root)

    def test_manifest_is_authoritative(self):
        for changes in (None, ["images.yaml"], [".github/workflows/build-publish.yml"],
                        [".github/scripts/images.py"], [".dockerignore"]):
            self.assertEqual(images.plan(self.images, changes), {
                "independent": ["node", "python"], "bases": ["base"],
                "derived": [{"name": "aio", "built_base": "base"}],
            })
        for changes in ([], ["docs/aio/README.md", "README.md"], ["unused/Dockerfile"]):
            self.assertFalse(any(images.plan(self.images, changes).values()))

    def test_push(self):
        self.assertEqual(images.plan(self.images, ["node/Dockerfile"]), {
            "independent": ["node"], "bases": [], "derived": [],
        })
        self.assertEqual(images.plan(self.images, ["aio/ENVIRONMENT.md"]), {
            "independent": [], "bases": [], "derived": [{"name": "aio", "built_base": ""}],
        })
        for paths in (["base/requirements.txt"], ["base/Dockerfile", "aio/Dockerfile"]):
            self.assertEqual(images.plan(self.images, paths + ["python/Dockerfile"]), {
                "independent": ["python"], "bases": ["base"],
                "derived": [{"name": "aio", "built_base": "base"}],
            })

    def test_multiple_bases(self):
        graph = dict(self.images, extra="base", other="node")
        self.assertEqual(images.plan(graph, ["base/file", "other/file"])["derived"], [
            {"name": "aio", "built_base": "base"},
            {"name": "extra", "built_base": "base"},
            {"name": "other", "built_base": ""},
        ])

    def test_invalid_manifests(self):
        for body in (
            "{}", "{docs: {}}", "{absent: {}}", "{node: {foo: bar}}", "{node: {base: null}}",
            "{base: {}, base: {}}", "{base: {base: base}}", "{aio: {base: missing}}",
            "{base: {base: aio}, aio: {base: base}}",
            "{node: {}, base: {base: node}, aio: {base: base}}",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.manifest.write_text("images: " + body)
                images.load_images(root=self.root)

    def test_manual(self):
        self.assertEqual(images.resolve(self.images, "aio", "test-", "Owner", "v1", "stable"), {
            "name": "ghcr.io/owner/test-aio", "base": "ghcr.io/owner/test-base:stable",
        })
        self.assertEqual(images.resolve(self.images, "aio", "", "X")["base"], "ghcr.io/x/base:latest")
        self.assertEqual(images.resolve(self.images, "base", "", "X"), {"name": "ghcr.io/x/base"})
        for args in (("unused",), ("../node",), ("aio", "latest"), ("aio", "bad/tag"),
                     ("aio", "", "bad\ntag"), ("aio", "", "latest", "node")):
            with self.assertRaises(ValueError):
                images.resolve(self.images, args[0], "", "X", *args[1:])
        with self.assertRaises(ValueError):
            images.load_images("bad/", self.root)

    def test_digest_required_when_rebuilt(self):
        digest = "sha256:" + "a" * 64
        with patch.object(Path, "read_text", return_value=digest + "\n"):
            ref = images.resolve(self.images, "aio", "dev-", "X", built_base="base")
            self.assertEqual(ref["base"], "ghcr.io/x/dev-base@" + digest)
        with patch.object(Path, "read_text", return_value=""), self.assertRaises(ValueError):
            images.resolve(self.images, "aio", "", "X", built_base="base")

    def test_cleanup(self):
        output = self.root / "out"
        with patch("images.os.environ", {"GITHUB_OUTPUT": str(output)}), \
                patch.object(images, "load_images", return_value=self.images):
            images.main("packages")
        self.assertEqual(json.loads(output.read_text().removeprefix("packages=")),
                         ["sandbox-base", "sandbox-aio", "sandbox-node", "sandbox-python"])

    def test_push_diff_uses_both_sides_of_moves(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args]).decode().strip()

        git("init", "--quiet")
        git("add", "node/Dockerfile")
        before = git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                     "commit-tree", git("write-tree"), "-m", "initial")
        git("mv", "node/Dockerfile", "aio/moved")
        with chdir(self.root):
            files = images.changed_files(before, git("write-tree"))

        self.assertIn("node/Dockerfile", files)
        self.assertIn("aio/moved", files)

    def test_no_before(self):
        for before in (None, "", "0" * 40):
            self.assertIsNone(images.changed_files(before, "HEAD"))
