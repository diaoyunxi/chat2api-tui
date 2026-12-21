"""回归用例：文档中带 `/` 前缀的命令必须被分发，而不是当作聊天消息。"""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402


class SlashCommandParsingTest(unittest.TestCase):
    def setUp(self):
        self.cli = app.ChatCLI.__new__(app.ChatCLI)
        self.cli.use_stream = False

    def test_parseline_resolves_known_command_and_argument(self):
        self.assertEqual(
            self.cli.parseline("/model deepseek-v4-pro"),
            ("model", "deepseek-v4-pro", "model deepseek-v4-pro"),
        )

    def test_onecmd_dispatches_slash_command_instead_of_default(self):
        with mock.patch.object(app.ChatCLI, "default") as default:
            with contextlib.redirect_stdout(io.StringIO()):
                self.cli.onecmd("/stream on")
        default.assert_not_called()
        self.assertTrue(self.cli.use_stream)

    def test_unknown_slash_input_is_still_passed_to_default(self):
        parsed = self.cli.parseline("/notacommand foo")
        self.assertEqual(parsed[0], "")
        self.assertEqual(parsed[2], "/notacommand foo")

    def test_plain_message_is_unchanged(self):
        self.assertEqual(self.cli.parseline("hello"), ("hello", "", "hello"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
