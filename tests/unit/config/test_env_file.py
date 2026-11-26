"""The optional .env loader: simple KEY=VALUE lines, real environment wins."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from smart_quiz.env import load_env_file, parse_env


class EnvFileTests(TestCase):
    def test_parse_skips_comments_and_strips_quotes(self):
        text = '# comment\n\nA=1\nexport B = "two words"\nC=\'x=y\'\nnot a line\nD=\n'
        self.assertEqual(parse_env(text), {"A": "1", "B": "two words", "C": "x=y", "D": ""})

    def test_real_environment_wins_and_empty_values_are_ignored(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"SQ_TEST_KEEP": "terminal"}, clear=False):
            path = Path(tmp) / ".env"
            path.write_text("SQ_TEST_KEEP=file\nSQ_TEST_NEW=file\nSQ_TEST_EMPTY=\n", encoding="utf-8")
            load_env_file(path)
            self.assertEqual(os.environ["SQ_TEST_KEEP"], "terminal")
            self.assertEqual(os.environ["SQ_TEST_NEW"], "file")
            self.assertNotIn("SQ_TEST_EMPTY", os.environ)
        os.environ.pop("SQ_TEST_NEW", None)

    def test_missing_file_is_fine(self):
        load_env_file(Path("does-not-exist/.env"))
