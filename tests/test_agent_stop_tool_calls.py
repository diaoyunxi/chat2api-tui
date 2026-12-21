"""智能体循环回归用例：python3 -m unittest discover -s tests -v

用轻量 stub 隔离 openai / yaml 依赖，只验证 agent 自身的工具调用处理。
"""

from __future__ import annotations

import json
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_llm_stub = types.ModuleType("core.llm_client")
_llm_stub.LLMClient = object
_config_stub = types.ModuleType("core.config")
_config_stub.get = lambda key, default=None: 5 if key == "max_iterations" else default

# 只在导入 agent 时临时替换依赖。若把 stub 长期留在 sys.modules 里，
# unittest discover 导入其它用例时拿到的是这些残缺模块（缺少
# _aggregate_stream、DEFAULT_CONFIG 等），整个套件无法运行。
with mock.patch.dict(sys.modules, {"core.llm_client": _llm_stub, "core.config": _config_stub}):
    from agent import Agent  # noqa: E402

from core.conversation import Conversation  # noqa: E402


def _call(call_id, name, arguments):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


class _LLM:
    def __init__(self, tool_calls):
        self.tool_calls = tool_calls
        self.calls = 0

    def chat_completion(self, messages, model=None, tools=None, stream=False, on_delta=None):
        self.calls += 1
        calls = self.tool_calls if self.calls == 1 else None
        dumped_calls = [
            {"id": c.id, "function": {"name": c.function.name,
                                      "arguments": c.function.arguments}}
            for c in (calls or [])
        ]
        msg = SimpleNamespace(tool_calls=calls, content="")
        msg.model_dump = lambda: {
            "role": "assistant",
            "content": "",
            "tool_calls": dumped_calls,
        }
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


class _Tools:
    def __init__(self):
        self.executed = []

    def get_tools_schema(self):
        return []

    def execute(self, name, arguments):
        self.executed.append(name)
        return f"result:{name}"


class StopToolCallTest(unittest.TestCase):
    def _run(self, calls):
        llm, tools = _LLM(calls), _Tools()
        conversation = Conversation()
        result = Agent(llm, tools).run(conversation)
        messages = conversation.to_openai_format()
        tool_results = [m for m in messages if m.get("role") == "tool"]
        return result, tools, messages, tool_results

    def test_every_tool_call_has_a_result_after_stop(self):
        result, tools, messages, tool_results = self._run([
            _call("c1", "stop", {"reason": "done"}),
            _call("c2", "read_file", {"path": "x"}),
        ])
        self.assertIn("done", result)
        self.assertEqual(tools.executed, [], "stop 之后的工具不应再执行")
        assistant = next(m for m in messages if m.get("role") == "assistant")
        self.assertEqual(len(assistant["tool_calls"]), 2)
        self.assertEqual([m["tool_call_id"] for m in tool_results], ["c1", "c2"])
        self.assertIn("未执行", tool_results[1]["content"])

    def test_tools_before_stop_still_execute_and_all_results_present(self):
        result, tools, messages, tool_results = self._run([
            _call("c1", "write_file", {"path": "x", "content": "y"}),
            _call("c2", "stop", {"reason": "finished"}),
        ])
        self.assertIn("finished", result)
        self.assertEqual(tools.executed, ["write_file"])
        self.assertEqual([m["tool_call_id"] for m in tool_results], ["c1", "c2"])
        self.assertEqual(tool_results[0]["content"], "result:write_file")


if __name__ == "__main__":
    unittest.main(verbosity=2)
