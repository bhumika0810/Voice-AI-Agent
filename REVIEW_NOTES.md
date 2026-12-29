# Review notes

## Design choices

| Choice | Why | Alternative, and why not |
|---|---|---|
| The LLM only extracts; code decides | Decisions are repeatable, testable and explainable | An agent that picks its own tools: flexible, but it could book or skip a safety step by mistake |
| One graph per call, scheduler outside it | A call is one conversation; the schedule needs all calls finished | One graph for all ten calls: a single stuck customer would block everyone |
| `interrupt()` for customer and human | One way to pause, and state is saved each time | One graph run per sentence: also works, but routing would have to rebuild where it was |
| `listen` and `await_human` do nothing else | LangGraph re-runs a node from its start when it resumes, so side effects there would happen twice | Interrupt inside `human_handoff`: the queue entry would be written again on resume |
| A `todo` list planned by the guard | One sentence can cancel, ask a question and report danger; each is handled, in priority order | Route to one node only: the rest of the sentence would be lost |
| Safety is keywords OR the model | Each covers the other's misses, and keywords work in an outage | Model only: unsafe in an outage. Keywords only: misses new wording |
| Partial unique index | The database guarantees no double booking, whatever the code does | Check in Python first: two calls can both see "free" |
| Try again on `UniqueViolation` | Short and safe under load | Lock the whole table: correct but slower |
| `held` for every human case | Nobody is sent to an unsettled visit, and the slot is not lost | Keep `confirmed`: a technician could go to a home with an open problem |
| Two databases | Rules need SQL constraints; logs need a flexible shape | PostgreSQL JSONB for everything would also work and be simpler. The assignment asks for both |
| 8-bit E5 run with ONNX | No PyTorch: the whole app needs about 460 MB of memory, and the best passage stayed in the top three for all 15 questions tried | The full model with PyTorch: about 1 GB for the search alone |
| FAISS in memory | About a dozen passages, rebuilt in moments | pgvector: better when the documents grow or change often |
| Checks after RAG | The model says "found", but we still check its source and numbers | Trusting the model: it might turn the visit fee into a repair price |
| No similarity cut-off | E5 scores are close together, so a cut-off is hard to choose | A threshold tuned on real questions, once there are some |
| Own retry loop, client retries off | One retry for failures, up to two extra for Groq's empty replies, separate waiting for 429 | Library retries: they would add hidden extra calls and mix the two cases |
| Medium effort for FAQ answers, low for understanding | "What is the visit fee?" came back empty in 16 of 20 tries on low and 0 of 5 on medium | Medium everywhere: slower, and low works for understanding |
| Fake model for tests | Tests are fast, free and the same every time | Real model in tests: slow, limited, and it can fail for no code reason |

## 20 likely questions

**1. What happens when a customer presses 7?**
`guard` marks it as a wrong key and saves it. `calling` repeats the menu twice, and the third wrong key goes to a human. The booking stays held.

**2. Where exactly is the LLM used?**
In two places: `understand()` in `guard.py`, and `answer()` in `rag.py`. Key presses never use it.

**3. How do you stop double booking?**
A partial unique index on technician, date and slot, for `held` and `confirmed` rows. A second insert fails in PostgreSQL itself.

**4. Why a partial index?**
Cancelled rows must stay for history but must not block the slot.

**5. Two customers want the last slot at the same moment. What happens?**
Both try to write. One gets it; the other gets `UniqueViolation`, looks again, finds nothing free and is offered other slots. `test_race_for_the_last_place` does this with eight threads.

**6. What is in the graph state?**
The call's stage, latest intent, planned steps, collected details, agreed slot, handoff reason, transcript and path. See `state.py`.

**7. What does the checkpointer do?**
It saves the state in PostgreSQL after each step. The call id is the thread id, so a human can resume the call later, even after a restart.

**8. How does the human handoff work?**
`human_handoff` holds the booking and writes the queue entry. `await_human` calls `interrupt()`. The UI resumes with `Command(resume=...)`, and `decision` applies the choice.

**9. Customer presses 1, then says they will not be home?**
The intent changes to `not_available`, the confirmation is taken back to held, and the agent asks: cancel or reschedule? An unclear reply goes to a human.

**10. Why not guess a slot for "after lunch, maybe"?**
Two slots fit. A wrong guess sends a technician to a locked home, which is the problem we are solving. We offer the free afternoon slots once.

**11. What if the customer reports smoke and also says "don't call me"?**
Both are done: the safety message first, then do-not-call is saved. One urgent case goes to a human.

**12. What if the LLM is down?**
One retry, then a human. Only an empty reply from Groq gets up to two extra tries, because the same request usually works next time. Key presses still work, and keyword rules still catch danger and do-not-call.

**13. How do you know the RAG answer is not made up?**
The prompt allows only the passages. Then code checks that the named source was retrieved and that every number in the answer is in that source. It cannot catch every wrong wording, only wrong sources and numbers.

**14. Why does "How much will the repair cost?" go to a human when there is a price list?**
The list has a visit fee and a few fixed-price jobs, but no price for an unknown repair. The fee is not the repair cost.

**15. Why multilingual-e5-small, and why the prefixes?**
It is small, runs on a CPU and handles Hindi and English in one space. It was trained with "query:" and "passage:" in front of texts.

**16. How is the waiting list ordered?**
By priority. Each person is offered their preferred slot if it is free, otherwise the first free one. Do-not-call customers are skipped, and nothing is booked until they accept.

**17. Why is do-not-call checked in the graph and not only when choosing whom to call?**
`pre_call_check` runs before every dial, retries included, so a request made a minute ago is respected.

**18. What does strict JSON schema give you?**
The provider limits output to the schema, so fields and enum values are always valid. The content can still be wrong, which is why the rules check it.

**19. How would you use the JSONL samples?**
They show the format for fine-tuning a small model on this extraction. Ten are only a sample; real training would need hundreds from real, consented calls, plus a separate test set.

**20. What would you do next for production?**
Real telephony and speech, replies in the customer's language, login and roles, the outbox and webhooks in `docs/integration.md`, and a labelled test set to measure extraction accuracy.

## Good to know when showing LangSmith

`listen` and `await_human` can show a `GraphInterrupt` mark. That is how LangGraph pauses, not a failure. The real injected failure is named "FAULT INJECTED: LLM timeout".
