import os
import stat
import tempfile
import unittest
from pathlib import Path

from integrations.xiaohongshu.cli import cookie_fields, read_cookie, remove_cookie, save_cookie


VALID = "a1=value-a1; web_session=value-session; webId=value-web"


class CookieCliStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = Path(self.temp.name) / ".env"

    def tearDown(self):
        self.temp.cleanup()

    def test_save_cookie_creates_private_env(self):
        save_cookie(VALID, self.env)
        self.assertEqual(read_cookie(self.env), VALID)
        self.assertEqual(stat.S_IMODE(self.env.stat().st_mode), 0o600)

    def test_preserves_other_env_settings(self):
        self.env.write_text("OPENAI_API_KEY=keep-me\nXHS_COOKIE=old\nMODE=dev\n", encoding="utf-8")
        save_cookie(VALID, self.env)
        contents = self.env.read_text(encoding="utf-8")
        self.assertIn("OPENAI_API_KEY=keep-me", contents)
        self.assertIn("MODE=dev", contents)
        self.assertEqual(contents.count("XHS_COOKIE="), 1)
        self.assertEqual(read_cookie(self.env), VALID)

    def test_round_trips_special_env_characters(self):
        cookie = "a1=abc; web_session=def; marker=$VALUE#fragment; quoted=it's\\ok"
        save_cookie(cookie, self.env)
        self.assertEqual(read_cookie(self.env), cookie)
        from dotenv import dotenv_values
        self.assertEqual(dotenv_values(self.env)["XHS_COOKIE"], cookie)

    def test_rejects_multiline_cookie(self):
        with self.assertRaises(ValueError):
            save_cookie("a1=abc; web_session=def\nINJECTED=yes", self.env)

    def test_rejects_cookie_without_required_fields(self):
        with self.assertRaises(ValueError):
            save_cookie("foo=bar", self.env)
        self.assertFalse(self.env.exists())

    def test_remove_preserves_other_settings(self):
        self.env.write_text("MODE=dev\nXHS_COOKIE=secret\nOTHER=yes\n", encoding="utf-8")
        self.assertTrue(remove_cookie(self.env))
        self.assertEqual(self.env.read_text(encoding="utf-8"), "MODE=dev\nOTHER=yes\n")

    def test_remove_missing_cookie_is_noop(self):
        self.env.write_text("MODE=dev\n", encoding="utf-8")
        self.assertFalse(remove_cookie(self.env))

    def test_cookie_fields_split_only_first_equals(self):
        fields = cookie_fields("a1=one=two; web_session=three")
        self.assertEqual(fields["a1"], "one=two")
        self.assertEqual(fields["web_session"], "three")


if __name__ == "__main__":
    unittest.main()
