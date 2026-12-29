# Flow

One LangGraph graph handles one call. The scheduler runs after all booked calls are over and starts more calls with the same graph.

```mermaid
flowchart TD
    START([Start call]) --> check[pre_call_check<br/>do-not-call?]
    check -- allowed --> calling[calling<br/>Agent 1: menu and choice]
    check -- on do-not-call list --> human[human_handoff<br/>booking held, case queued]

    calling -- wait for customer --> listen{{listen<br/>interrupt}}
    listen --> guard[guard<br/>save, understand, plan steps]

    guard -- 1 danger --> safety[safety]
    guard -- 2 no more calls --> dnc[do_not_call]
    guard -- 3 changed intent, or key press --> calling
    guard -- 4 question --> faq[faq<br/>RAG]
    guard -- 5 normal answer --> detail[detail<br/>Agent 2: problem, landmark, slot]

    calling -- confirm or reschedule --> detail
    calling -- no answer, 2 more dials --> check
    calling -- cancelled --> decision[decision<br/>Agent 3: outcome and reason]
    calling -- 3 bad tries --> human
    detail -- something missing --> listen
    detail -- complete --> decision
    detail -- still vague or missing --> human
    faq -- answered --> listen
    faq -- not in the documents --> human
    safety --> human
    dnc --> human

    human --> await{{await_human<br/>interrupt}}
    await -- resumed from the UI --> decision
    decision -- slot was taken --> await
    decision --> END([Call over])

    END -. all booked calls over .-> scheduler[scheduler<br/>Agent 3: free slots to waiting list]
    scheduler -. offer by priority .-> START
```

One sentence can need several steps, such as "cancel it, and what is the visit fee?". `guard` puts them in `state["todo"]` in the order above, and every node returns to the same router, `next_step`, until the list is empty. The diagram shows the main arrows, not every combination.
