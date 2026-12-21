"""Offline release tests. Never create a tag or upload a package from the test suite."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import release

VERSION = "1.2.3"
TAG = "v" + VERSION
SHA = "a" * 40
FILES = {"wheel.whl": "abc", "source.tar.gz": "def"}
REF = {"ref": f"refs/tags/{TAG}", "object": {"sha": SHA}}
DRAFT = {
    "tag_name": TAG,
    "target_commitish": SHA,
    "draft": True,
    "assets": [{"name": name, "digest": f"sha256:{digest}"} for name, digest in FILES.items()],
}
PUBLIC = {**DRAFT, "draft": False, "html_url": "https://example.org/releases/" + TAG}


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "output"
        self.patch(os, "environ", {"RELEASE_ID": "42", "GITHUB_OUTPUT": str(self.output)})
        self.api = self.patch(release, "api")
        self.registry = self.patch(release, "pypi_files")
        self.create = self.patch(release.subprocess, "run")
        self.patch(release.subprocess, "check_output").return_value = "42\n"

    def patch(self, target, name, *args):
        mock = patch.object(target, name, *args)
        self.addCleanup(mock.stop)
        return mock.start()

    def test_release_requires_exact_version_and_main(self):
        project = {"name": "videogames-ai", "version": VERSION}
        main = "refs/heads/main"
        self.assertEqual(release.check_version(project, VERSION, main), VERSION)
        for requested, ref in [(TAG, main), ("1.2.4", main), (VERSION, "refs/heads/other")]:
            with self.assertRaises(SystemExit):
                release.check_version(project, requested, ref)

    def test_blank_input_cannot_write(self):
        os.environ.update(REQUESTED_VERSION="", GITHUB_REF="refs/heads/review")
        for command in ("draft", "finish"):
            with self.assertRaisesRegex(SystemExit, "dry run"):
                release.main(command)
        self.create.assert_not_called()
        self.api.assert_not_called()
        self.registry.assert_not_called()

    def test_draft_binds_both_files_to_tested_sha(self):
        self.api.side_effect = [[], [[]], DRAFT]
        self.registry.return_value = None
        release.draft(VERSION, SHA, FILES, "notes")
        args = self.create.call_args.args[0]
        self.assertIn("--draft", args)
        self.assertEqual(args[args.index("--target") + 1], SHA)
        self.assertEqual(set(args[-2:]), {"dist/" + name for name in FILES})
        self.assertEqual(self.output.read_text(), "release_id=42\n")

    def test_no_overwrite_of_conflicting_tag_release_or_pypi_files(self):
        wrong_tag = {**REF, "object": {"sha": "wrong"}}
        for error, responses, existing_files in (
            ("existing tag", [[wrong_tag]], None),
            ("already exists for", [[], [[PUBLIC]]], None),
            ("already exists on PyPI", [[]], FILES),
        ):
            self.api.side_effect = responses
            self.registry.return_value = existing_files
            with self.subTest(error=error), self.assertRaisesRegex(SystemExit, error):
                release.draft(VERSION, SHA, FILES, "notes")
        self.create.assert_not_called()

    def test_finish_waits_for_both_files_then_publishes_the_same_draft(self):
        self.registry.side_effect = [None, {"wheel.whl": "abc"}, FILES]
        self.api.side_effect = [DRAFT, [], PUBLIC, [REF]]
        with patch.object(release.time, "sleep"):
            release.finish(VERSION, SHA, FILES)
        self.assertEqual(
            self.api.call_args_list[2].args,
            (
                "releases/42",
                "--method",
                "PATCH",
                "-F",
                "draft=false",
                "-f",
                f"target_commitish={SHA}",
            ),
        )

    def test_hash_mismatches_block_publication(self):
        self.registry.return_value = {"wheel.whl": "changed"}
        with self.assertRaisesRegex(SystemExit, "PyPI files"):
            release.finish(VERSION, SHA, FILES)
        self.api.assert_not_called()
        self.registry.return_value = FILES
        self.api.return_value = {**DRAFT, "assets": []}
        with self.assertRaisesRegex(SystemExit, "GitHub release assets"):
            release.finish(VERSION, SHA, FILES)
        self.api.assert_called_once_with("releases/42")

    def test_retry_after_success_only_verifies(self):
        self.registry.return_value = FILES
        self.api.side_effect = [PUBLIC, [REF], [REF]]
        release.finish(VERSION, SHA, FILES)
        self.assertFalse(any("PATCH" in call.args for call in self.api.call_args_list))
