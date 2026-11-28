# Step 3: follow a streamed reply

Before this step, the browser waited for the whole tutor reply. Now the answer text appears while the model is still writing it, the way ChatGPT shows its answers.

Ask any question and watch the answer bubble fill in. Press the square **Stop** button while it is writing: the partial answer disappears and your question returns to the text box, because nothing is saved unless the reply finishes.

Follow one reply through the code:

1. `frontend/src/components/ChatScreen.jsx` adds the question and an empty answer bubble straight away, then calls `api.streamMessage`.
2. `frontend/src/api.js` sends a `POST` to `/api/conversations/{id}/messages/stream` with `fetch`. It reads `response.body` piece by piece and splits it into events at each blank line. The browser's `EventSource` is not used because it only supports `GET` and cannot send the `Authorization` header.
3. `backend/app/api/routes/conversations.py` (`stream_message`) runs the checks that can fail first: blank message, wrong owner and missing API key. These still return normal 422, 404 and 503 responses. Then it returns a `StreamingResponse` with the `text/event-stream` media type.
4. `backend/app/services/tutor.py` (`stream_answer`) builds the chain `model.bind(response_format=TutorReply) | JsonOutputParser()`. The model still writes one JSON object, but `JsonOutputParser` yields a bigger partial dict after each chunk. The service yields only the text added to `answer` since the last chunk.
5. When the model finishes, the complete dict is validated with `TutorReply`, as in step 2. The route saves both messages and sends a final `done` event that contains them. The browser swaps its temporary bubbles for the saved messages, which add the follow-up question and any charts.

What travels over the wire:

```
event: delta
data: {"text": "A pointer "}

event: delta
data: {"text": "stores an address."}

event: done
data: {"question": {...}, "answer": {...}}
```

After the first byte is sent, the HTTP status is already `200`, so a failure partway through arrives as `event: error` with a `detail` message. Neither message is saved.

The non-streaming endpoint `POST /api/conversations/{id}/messages` still works and shares `save_exchange` with the streaming one.
