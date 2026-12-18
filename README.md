# LLM control plane with RAG

A small gateway that sits between internal teams and language models in a bank-style setting.
Teams ask questions about policy documents and get answers with sources. The gateway decides who may
use which model and document, what it may cost, and what gets logged.

This is a personal learning project, built with AI assistance. All documents, teams and limits are made up.
It contains no employer code or data.

## What it does

| Area | How |
|---|---|
| Access | API key per team (stored as a hash), allowed models per team |
| Document permissions | Filtered by role **before** search, so restricted text never reaches the prompt |
| Limits | Requests per minute and monthly budget per team |
| Safety | Emails, card numbers and phone numbers removed before the model and the log; simple prompt-injection check |
| Retrieval (RAG) | BM25 and character n-gram TF-IDF, joined by reciprocal rank fusion |
| Refusal | No answer when the sources do not cover enough of the question |
| Audit | Every authenticated request stored in SQLite with outcome, sources and cost |
| Models | One interface: an offline extractive provider, and Amazon Bedrock |

    question -> key -> model allowed? -> rate -> budget -> injection check
             -> search permitted documents -> enough evidence? -> model -> audit log

## Run it

    python -m venv .venv
    .venv\Scripts\activate          # Windows (Mac/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    python -m pytest -q
    python eval/run_eval.py
    uvicorn app.main:app --reload

Open http://127.0.0.1:8000/docs and try `/v1/ask` with the key `demo-ops-key` or `demo-risk-key`.
Ask "When is a fraud alert triggered?" with each key: only the risk team gets an answer.

With Docker: `docker build -t llm-control-plane .` then `docker run -p 8000:8000 llm-control-plane`

## Evaluation

15 questions on 4 made-up documents: right source found 9/10, correct answer 9/10, correct refusal 5/5.
This set is far too small to show real-world accuracy.

The miss is useful: "How soon can I get my money back while you look into it?" shares no words with
"provisional credit", so keyword-based search cannot link them.

## Known limits

- Search matches words, not meaning. The next step is embeddings, which should fix the miss above.
- The default provider picks a sentence from the sources. It is not a language model.
- The Bedrock provider is tested with a fake client only. Run it with your own AWS account, model id and
  current prices before you rely on it.
- Requests run one at a time and limits live in SQLite. Use a shared store such as Redis to scale out.
- Demo keys are public. Use a secrets manager and single sign-on for real use.
- Pattern checks miss some personal data and many injection attempts.
- Cost is an estimate at about four characters per token.
