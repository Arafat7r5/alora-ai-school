# Alora: learn AI application tools by building a C tutor

This repository is a growing classroom project. Each step adds one working feature, and [`FEATURES.md`](FEATURES.md) records what exists. Start learning from [`docs/step-01-follow-the-code.md`](docs/step-01-follow-the-code.md), then follow [structured charts and tables](docs/step-02-structured-visualizations.md).

## Run the app

1. If `.env` is absent, copy `.env.example` to `.env` at the repository root.
2. Replace `JWT_SECRET_KEY` with a random secret of at least 32 characters.
3. Add an `OPENAI_API_KEY` to enable tutor replies. Registration and sign in work without it, but sending a message will show a setup error.
4. Run `docker compose up --build`.
5. Open [http://localhost:5173](http://localhost:5173). The API docs are at [http://localhost:8000/docs](http://localhost:8000/docs).

The OpenAI API call uses the model set by `OPENAI_MODEL` (default: `gpt-4.1-mini`). Provider usage may have a cost. Keep `.env` private.

To inspect tutor calls in LangSmith, set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` in `.env`, then restart the API with `docker compose up --build`. Send a tutor message and open the `alora-c-tutor` tracing project (or the name in `LANGSMITH_PROJECT`). Open the `c_tutor_reply` run to see its prompt and model response; the nested model run shows latency and token usage. Traces include student questions and conversation context, so enable tracing only when that data may be sent to your LangSmith workspace. If your LangSmith account uses a non-US region, set `LANGSMITH_ENDPOINT` to your region's API URL as described in [LangSmith's tracing guide](https://docs.langchain.com/langsmith/trace-with-langchain).

## Follow one question through the code

```text
frontend/src/components/ChatScreen.jsx     form and conversation UI
  → frontend/src/api.js                    HTTP request with bearer token
  → backend/app/api/routes/conversations.py  ownership check and message persistence
  → backend/app/services/tutor.py            C teacher prompt and LangChain model call
  → backend/app/models/                    Postgres rows
```

For authentication, follow `AuthScreen.jsx` → `api.js` → `backend/app/api/routes/auth.py` → `backend/app/core/security.py`.

## Project map

```text
backend/app/
  main.py                     FastAPI app and middleware
  api/router.py               /api router registration
  api/routes/                 auth, conversation, health endpoints
  schemas/                    Pydantic request and response models
  schemas/tutor.py             validated AI reply and visualization shapes
  models/                     SQLAlchemy User, Conversation, Message tables
  core/config.py              environment settings
  core/security.py            password hashing and JWT validation
  db/base.py                  SQLAlchemy declarative base
  db/session.py               database connection and request session
  services/tutor.py           LangChain call and C teaching prompt
frontend/src/
  App.jsx                    session entry point
  api.js                     all HTTP calls
  components/AuthScreen.jsx  registration and sign in
  components/ChatScreen.jsx  conversation UI
  components/TutorVisualization.jsx  bar charts, line charts, and tables
  styles.css                 Tailwind and small custom styles
```

## Current boundaries

The tutor still uses one model call. It has no agent, graph, tool calling, retrieval, or file upload yet. Database tables are created automatically on API startup; an existing message table gains a nullable JSON visualization column when the API starts. A dedicated migration system should replace this classroom upgrade before further schema changes. JWTs live in browser session storage and expire after 24 hours. This is a learning starter, not a production authentication design.

The tutor receives the latest 12 messages in a conversation. Its structured response must contain a nonblank answer, one short follow-up question, and a list of zero to three validated bar charts, line charts, or tables. Charts use numbers supplied by the student or calculated from those numbers; the tutor must not invent measurements. The API stores visualization data separately from the answer text, so it survives a reload. Invalid or failed AI calls store neither the question nor an answer, so you can retry them.
