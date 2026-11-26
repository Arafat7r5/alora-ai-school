# Step 2: follow structured charts and tables

The tutor's model call already used `with_structured_output(TutorReply, method="json_schema")`. In this step, `TutorReply` gains a `visualizations` list. Each item must be one of three typed shapes: `bar_chart`, `line_chart`, or `table`. The list is empty when a visual does not help.

Try these questions in separate conversations:

- **Bar chart:** “My C project spends 50 ms compiling, 30 ms linking, and 20 ms testing. Compare the stages.”
- **Line chart:** “My C program took 90 ms, 70 ms, and 50 ms on runs 1, 2, and 3. Show the trend.”
- **Table:** “Compare `&x`, `p`, and `*p` when `int x = 10; int *p = &x;`.”

Follow one reply through the code:

1. `backend/app/services/tutor.py` gives the model rules for when to use each visual and invokes the structured model.
2. `backend/app/schemas/tutor.py` defines the three shapes. Pydantic rejects invalid values, such as a negative chart value or a table row with the wrong number of cells.
3. `backend/app/api/routes/conversations.py` saves the answer text and JSON visualization data with the assistant message. It saves neither message if the model response is invalid.
4. `backend/app/schemas/conversation.py` exposes the visualizations in both the send-message response and conversation history.
5. `frontend/src/components/TutorVisualization.jsx` chooses a React renderer from the `type` field and draws the chart or table. The frontend chooses colors; the model supplies labels and values.

Reload the conversation to see the same visualizations again. The database upgrade in `backend/app/db/migrations.py` adds the nullable JSON column to databases created during step 1.

The schema makes the data shape reliable, but it cannot prove that the numbers are factually correct. The system prompt limits charts to supplied or directly calculated numbers. Inspect the values before relying on a generated comparison.
