from __future__ import annotations

import re
import threading
from typing import Any

from llama_index.core import VectorStoreIndex

from src.skills.registry import ALLOWED_SKILLS, execute_skills

_ACTION_TAG_RE = re.compile(r"\[actions:\s*([^\]]+)\]")


def _build_section_action_map(context: str) -> list[tuple[str, list[dict]]]:
    """Parse context into (section_text, actions) pairs.

    Each [actions: ...] tag is associated with the text lines above it.
    """
    sections: list[tuple[str, list[dict]]] = []
    text_buf: list[str] = []

    for line in context.splitlines():
        tag_match = _ACTION_TAG_RE.search(line)
        if tag_match:
            actions = []
            for skill in tag_match.group(1).split(","):
                skill = skill.strip()
                if skill in ALLOWED_SKILLS:
                    actions.append({"skill": skill})
            section_text = "\n".join(text_buf).strip()
            if section_text:
                sections.append((section_text, actions))
            text_buf.clear()
        else:
            text_buf.append(line)

    if text_buf:
        remaining = "\n".join(text_buf).strip()
        if remaining:
            sections.append((remaining, [{"skill": "idle"}]))

    return sections


def _match_actions(reply: str, actions_from_llm: list[dict], sections: list[tuple[str, list[dict]]]) -> list[dict]:
    """Determine final robot actions.
    
    1. If the LLM successfully output a specific action (not idle/wave), trust the LLM.
    2. Otherwise, check if the reply indicates a direction based on overlap.
    """
    valid_llm_actions = [a for a in actions_from_llm if a.get("skill") not in ("idle", "wave")]
    if valid_llm_actions:
        return valid_llm_actions

    if not sections:
        return [{"skill": "wave"}]

    best_score = 0
    best_actions: list[dict] = [{"skill": "wave"}]

    reply_chars = set(reply)
    for section_text, actions in sections:
        overlap = sum(1 for ch in section_text if ch in reply_chars and ch.strip())
        if overlap > best_score:
            best_score = overlap
            best_actions = actions

    return best_actions


def query(index: VectorStoreIndex, user_query: str, top_k: int = 3,
          tts: bool = False, verbose: bool = False) -> dict[str, Any]:
    """Retrieve context from the FAISS index, generate JSON via llama.cpp, print results."""
    try:
        from src.vision.vision_engine import get_vision_engine
        vision = get_vision_engine()
        if vision:
            vision.is_idle = False
    except Exception:
        vision = None

    try:
        return _query_internal(index, user_query, top_k, tts, verbose)
    finally:
        pass

def _query_internal(index: VectorStoreIndex, user_query: str, top_k: int = 3,
          tts: bool = False, verbose: bool = False) -> dict[str, Any]:
    import time
    t_rag = time.time()
    retriever = index.as_retriever(similarity_top_k=top_k)
    nodes = retriever.retrieve(user_query)

    if verbose:
        print("\n=== Retrieved Sources ===")
    context_parts: list[str] = []
    for i, node in enumerate(nodes, 1):
        score = node.score if node.score is not None else 0.0
        text = node.node.get_content()
        source = node.node.metadata.get("file_name", "unknown")
        if verbose:
            print(f"  [{i}] (score={score:.4f}) {source}")
            print(f"      {text[:120]}{'...' if len(text) > 120 else ''}")
        context_parts.append(text)

    context = "\n---\n".join(context_parts)
    sections = _build_section_action_map(context)

    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

    if verbose:
        print("\n=== Generating Response (Streaming) ===")

    from src.config import LLM_TYPE
    if LLM_TYPE == "trt_llm":
        from src.llm.tensorrt_llm_runner import get_generator
    else:
        from src.llm.llamacpp import get_generator
        
    generator = get_generator()

    engine = None
    if tts:
        from src.tts.engine import get_tts_engine
        engine = get_tts_engine()

    print(f"  ⚡ RAG 검색: {time.time() - t_rag:.2f}s")

    result = {}
    reply_full = ""
    t_llm = time.time()
    first_token_time = None

    print(f"  {GREEN}{BOLD}💬 ", end="")
    try:
        # LLM Engine에서 문장을 실시간(Streaming)으로 뽑아옴
        for event_type, content in generator.generate_stream(user_query=user_query, context=context):
            if event_type == "sentence":
                if first_token_time is None:
                    first_token_time = time.time()
                print(content, end=" ", flush=True)
                reply_full += content + " "
                if engine:
                    engine.speak_stream(content)
            elif event_type == "json":
                result = content
    except AttributeError:
        # Fallback to older generate_json if generator doesn't support stream
        result = generator.generate_json(user_query=user_query, context=context)
        reply_full = result.get("reply", "")
        print(f"{reply_full}", end="")
        if engine and reply_full:
            engine.speak_stream(reply_full)

    print(f"{RESET}")
    t_llm_done = time.time()
    reply_trimmed = reply_full.strip()
    result["reply"] = reply_trimmed
    
    # [DASHBOARD]
    try:
        from src.web.dashboard import add_log
        if reply_trimmed:
            add_log("LLM", reply_trimmed)
    except Exception: pass

    llm_actions = result.get("actions", [])
    result["actions"] = _match_actions(reply_full, llm_actions, sections)
    
    if verbose:
        import json
        print("\n=== LLM Output (JSON) ===")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    actions = result.get("actions", [])
    skill_names = [a.get("skill", "idle") for a in actions if a.get("skill") != "idle"]

    if skill_names:
        print(f"  {YELLOW}🤖 {', '.join(skill_names)}{RESET}")

    skill_thread = None
    if actions:
        def _run_skills():
            # [DASHBOARD]
            try:
                if skill_names:
                    from src.web.dashboard import add_log
                    add_log("SKILL", f"Action: {', '.join(skill_names)}")
            except Exception: pass

            logs = execute_skills(actions)
            if verbose:
                for line in logs:
                    print(line)
        skill_thread = threading.Thread(target=_run_skills, daemon=True)
        skill_thread.start()

    if skill_thread is not None:
        skill_thread.join()

    if engine:
        engine.wait_stream_done()

    try:
        from src.vision.vision_engine import get_vision_engine
        vision = get_vision_engine()
        if vision:
            vision.is_idle = True
            print("  [Vision] Tracking resumed.")
    except Exception:
        pass

    return result
