# Feature track

Update this file whenever a feature is added. Keep the list tied to working code so it is easy to know what to study next.

## Step 1 — working foundation (present)

| Feature | Where to follow it |
| --- | --- |
| React and Tailwind classroom UI | `frontend/src/components/`, `frontend/src/styles.css` |
| Register and sign in with email and password | `frontend/src/components/AuthScreen.jsx` → `backend/app/api/routes/auth.py` |
| Argon2 password hashes and expiring JWT bearer tokens | `backend/app/core/security.py` |
| Protected, user-owned conversation history | `backend/app/api/routes/conversations.py` → `backend/app/models/` |
| C teacher replies through one LangChain `ChatOpenAI` call | `backend/app/services/tutor.py` |
| Structured AI replies validated before storage | `backend/app/schemas/tutor.py` → `backend/app/services/tutor.py` |
| Optional LangSmith tracing for prompts, latency, and token usage | `.env.example` → `compose.yaml` → `backend/app/services/tutor.py` |
| Postgres storage and local Docker startup | `backend/app/db/session.py`, `compose.yaml` |

## Step 2 — structured visual replies (present)

| Feature | Where to follow it |
| --- | --- |
| AI replies can include validated bar charts, line charts, and tables | `backend/app/schemas/tutor.py` → `backend/app/services/tutor.py` |
| Visualization data is saved with the conversation and returned by the API | `backend/app/models/message.py` → `backend/app/api/routes/conversations.py` |
| React renders colored charts and comparison tables | `frontend/src/components/TutorVisualization.jsx` |

## Step 3 — streaming replies (present)

| Feature | Where to follow it |
| --- | --- |
| LangChain streams the structured reply; `JsonOutputParser` extracts the growing `answer` text | `backend/app/services/tutor.py` (`stream_answer`) |
| Server-Sent Events endpoint: `delta` events, then `done` with the saved messages, or `error` | `backend/app/api/routes/conversations.py` (`stream_message`) |
| Browser reads the SSE stream from a `POST` with `fetch` and appends text as it arrives | `frontend/src/api.js` (`streamMessage`) → `frontend/src/components/ChatScreen.jsx` |
| Stop button cancels the request; an unfinished reply is not saved | `frontend/src/components/ChatScreen.jsx` |
