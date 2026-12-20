"""回归用例：/load 只接受合法的会话 ID。"""

import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402


class TestLoadConversationId(unittest.TestCase):
    def setUp(self):
        self.cli = app.ChatCLI.__new__(app.ChatCLI)
        self.cli.current_image_path = None

    def test_traversal_id_is_rejected_before_any_file_access(self):
        with (
            mock.patch("app.os.path.exists") as exists,
            mock.patch.object(app.Conversation, "load") as load,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.cli.do_load("../../../tmp/evil")
        exists.assert_not_called()
        load.assert_not_called()
        self.assertIn("不合法", out.getvalue())

    def test_absolute_and_separator_ids_are_rejected(self):
        for value in ("/etc/passwd", "a/b", "..", "a b", "a.json"):
            with self.subTest(value=value):
                with (
                    mock.patch("app.os.path.exists") as exists,
                    contextlib.redirect_stdout(io.StringIO()) as out,
                ):
                    self.cli.do_load(value)
                exists.assert_not_called()
                self.assertIn("不合法", out.getvalue())

    def test_legal_id_still_loads_from_conversation_dir(self):
        fake_conv = mock.MagicMock()
        fake_conv.messages = []
        with (
            mock.patch("app.os.path.exists", return_value=True),
            mock.patch.object(app.Conversation, "load", return_value=fake_conv) as load,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.cli.do_load("20261220_120000_123456")
        load.assert_called_once_with(
            os.path.join(app.Conversation.DATA_DIR, "20261220_120000_123456.json")
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
