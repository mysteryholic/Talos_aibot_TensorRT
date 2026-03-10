from __future__ import annotations

import json
import re
from typing import Any

from llama_cpp import Llama

from src.llm.prompts import SYSTEM_PROMPT, RETRY_PROMPT
from src.skills.registry import ALLOWED_SKILLS, validate_actions

_REQUIRED_KEYS = {"intent", "reply", "actions", "confidence", "need_clarify"}


class LlamaCppGenerator:
    def __init__(
        self,
        model_path: str,
        n_ctx: int,
        n_threads: int,
        temperature: float,
        n_gpu_layers: int = -1,
        chat_format: str = "chatml",
    ):
        self._temperature = temperature
        self._llm = Llama(
            model_path=model_path,
            n_ctx=n_ctx,
            n_threads=n_threads,
            n_gpu_layers=n_gpu_layers,
            n_batch=512,
            chat_format=chat_format,
            verbose=False,
        )
        self._supports_chat = hasattr(self._llm, "create_chat_completion")

    def _call_llm(self, messages: list[dict[str, str]], max_tokens: int = 256) -> str:
        if self._supports_chat:
            resp = self._llm.create_chat_completion(
                messages=messages,
                max_tokens=max_tokens,
                temperature=self._temperature,
                stop=["```", "\n\n\n"],
            )
            return resp["choices"][0]["message"]["content"].strip()

        prompt = self._build_prompt(messages)
        resp = self._llm(
            prompt,
            max_tokens=max_tokens,
            temperature=self._temperature,
            stop=["```", "\n\n\n", "<|im_end|>"],
        )
        return resp["choices"][0]["text"].strip()

    @staticmethod
    def _build_prompt(messages: list[dict[str, str]]) -> str:
        parts: list[str] = []
        for m in messages:
            role = m["role"]
            content = m["content"]
            parts.append(f"<|im_start|>{role}\n{content}<|im_end|>")
        parts.append("<|im_start|>assistant\n")
        return "\n".join(parts)

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any] | None:
        """Find the first {...} block and parse it."""
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return None
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return None

    @staticmethod
    def _validate_schema(data: dict[str, Any]) -> dict[str, Any] | None:
        if not _REQUIRED_KEYS.issubset(data.keys()):
            return None
        data["actions"] = validate_actions(data.get("actions", []))
        data["confidence"] = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
        data["need_clarify"] = bool(data.get("need_clarify", False))
        return data

    def generate_json(
        self,
        user_query: str,
        context: str,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        sys_prompt = system_prompt or SYSTEM_PROMPT
        user_content = (
            f"[Retrieved Context]\n{context}\n\n[User Question]\n{user_query}"
        )
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_content},
        ]

        raw = self._call_llm(messages)
        parsed = self._extract_json(raw)
        if parsed is not None:
            result = self._validate_schema(parsed)
            if result is not None:
                return result

        retry_messages = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": RETRY_PROMPT},
        ]
        raw_retry = self._call_llm(retry_messages)
        parsed_retry = self._extract_json(raw_retry)
        if parsed_retry is not None:
            result = self._validate_schema(parsed_retry)
            if result is not None:
                return result

        return {
            "intent": "unknown",
            "reply": "죄송합니다. 응답을 처리하지 못했습니다. 다시 시도해 주세요.",
            "actions": [],
            "confidence": 0.0,
            "need_clarify": False,
        }


_instance: LlamaCppGenerator | None = None


def get_generator() -> LlamaCppGenerator:
    global _instance
    if _instance is None:
        from src.config import MODEL_GGUF_PATH, N_CTX, N_THREADS, TEMPERATURE, N_GPU_LAYERS, CHAT_FORMAT

        _instance = LlamaCppGenerator(
            model_path=MODEL_GGUF_PATH,
            n_ctx=N_CTX,
            n_threads=N_THREADS,
            temperature=TEMPERATURE,
            n_gpu_layers=N_GPU_LAYERS,
            chat_format=CHAT_FORMAT,
        )
    return _instance
