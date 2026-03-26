"""
CLI entry point for guidebot_mvp.

Usage:
    python -m src.app build-index
    python -m src.app ask "화장실 어디야?"
    python -m src.app ask --tts "화장실 어디야?"
    python -m src.app chat
    python -m src.app chat --tts
    python -m src.app listen --tts
"""
from __future__ import annotations

import argparse
import sys
import time


def _preload(tts: bool = False) -> None:
    """Preload heavy models and warm up CUDA so first query is fast."""
    import time
    # 1. 먼저 config에서 공통 설정만 가져옵니다. (에러 유발자 MODEL_GGUF_PATH는 여기서 부르면 안 됩니다!)
    from src.config import LLM_TYPE, INDEX_DIR, EMBED_MODEL_NAME, EMBED_DEVICE
    from src.rag.indexer import load_index

    print(f"Preloading models (Engine: {LLM_TYPE}) ...")
    t0 = time.time()

    # 2. [중요] 여기서 조건에 따라 '필요한 엔진만' 임포트합니다. 
    # 이렇게 해야 안 쓰는 엔진 파일(llamacpp.py)을 읽다가 에러 나는 걸 막을 수 있습니다.
    if LLM_TYPE == "trt_llm":
        from src.llm.tensorrt_llm_runner import get_generator
    else:
        from src.llm.llamacpp import get_generator

    # 3. 모델 로드 및 인덱스 로드
    generator = get_generator()
    index = load_index(index_dir=INDEX_DIR, embed_model_name=EMBED_MODEL_NAME, embed_device=EMBED_DEVICE)
    
    if tts:
        from src.tts.engine import get_tts_engine
        get_tts_engine()

    try:
        from src.vision.vision_engine import get_vision_engine
        get_vision_engine()
    except Exception as e:
        print(f"  [Vision] Initialization skipped: {e}")

    print("  Warming up (dummy inference) ...")
    retriever = index.as_retriever(similarity_top_k=1)
    retriever.retrieve("warmup")
    
    # 워밍업 실행
    if hasattr(generator, "generate_stream"):
        for _ in generator.generate_stream(user_query="안녕", context="테스트"):
            pass
    else:
        generator.generate_json(user_query="안녕", context="테스트")
    
    if tts:
        from src.tts.engine import get_tts_engine
        engine = get_tts_engine()
        engine.synthesize_to_file("워밍업", "/tmp/_warmup.wav")

    print(f"  Ready in {time.time() - t0:.1f}s\n")
    
    # [DASHBOARD] Start web dashboard
    try:
        from src.web.dashboard import start_dashboard, add_log
        start_dashboard()
        add_log("SYS", "Talos AIBot Dashboard is READY.")
    except Exception as e:
        print(f"  [Dashboard] Failed to start: {e}")
        
    return index


def cmd_build_index() -> None:
    from src.config import DATA_DIR, INDEX_DIR, EMBED_MODEL_NAME, EMBED_DEVICE
    from src.rag.indexer import build_index

    print(f"Building index from '{DATA_DIR}' -> '{INDEX_DIR}' ...")
    build_index(data_dir=DATA_DIR, index_dir=INDEX_DIR, embed_model_name=EMBED_MODEL_NAME, embed_device=EMBED_DEVICE)
    print("Done.")


def cmd_ask(question: str, tts: bool = False) -> None:
    from src.config import INDEX_DIR, EMBED_MODEL_NAME, EMBED_DEVICE
    from src.rag.indexer import load_index
    from src.rag.query_engine import query

    index = load_index(index_dir=INDEX_DIR, embed_model_name=EMBED_MODEL_NAME, embed_device=EMBED_DEVICE)
    query(index, user_query=question, tts=tts)


def cmd_chat(tts: bool = False) -> None:
    from src.rag.query_engine import query

    index = _preload(tts=tts)

    print("[chat mode] Type a question (Ctrl+C or 'quit' to exit)\n")
    try:
        while True:
            text = input("You > ").strip()
            if not text:
                continue
            if text.lower() in ("quit", "exit", "q"):
                break
            t0 = time.time()
            query(index, user_query=text, tts=tts)
            print(f"  ({time.time() - t0:.1f}s)\n")
    except (KeyboardInterrupt, EOFError):
        print("\n\nBye!")
        import os
        os._exit(0)


def cmd_listen(tts: bool = False, playback: bool = False) -> None:
    from src.rag.query_engine import query
    from src.stt.engine import get_stt_engine
    import numpy as np

    index = _preload(tts=tts)
    stt = get_stt_engine()

    # STT CUDA 워밍업 (첫 추론 JIT 컴파일 지연 제거)
    print("  STT warming up ...")
    _dummy = np.zeros(16000, dtype=np.float32)  # 1초 무음
    stt.transcribe(_dummy)
    print("  STT ready!")

    CYAN = "\033[36m"
    BOLD = "\033[1m"
    RESET = "\033[0m"
    DIM = "\033[2m"

    print(f"{DIM}[listen] Ctrl+C to quit{RESET}\n")
    try:
        while True:
            text = stt.listen(playback=playback)
            if not text:
                continue
            print(f"\n{BOLD}{CYAN}  🎤 \"{text}\"{RESET}")
            t0 = time.time()
            query(index, user_query=text, tts=tts)
            print(f"{DIM}  ── 총 응답시간: {time.time() - t0:.1f}s ──{RESET}\n")
    except KeyboardInterrupt:
        print("\n\nBye!")
        import os
        os._exit(0)

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="guidebot_mvp",
        description="Guide-robot chatbot: RAG + llama.cpp on GPU",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("build-index", help="Build FAISS index from documents in DATA_DIR")

    ask_parser = sub.add_parser("ask", help="Ask the guide-bot a question")
    ask_parser.add_argument("question", type=str, help="User question (Korean)")
    ask_parser.add_argument("--tts", action="store_true", help="Speak the reply aloud via TTS")

    chat_parser = sub.add_parser("chat", help="Interactive text chat (models loaded once)")
    chat_parser.add_argument("--tts", action="store_true", help="Speak the reply aloud via TTS")

    listen_parser = sub.add_parser("listen", help="Voice conversation: mic → STT → RAG+LLM (→ TTS)")
    listen_parser.add_argument("--tts", action="store_true", help="Speak the reply aloud via TTS")
    listen_parser.add_argument("--playback", action="store_true", help="Play back recorded audio before transcribing")

    args = parser.parse_args()

    if args.command == "build-index":
        cmd_build_index()
    elif args.command == "ask":
        cmd_ask(args.question, tts=args.tts)
    elif args.command == "chat":
        cmd_chat(tts=args.tts)
    elif args.command == "listen":
        cmd_listen(tts=args.tts, playback=args.playback)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
