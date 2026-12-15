import importlib.util
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("drift", ROOT / "skills/milo-mep/scripts/check-source-drift.py")
drift = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drift)


class DriftTests(unittest.TestCase):
    def test_reference_cited_functions_are_tracked(self):
        for symbol in ("consolidateObjects", "getVariantInfo", "handleFragmentCommand", "normalizePath"):
            self.assertIn(symbol, drift.CITED)
        for generic in ("action", "content", "fragment"):
            self.assertNotIn(generic, drift.CITED)

    def test_personalization_files_and_cited_symbols_need_review(self):
        changed = [
            ("utils.js", "libs/utils/utils.js", []),
            ("preview.js", "libs/features/personalization/preview.js", []),
            ("fragment.js", "libs/blocks/fragment/fragment.js", ["normalizePath"]),
            ("mep-overlay.js", "libs/features/mep/mep-next/mep-overlay/mep-overlay.js", []),
        ]
        review, incidental = drift.classify(changed)
        self.assertEqual([c[0] for c in review], ["preview.js", "fragment.js", "mep-overlay.js"])
        self.assertEqual([c[0] for c in incidental], ["utils.js"])

    def run_check(self, remote):
        with TemporaryDirectory() as directory:
            skill = Path(directory)
            scripts = skill / "scripts"
            source = skill / "assets/source"
            scripts.mkdir()
            source.mkdir(parents=True)
            paths = ["libs/utils/old.js", "libs/features/personalization/current.js"]
            (scripts / "source-manifest.txt").write_text(
                "".join(f"{Path(path).name} {path}\n" for path in paths)
            )
            for path in paths:
                (source / Path(path).name).write_text("original")
            urls = []

            def fetch(url):
                urls.append(url)
                if url == drift.API:
                    return json.dumps({"sha": "resolved-head"})
                value = remote[paths.index(url.split("/resolved-head/")[1])]
                if isinstance(value, Exception):
                    raise value
                return value

            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.object(drift, "HERE", str(scripts)), \
                    patch.object(drift, "SKILL", str(skill)), \
                    patch.object(drift, "IGNORE_INCIDENTAL", True), \
                    patch.object(drift, "fetch", side_effect=fetch), \
                    redirect_stdout(stdout), redirect_stderr(stderr):
                status = drift.main()
            return status, stdout.getvalue(), stderr.getvalue(), urls

    def test_deleted_uncited_file_requires_review_and_check_continues(self):
        missing = HTTPError("url", 404, "Not Found", None, None)
        for current in ("original", "changed"):
            with self.subTest(current=current):
                status, output, errors, urls = self.run_check([missing, current])
                self.assertEqual(status, 1)
                self.assertIn("old.js", output)
                self.assertIn("DELETED upstream", output)
                self.assertNotIn("Only incidental drift", output)
                if current == "changed":
                    self.assertIn("current.js", output)
                self.assertEqual(errors, "")
                self.assertEqual(len(urls), 3)
                self.assertIn("/resolved-head/", urls[-1])

    def test_other_fetch_errors_remain_errors(self):
        for error in (HTTPError("url", 403, "Forbidden", None, None),
                      HTTPError("url", 500, "Server Error", None, None),
                      URLError("connection failed")):
            with self.subTest(error=error):
                status, output, errors, _ = self.run_check([error, "original"])
                self.assertEqual(status, 2)
                self.assertIn("ERROR: could not fetch libs/utils/old.js", errors)
                self.assertNotIn("DELETED upstream", output)

    def test_unchanged_files_remain_successful(self):
        status, output, errors, _ = self.run_check(["original", "original"])
        self.assertEqual(status, 0)
        self.assertIn("No drift", output)
        self.assertEqual(errors, "")

    def test_snapshot_downloads_resolved_commit_not_moving_branch(self):
        spec = importlib.util.spec_from_file_location(
            "snapshot", ROOT / "skills/milo-mep/scripts/snapshot-source.py"
        )
        snapshot = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(snapshot)
        with TemporaryDirectory() as directory:
            skill = Path(directory)
            (skill / "scripts").mkdir()
            (skill / "assets/source").mkdir(parents=True)
            (skill / "scripts/source-manifest.txt").write_text("current.js libs/current.js\n")
            data = b"source content\n" * 20
            meta = json.dumps({
                "sha": "resolved-head",
                "commit": {"committer": {"date": "2026-12-15T00:00:00Z"}},
            }).encode()
            with patch.object(snapshot, "HERE", str(skill / "scripts")), \
                    patch.object(snapshot, "SKILL", str(skill)), \
                    patch.object(snapshot, "fetch", side_effect=[meta, data]) as fetch, \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(snapshot.main(), 0)
            self.assertEqual(fetch.call_args_list[1].args[0],
                             "https://raw.githubusercontent.com/adobecom/milo/resolved-head/libs/current.js")
            self.assertEqual((skill / "assets/source/current.js").read_bytes(), data)
            self.assertIn("commit:      resolved-head",
                          (skill / "assets/source/SOURCE_VERSION").read_text())


if __name__ == "__main__":
    unittest.main()
