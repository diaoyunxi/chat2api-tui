"""回归用例：config.yml 的 timeout / max_retries 必须真正作用于 OpenAI 客户端。"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import config  # noqa: E402
from core import llm_client  # noqa: E402


class TestClientOptions(unittest.TestCase):
    def test_timeout_and_max_retries_are_passed_to_openai(self):
        cfg = {"base_url": "http://127.0.0.1:8080/v1", "api_key": "sk-test", "timeout": 12, "max_retries": 5}
        with (
            mock.patch.object(config, "get", side_effect=lambda key, default=None: cfg.get(key, default)),
            mock.patch.object(llm_client, "OpenAI") as fake_openai,
        ):
            llm_client.LLMClient()
        fake_openai.assert_called_once_with(
            base_url="http://127.0.0.1:8080/v1",
            api_key="sk-test",
            timeout=12,
            max_retries=5,
        )

    def test_defaults_are_available_without_config_file(self):
        self.assertEqual(config.DEFAULT_CONFIG["timeout"], 60)
        self.assertEqual(config.DEFAULT_CONFIG["max_retries"], 3)
        with (
            mock.patch.object(config, "load_config", return_value=config.DEFAULT_CONFIG.copy()),
            mock.patch.object(llm_client, "OpenAI") as fake_openai,
        ):
            llm_client.LLMClient(base_url="http://localhost/v1", api_key="sk-x")
        self.assertEqual(fake_openai.call_args.kwargs["timeout"], 60)
        self.assertEqual(fake_openai.call_args.kwargs["max_retries"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
