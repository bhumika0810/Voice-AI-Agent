# 3-minute demo script

**Before recording**

1. In `.env`: `LLM_PROVIDER=groq`, `EMBEDDINGS=e5`, and your key.
2. Run `make demo-video` and open http://localhost:8501. Seven calls are already made; three are left.
3. Do one full practice run. The model's answers are then cached and come back at once. Then stop the app and run `make demo-video` again.
4. Have your two LangSmith traces open in other tabs, and a terminal in the project folder.

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the **Call simulator** tab | "This agent calls repair customers and confirms tomorrow's visits. The model only understands language. Python and SQL make every decision." |
| 0:15 | Choose **Arjun Das**, click **Start call**, click **1 Confirm**. Type `How much will the repair cost?`, click **Say it** | "It searches the FAQ and price list. There is a visit fee, but no repair cost, so it says it does not know and passes the case to a human." |
| 0:45 | Choose **Kavita Shah**, **Start call**, **3 Reschedule**. Type `I want the 9 to 11 slot`, **Say it** | "That slot is full. It never moves anyone. It offers only slots that are really free." |
| 1:00 | Type `2 to 4. AC thanda nahi kar raha, Shiv Mandir ke paas`, **Say it**. Point at the JSON | "Hinglish in, structured JSON out: slot, problem and landmark." |
| 1:20 | Choose **Rahul Mehta**, **Start call**, **1 Confirm**. Type `Fridge se jalne ki smell aa rahi hai`, **Say it**. Point at the graph path | "Burning smell. Safety comes first: the warning is immediate and the case is urgent. A keyword rule catches this even if the model is down." |
| 1:45 | Open **Schedule board** | "Green is confirmed, striped lilac is held, and each cell has its reason. Suresh cancelled, so 11 to 13 has a free place." |
| 1:55 | Click **Offer a free slot to the next waiting customer**. The new call opens by itself. Click **1 Accept**. Type `Fridge is not cooling, near Metro Station`, **Say it** | "Farah has the highest priority and wanted this slot. She is booked only after she accepts." |
| 2:15 | Open **Human queue**. On Rahul's case choose **Confirm**, type the note `Technician told about burning smell`, click **Resolve and resume** | "Urgent cases come first. The graph was paused in PostgreSQL, and my decision resumes it." |
| 2:30 | In the terminal run `make show-data` | "The SQL schedule by technician, one MongoDB document, and the query for cases sent to a human. A unique index makes double booking impossible." |
| 2:45 | Show the two LangSmith traces | "One successful call, and one where I made the model time out on purpose. It retries once and ends safely with a human." |
| 2:55 | Show `RESULTS.md` | "All eight test cases, with real output. Thank you." |

Say "all eight" only if `RESULTS.md` shows every case as PASS with the Groq model.
