"""流式响应聚合的回归用例：python -m unittest discover -s tests"""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.llm_client import LLMClient, _aggregate_stream


def chunk(content=None, tool_calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(
        content=content, tool_calls=tool_calls))])


def tc_delta(index, id=None, name=None, arguments=None):
    fn = SimpleNamespace(name=name, arguments=arguments)
    return SimpleNamespace(index=index, id=id, function=fn)


class AggregateStreamTest(unittest.TestCase):
    def test_text_chunks_are_concatenated_and_reported(self):
        out = []
        resp = _aggregate_stream([chunk("你"), chunk("好"), chunk("!")], out.append)
        self.assertEqual(resp.choices[0].message.content, "你好!")
        self.assertEqual(out, ["你", "好", "!"])
        self.assertIsNone(resp.choices[0].message.tool_calls)

    def test_tool_call_arguments_are_merged_by_index(self):
        chunks = [
            chunk(tool_calls=[tc_delta(0, id="call-1", name="exec_cmd", arguments='{"command"')]),
            chunk(tool_calls=[tc_delta(0, arguments=': "ls"}')]),
        ]
        resp = _aggregate_stream(chunks)
        msg = resp.choices[0].message
        self.assertEqual(len(msg.tool_calls), 1)
        self.assertEqual(msg.tool_calls[0].id, "call-1")
        self.assertEqual(msg.tool_calls[0].function.name, "exec_cmd")
        self.assertEqual(msg.tool_calls[0].function.arguments, '{"command": "ls"}')
        self.assertEqual(msg.model_dump()["tool_calls"][0]["function"]["arguments"], '{"command": "ls"}')

    def test_stream_flag_is_passed_to_sdk_and_aggregated(self):
        client = LLMClient.__new__(LLMClient)
        client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=lambda **kwargs: iter([chunk("A"), chunk("B")]))))
        out = []
        resp = client.chat_completion([{"role": "user", "content": "hi"}], stream=True, on_delta=out.append)
        self.assertEqual(resp.choices[0].message.content, "AB")
        self.assertEqual(out, ["A", "B"])

    def test_cli_stream_switch_reaches_agent(self):
        import app
        cli = app.ChatCLI.__new__(app.ChatCLI)
        from core.conversation import Conversation
        cli.conv = Conversation()
        cli.current_image_path = None
        cli.model = "m"
        cli.use_stream = True
        calls = {}

        def fake_run(conv, model=None, stream=False, on_delta=None):
            calls["stream"] = stream
            calls["on_delta"] = on_delta
            on_delta("流式内容")
            return "流式内容"

        cli.agent = SimpleNamespace(run=fake_run)
        with patch("builtins.print") as p:
            cli.default("hi")
        self.assertTrue(calls["stream"])
        self.assertTrue(callable(calls["on_delta"]))


if __name__ == "__main__":
    unittest.main()
