"""dashboard.py profile / check / build, offline: the connection is the fake from test_dashboard_build."""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))

from sdc import cli  # noqa: E402
from test_dashboard_build import HUB, FakeConn  # noqa: E402


class Ctx(FakeConn):
    signin = None
    project_id = "P"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def user(self):
        return {"fullName": "Test User"}


def run(*argv):
    out = io.StringIO()
    code = 0
    with mock.patch.object(cli.Connection, "from_env", return_value=Ctx()) as from_env, \
            contextlib.redirect_stdout(out):
        try:
            cli.main(list(argv))
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue(), from_env


class Cli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.spec = os.path.join(self.tmp, "hub.json")
        with open(self.spec, "w") as f:
            json.dump(HUB, f)

    def test_whoami(self):
        code, out, _ = run("whoami")
        self.assertEqual(code, 0)
        self.assertIn("Test User", out)

    def test_auth_method_is_passed_to_the_platform_sign_in(self):
        _, _, from_env = run("--auth-method", "sso", "whoami")
        from_env.assert_called_once_with(auth_method="sso")

    def test_profile_writes_attributes_and_metrics(self):
        target = os.path.join(self.tmp, "ds.json")
        code, out, _ = run("profile", "Enterprise Performance Hub", "-o", target)
        self.assertEqual(code, 0)
        with open(target) as f:
            prof = json.load(f)
        self.assertEqual(len(prof["attributes"]), 4)
        self.assertIn("metrics", out)

    def test_check_passes_on_the_example(self):
        code, out, _ = run("check", self.spec)
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("OK:"))

    def test_check_reports_unknown_names(self):
        bad = dict(HUB, pages=json.loads(json.dumps(HUB["pages"])))
        items = [i for page in bad["pages"] for i in page["items"]]
        next(i for i in items if i["id"] == "by_line")["zones"]["yAxis"] = "Product Lines"   # not in the dataset
        with open(self.spec, "w") as f:
            json.dump(bad, f)
        code, out, _ = run("check", self.spec)
        self.assertEqual(code, 2)
        self.assertIn("Spec problems", out)
        self.assertIn("Product Lines", out)

    def test_build_without_verify(self):
        code, out, _ = run("build", self.spec, "--no-verify")
        self.assertEqual(code, 0, out)
        self.assertIn("Saved", out)

    def test_check_reads_a_utf8_spec_with_or_without_a_bom(self):
        # Windows PowerShell 5.1 saves files with a BOM; the locale code page (cp1252) can't read UTF-8 text
        spec = dict(HUB, name="Performance Hub — “regional” view")
        for encoding in ("utf-8", "utf-8-sig"):
            with self.subTest(encoding=encoding):
                with open(self.spec, "w", encoding=encoding) as f:
                    json.dump(spec, f, ensure_ascii=False)
                code, out, _ = run("check", self.spec)
                self.assertEqual(code, 0, out)

    def test_spec_project_id_overrides_the_environment(self):
        with open(self.spec, "w") as f:
            json.dump(dict(HUB, project_id="A" * 32), f)
        with mock.patch.dict(os.environ, {}):
            run("check", self.spec)
            self.assertEqual(os.environ.get("MSTR_PROJECT_ID"), "A" * 32)


if __name__ == "__main__":
    unittest.main()
