#!/usr/bin/env python3
# core/llm_client.py
import base64
import mimetypes
from openai import OpenAI
from types import SimpleNamespace
from typing import Callable, List, Dict, Optional
from core import config  # 新增


class _AggregatedMessage:
    """把流式增量拼成与非流式 response 同形的消息对象。

    Agent 依赖 message.tool_calls 与 message.model_dump()，因此这里同时提供
    tool_calls 属性和 model_dump()（返回 OpenAI 兼容的 dict）。
    """

    def __init__(self, content: str, tool_calls: list):
        self.content = content
        self.tool_calls = tool_calls or None
        self.role = "assistant"

    def model_dump(self) -> Dict:
        msg: Dict = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in self.tool_calls
            ]
        return msg


def _aggregate_stream(chunks, on_delta: Optional[Callable[[str], None]] = None):
    """聚合一个 OpenAI 流式响应；文本增量交给 on_delta 实时输出。"""
    content_parts: list[str] = []
    tool_calls: dict[int, SimpleNamespace] = {}
    for chunk in chunks:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta is None:
            continue
        text = getattr(delta, "content", None)
        if text:
            content_parts.append(text)
            if on_delta:
                on_delta(text)
        for tc in getattr(delta, "tool_calls", None) or []:
            index = getattr(tc, "index", 0) or 0
            entry = tool_calls.get(index)
            if entry is None:
                entry = SimpleNamespace(id="", function=SimpleNamespace(name="", arguments=""))
                tool_calls[index] = entry
            if getattr(tc, "id", None):
                entry.id = tc.id
            fn = getattr(tc, "function", None)
            if fn is not None:
                if getattr(fn, "name", None):
                    entry.function.name += fn.name
                if getattr(fn, "arguments", None):
                    entry.function.arguments += fn.arguments
    ordered = [tool_calls[i] for i in sorted(tool_calls)]
    return SimpleNamespace(choices=[SimpleNamespace(message=_AggregatedMessage("".join(content_parts), ordered))])


class LLMClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        # 优先使用传入参数，否则从配置文件读取
        self.base_url = base_url or config.get("base_url")
        self.api_key = api_key or config.get("api_key")
        if not self.api_key:
            raise ValueError("API Key 未配置，请在 config.yml 中设置 api_key")
        self.client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=config.get("timeout", 60),
            max_retries=config.get("max_retries", 3),
        )

    def chat_completion(self, messages: List[Dict], model: str | None = None,
                         tools: Optional[List[Dict]] = None, stream: bool = False,
                         on_delta: Optional[Callable[[str], None]] = None):
        if model is None:
            model = config.get("default_model")
        kwargs = {"model": model, "messages": messages, "stream": stream}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        response = self.client.chat.completions.create(**kwargs)
        if not stream:
            return response
        return _aggregate_stream(response, on_delta)

    @staticmethod
    def build_multimodal_message(text: str, image_path: str | None = None, image_url: str | None = None) -> Dict:
        content = [{"type": "text", "text": text}]
        if image_path:
            with open(image_path, "rb") as f:
                raw = f.read()
            b64 = base64.b64encode(raw).decode("utf-8")
            content.append({"type": "image_url", "image_url": {"url": f"data:{_image_mime(image_path, raw)};base64,{b64}"}})
        elif image_url:
            content.append({"type": "image_url", "image_url": {"url": image_url}})
        return {"role": "user", "content": content}


def _image_mime(path: str, data: bytes) -> str:
    """按文件头识别常见图片格式，扩展名兜底，避免把所有图片都声明成 PNG。"""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"BM"):
        return "image/bmp"
    guessed = mimetypes.guess_type(path)[0] if path else None
    return guessed if guessed and guessed.startswith("image/") else "image/png"
