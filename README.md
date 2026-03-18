# guidebot_mvp

CPU-only guide-robot chatbot using **RAG (LlamaIndex + FAISS + sentence-transformers)** and **llama.cpp** for local GGUF model inference.

## Setup

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `MODEL_GGUF_PATH` to your local GGUF model:

```bash
cp .env.example .env
# edit .env and set MODEL_GGUF_PATH=/absolute/path/to/model.gguf
```

### Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `MODEL_GGUF_PATH` | Yes | — | Path to local `.gguf` model file |
| `N_CTX` | No | `4096` | Context window size |
| `N_THREADS` | No | all CPU cores | Number of CPU threads |
| `TEMPERATURE` | No | `0.2` | Sampling temperature |
| `EMBED_MODEL_NAME` | No | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |
| `DATA_DIR` | No | `src/data` | Directory containing source documents |
| `INDEX_DIR` | No | `index_store` | Directory to store/load the FAISS index |

## Usage

### 1. Build the FAISS index

Place `.txt`, `.md`, or `.pdf` files in `src/data/`, then:

```bash
python -m src.app build-index
```

### 2. Ask a question

```bash
python -m src.app ask "화장실 어디야?"
```

Output includes:
- **Retrieved Sources** — top-k document chunks with similarity scores
- **LLM Output (JSON)** — structured response with `intent`, `reply`, `actions`, `confidence`, `need_clarify`
- **Executed Skills** — simulated skill execution log

## Output Schema

```json
{
  "intent": "find_restroom",
  "reply": "화장실은 1층 로비에서 왼쪽 복도 끝에 있습니다.",
  "actions": [{"skill": "navigate", "destination": "화장실"}],
  "confidence": 0.92,
  "need_clarify": false
}
```

## Allowed Skills

| Skill | Description |
|---|---|
| `navigate` | 지정된 위치로 로봇을 이동 |
| `announce` | 안내 방송 |
| `call_staff` | 담당 직원 호출 |
| `show_map` | 지도 화면 표시 |
| `open_door` | 자동문 열기 |
| `play_video` | 안내 영상 재생 |
| `wait` | 지정 시간 대기 |
| `none` | 액션 없음 |

## Project Structure

```
talos_aibot/
├── .env.example
├── requirements.txt
├── README.md
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── app.py              # CLI entry point
│   ├── config.py            # env var loading
│   ├── data/                # source documents
│   │   └── building_guide.txt
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── llamacpp.py      # llama.cpp GGUF inference
│   │   └── prompts.py       # system & retry prompts
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── indexer.py        # FAISS index build/load
│   │   └── query_engine.py   # RAG retrieval + LLM call
│   └── skills/
│       ├── __init__.py
│       └── registry.py       # allowed skills + execution
└── index_store/              # generated FAISS index (gitignored)
```


```bash
export PULSE_SERVER=unix:/run/user/1000/pulse/native
```