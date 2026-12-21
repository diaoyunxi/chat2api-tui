"""回归：本地图片按实际格式生成 data URL，不能一律声明为 PNG。"""

import os
import sys
import tempfile
import types
import unittest

sys.modules.setdefault("openai", types.SimpleNamespace(OpenAI=object))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.llm_client import LLMClient  # noqa: E402

SAMPLES = {
    "photo.jpg": (b"\xff\xd8\xff\xe0JFIF" + b"\x00" * 16, "image/jpeg"),
    "photo.png": (b"\x89PNG\r\n\x1a\n" + b"\x00" * 16, "image/png"),
    "anim.gif": (b"GIF89a" + b"\x00" * 16, "image/gif"),
    "pic.webp": (b"RIFF" + b"\x00\x00\x00\x00WEBP" + b"\x00" * 8, "image/webp"),
    "pic.bmp": (b"BM" + b"\x00" * 16, "image/bmp"),
    "unknown.bin": (b"\x00\x01\x02", "image/png"),
}


class TestMultimodalMime(unittest.TestCase):
    def test_data_url_matches_file_content(self):
        with tempfile.TemporaryDirectory() as d:
            for name, (data, mime) in SAMPLES.items():
                with self.subTest(name=name):
                    path = os.path.join(d, name)
                    with open(path, "wb") as f:
                        f.write(data)
                    msg = LLMClient.build_multimodal_message("看图", image_path=path)
                    url = msg["content"][1]["image_url"]["url"]
                    self.assertTrue(url.startswith("data:%s;base64," % mime), (name, url[:40]))

    def test_extensionless_jpeg_uses_magic(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "noext")
            with open(path, "wb") as f:
                f.write(b"\xff\xd8\xff\xe0JFIF" + b"\x00" * 16)
            msg = LLMClient.build_multimodal_message("看图", image_path=path)
            self.assertTrue(msg["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    def test_image_url_is_untouched(self):
        msg = LLMClient.build_multimodal_message("hi", image_url="https://example.com/a.png")
        self.assertEqual(msg["content"][1]["image_url"]["url"], "https://example.com/a.png")


if __name__ == "__main__":
    unittest.main(verbosity=2)
