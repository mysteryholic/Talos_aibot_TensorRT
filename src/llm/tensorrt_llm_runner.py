from __future__ import annotations

import json
import re
import os
from typing import Any, Iterator

import torch
# TensorRT-LLM은 전용 컨테이너 환경에서만 작동합니다.
try:
    import tensorrt_llm
    from tensorrt_llm.runtime import ModelRunnerCpp
    _TRT_AVAILABLE = True
except ImportError as e:
    import traceback
    print("\n--- [DEBUG] tensorrt_llm import ERROR ---")
    traceback.print_exc()
    print("-----------------------------------------\n")
    _TRT_AVAILABLE = False
    _TRT_ERROR = str(e)

from src.llm.prompts import SYSTEM_PROMPT
from src.skills.registry import validate_actions
from src.config import TEMPERATURE, LLM_MODEL_PATH

# 로봇이 반드시 응답해야 하는 JSON 키값들
_REQUIRED_KEYS = {"intent", "reply", "actions", "confidence", "need_clarify"}

class TensorRTLLMGenerator:
    """Jetson Orin에 최적화된 스트리밍 LLM 엔진 클래스"""
    
    def __init__(self, engine_dir: str, temperature: float = 0.5):
        if not _TRT_AVAILABLE:
            raise ImportError(f"TensorRT-LLM 로드 실패. 내부 에러 사유: {_TRT_ERROR}")

        self._temperature = temperature
        self._max_new_tokens = 200
        
        print(f"  [TRT-LLM] Loading engine from: {engine_dir}")
        # C++ 런타임을 통해 엔진을 로드합니다 (속도가 가장 빠릅니다)
        self._runner = tensorrt_llm.runtime.ModelRunnerCpp.from_dir(
            engine_dir=engine_dir,
            rank=0,
            kv_cache_free_gpu_memory_fraction=0.2  # [필수 추가] 여유 VRAM의 20%만 쓰도록 제한하여 TTS/STT 메모리 확보
        )
        print("  [TRT-LLM] Real-time Intelligence Engine Loaded!")
        
        print("  [TRT-LLM] Loading Tokenizer...")
        from transformers import AutoTokenizer
        self.tokenizer = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-7B-Instruct")

    def _build_prompt(self, user_query: str, context: str) -> str:
        """Qwen2.5 ChatML 포맷으로 프롬프트 조립"""
        return (
            f"<|im_start|>system\n{SYSTEM_PROMPT}<|im_end|>\n"
            f"<|im_start|>user\n[문맥정보]\n{context}\n\n[사용자질문]\n{user_query}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )

    def _extract_json(self, text: str) -> dict[str, Any] | None:
        """생성된 텍스트에서 JSON 부분만 추출"""
        match = re.search(r"\{[\s\S]*\}", text)
        if not match: return None
        try:
            return json.loads(match.group())
        except: return None

    def generate_stream(
        self,
        user_query: str,
        context: str,
    ) -> Iterator[tuple[str, Any]]:
        """문장 단위 실시간 TTS 송출을 위한 제너레이터"""
        prompt_str = self._build_prompt(user_query, context)
        input_ids = self.tokenizer.encode(prompt_str, return_tensors="pt", add_special_tokens=False).to(torch.int32)
        prompt_len = input_ids.shape[1]
        
        # 실제 스트리밍 생성 시작
        outputs = self._runner.generate(
            batch_input_ids=[input_ids[0]],
            max_new_tokens=self._max_new_tokens,
            temperature=self._temperature,
            end_id=151645,  # Qwen2.5 <|im_end|> 토큰
            pad_id=151643,
            streaming=True
        )

        full_text = ""
        reply_buffer = ""
        
        # [수정됨] 스트리밍 중 에러를 유발했던 변수를 루프 진입 전 반드시 초기화합니다.
        yielded_reply_len = 0
        
        for output in outputs:
            if isinstance(output, torch.Tensor):
                # Flatten the tensor array and slice off the prompt input
                output_ids = output.flatten().tolist()
                if len(output_ids) >= prompt_len:
                    output_ids = output_ids[prompt_len:]
                current_text = self.tokenizer.decode(output_ids, skip_special_tokens=True)
            elif isinstance(output, str):
                current_text = output
            else:
                current_text = str(output)
                
            # [수정됨] 멀티바이트(한글) 토큰이 잘려서 깨지는 일시적 디코딩 에러 무시
            if current_text.endswith('\ufffd'):
                continue

            full_text = current_text
            
            # JSON 텍스트에서 "reply": "..." 안의 내용만 실시간으로 추출
            reply_match = re.search(r'"reply"\s*:\s*"((?:[^"\\]|\\.)*)', full_text)
            if reply_match:
                reply_so_far = reply_match.group(1)
                new_reply_text = reply_so_far[yielded_reply_len:]
                if not new_reply_text: 
                    continue
                
                # 역슬래시 이스케이프 제거
                new_reply_text = new_reply_text.replace('\\n', ' ').replace('\\"', '"')
                
                reply_buffer += new_reply_text
                yielded_reply_len = len(reply_so_far)
                
                # 문장이 완성되었는지 확인하여 TTS로 보냄
                if any(p in reply_buffer for p in [". ", "? ", "! ", "\n"]):
                    parts = re.split(r'(?<=[.?!])\s+|\n', reply_buffer)
                    for sent in parts[:-1]:
                        clean_sent = sent.strip()
                        if clean_sent:
                            yield ("sentence", clean_sent)
                    reply_buffer = parts[-1]

        # 마지막 남은 텍스트(문장) 처리
        if reply_buffer.strip():
            yield ("sentence", reply_buffer.strip())

        # 최종적으로 완성된 JSON 데이터 분석 및 '기술(Skill)' 실행
        parsed = self._extract_json(full_text)
        if parsed and _REQUIRED_KEYS.issubset(parsed.keys()):
            parsed["actions"] = validate_actions(parsed.get("actions", []))
            yield ("json", parsed)
        else:
            yield ("json", {"intent": "chat", "reply": "네, 알겠습니다.", "actions": []})

_instance: TensorRTLLMGenerator | None = None

def get_generator() -> TensorRTLLMGenerator:
    global _instance
    if _instance is None:
        # 드디어 모든 설정이 연동된 완벽한 인스턴스를 생성합니다.
        _instance = TensorRTLLMGenerator(
            engine_dir=LLM_MODEL_PATH,
            temperature=TEMPERATURE
        )
    return _instance