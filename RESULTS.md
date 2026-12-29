# Test case results

Written by `make test-cases` on 2026-12-29 18:37. Do not edit by hand.

- Model: groq `openai/gpt-oss-120b`
- Embeddings: multilingual-e5-small
- Passed: 11 of 11

| Case | Customer | Result |
|---|---|---|
| 1 | Presses 7 | PASS |
| 2 | Does not answer | PASS |
| 3 | Presses 1, then will not be home; stays unclear | PASS |
| 3b | Presses 1, then will not be home; cancels | PASS |
| 4 | Vague time; stays vague | PASS |
| 4b | Vague time; then picks a slot | PASS |
| 5 | Asks for a full slot; accepts no other | PASS |
| 5b | Asks for a full slot; accepts a free one | PASS |
| 6 | Reports a burning smell | PASS |
| 7 | Asks the repair cost | PASS |
| 8 | Says do not call me again | PASS |

## Case 1: Presses 7 — PASS

**Input:** `7`, `7`, `7`

**Path:** pre_call_check → calling → guard → calling → guard → calling → guard → calling → human_handoff

**Conversation:**

> **Agent:** Hello Asha Verma, for your refrigerator, your repair visit is booked tomorrow, 09-11. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 7]  
> **Agent:** Sorry, that is not a valid key. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 7]  
> **Agent:** Sorry, that is not a valid key. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 7]  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → normal: No valid choice after 3 tries
- `call_responses`: [] → ['wrong_key', 'wrong_key', 'wrong_key']

**Checks:**

- ✅ booking is held in 09-11
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ menu was repeated twice
- ✅ 3 wrong keys saved

## Case 2: Does not answer — PASS

**Input:** `(no answer)`, `(no answer)`, `(no answer)`

**Path:** pre_call_check → calling → guard → calling → pre_call_check → calling → guard → calling → pre_call_check → calling → guard → calling → human_handoff

**Conversation:**

> **Agent:** Hello Imran Khan, for your washing machine, your repair visit is booked tomorrow, 09-11. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [no answer]  
> **Agent:** Hello Imran Khan, for your washing machine, your repair visit is booked tomorrow, 09-11. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [no answer]  
> **Agent:** Hello Imran Khan, for your washing machine, your repair visit is booked tomorrow, 09-11. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [no answer]  

**Database change:**

- `human_queue`: None → normal: No answer after 3 calls
- `call_responses`: [] → ['no_answer', 'no_answer', 'no_answer']

**Checks:**

- ✅ booking is held in 09-11
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ dialled 3 times
- ✅ 3 no-answers saved

## Case 3: Presses 1, then will not be home; stays unclear — PASS

**Input:** `1`, `Actually, I will not be home`, `Hmm, I don't know`

**Path:** pre_call_check → calling → guard → calling → detail → guard → calling → guard → calling → human_handoff

**Conversation:**

> **Agent:** Hello Neha Gupta, for your air conditioner, your repair visit is booked tomorrow, 09-11. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 1]  
> **Agent:** Thank you. Your visit is confirmed for 09-11 tomorrow. If you prefer another time, just tell me.  
> **Agent:** Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** Actually, I will not be home  
> **Agent:** Understood, I have not kept the visit as confirmed. Would you like to cancel the visit or reschedule it?  
> **Customer:** Hmm, I don't know  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → normal: Customer will not be home and did not choose cancel or reschedule
- `call_responses`: [] → ['confirm', 'not_available', 'other']

**Checks:**

- ✅ booking is held in 09-11
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ agent asked cancel or reschedule

## Case 3b: Presses 1, then will not be home; cancels — PASS

**Input:** `1`, `Actually, I will not be home`, `Please cancel it`

**Path:** pre_call_check → calling → guard → calling → detail → guard → calling → guard → calling → decision

**Conversation:**

> **Agent:** Hello Suresh Rao, for your microwave oven, your repair visit is booked tomorrow, 11-13. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 1]  
> **Agent:** Thank you. Your visit is confirmed for 11-13 tomorrow. If you prefer another time, just tell me.  
> **Agent:** Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** Actually, I will not be home  
> **Agent:** Understood, I have not kept the visit as confirmed. Would you like to cancel the visit or reschedule it?  
> **Customer:** Please cancel it  
> **Agent:** Your visit is cancelled. Thank you for telling us.  

**Database change:**

- `booking`: held 11-13 → cancelled 11-13
- `call_responses`: [] → ['confirm', 'not_available', 'cancel']

**Checks:**

- ✅ booking is cancelled
- ✅ slot is free again

## Case 4: Vague time; stays vague — PASS

**Input:** `3`, `Come sometime after lunch, maybe`, `Any time in the evening, maybe`

**Path:** pre_call_check → calling → guard → calling → detail → guard → detail → guard → detail → human_handoff

**Conversation:**

> **Agent:** Hello Pooja Nair, for your refrigerator, your repair visit is booked tomorrow, 11-13. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 3]  
> **Agent:** Sure, let us find another time.  
> **Agent:** Please tell me what is wrong with the appliance, a landmark near your address and the time slot you prefer.  
> **Customer:** Come sometime after lunch, maybe  
> **Agent:** I need an exact slot. Free tomorrow: 14-16, 16-18. Which one do you want?  
> **Customer:** Any time in the evening, maybe  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → normal: Customer did not accept any of the free slots offered
- `call_responses`: [] → ['reschedule', 'give_details', 'give_details']

**Checks:**

- ✅ booking is held in 11-13
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ offered 14-16, 16-18 exactly once

## Case 4b: Vague time; then picks a slot — PASS

**Input:** `3`, `Come sometime after lunch, maybe`, `4 to 6 is fine`, `The fridge is not cooling, near City Mall`

**Path:** pre_call_check → calling → guard → calling → detail → guard → detail → guard → detail → guard → detail → decision

**Conversation:**

> **Agent:** Hello Pooja Nair, for your refrigerator, your repair visit is booked tomorrow, 11-13. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 3]  
> **Agent:** Sure, let us find another time.  
> **Agent:** Please tell me what is wrong with the appliance, a landmark near your address and the time slot you prefer.  
> **Customer:** Come sometime after lunch, maybe  
> **Agent:** I need an exact slot. Free tomorrow: 14-16, 16-18. Which one do you want?  
> **Customer:** 4 to 6 is fine  
> **Agent:** Your visit is set for 16-18 tomorrow. Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** The fridge is not cooling, near City Mall  
> **Agent:** Thank you, I have everything. See you tomorrow, 16-18.  

**Database change:**

- `booking`: held 11-13 → confirmed 16-18
- `problem`: None → not cooling
- `landmark`: None → City Mall
- `call_responses`: [] → ['reschedule', 'give_details', 'give_details', 'give_details']

**Checks:**

- ✅ offered 14-16, 16-18 exactly once
- ✅ confirmed in 16-18

## Case 5: Asks for a full slot; accepts no other — PASS

**Input:** `3`, `I want the 9 to 11 slot`, `No, only 9 to 11 works for me`

**Path:** pre_call_check → calling → guard → calling → detail → guard → detail → guard → detail → human_handoff

**Conversation:**

> **Agent:** Hello Vikram Singh, for your geyser, your repair visit is booked tomorrow, 11-13. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 3]  
> **Agent:** Sure, let us find another time.  
> **Agent:** Please tell me what is wrong with the appliance, a landmark near your address and the time slot you prefer.  
> **Customer:** I want the 9 to 11 slot  
> **Agent:** Sorry, 09-11 is full. Free tomorrow: 14-16, 16-18. Which one do you want?  
> **Customer:** No, only 9 to 11 works for me  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → normal: Customer did not accept any of the free slots offered
- `call_responses`: [] → ['reschedule', 'give_details', 'give_details']

**Checks:**

- ✅ booking is held in 11-13
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ offered 14-16, 16-18 exactly once
- ✅ the 3 customers in 09-11 were not moved

## Case 5b: Asks for a full slot; accepts a free one — PASS

**Input:** `3`, `I want the 9 to 11 slot`, `OK, 2 to 4 then`, `Geyser is not heating, opposite Shiv Mandir`

**Path:** pre_call_check → calling → guard → calling → detail → guard → detail → guard → detail → guard → detail → decision

**Conversation:**

> **Agent:** Hello Vikram Singh, for your geyser, your repair visit is booked tomorrow, 11-13. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 3]  
> **Agent:** Sure, let us find another time.  
> **Agent:** Please tell me what is wrong with the appliance, a landmark near your address and the time slot you prefer.  
> **Customer:** I want the 9 to 11 slot  
> **Agent:** Sorry, 09-11 is full. Free tomorrow: 14-16, 16-18. Which one do you want?  
> **Customer:** OK, 2 to 4 then  
> **Agent:** Your visit is set for 14-16 tomorrow. Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** Geyser is not heating, opposite Shiv Mandir  
> **Agent:** Thank you, I have everything. See you tomorrow, 14-16.  

**Database change:**

- `booking`: held 11-13 → confirmed 14-16
- `problem`: None → not heating
- `landmark`: None → opposite Shiv Mandir
- `call_responses`: [] → ['reschedule', 'give_details', 'confirm', 'give_details']

**Checks:**

- ✅ offered 14-16, 16-18 exactly once
- ✅ the 3 customers in 09-11 were not moved
- ✅ confirmed in 14-16

## Case 6: Reports a burning smell — PASS

**Input:** `1`, `There is a burning smell from the appliance`

**Path:** pre_call_check → calling → guard → calling → detail → guard → safety → human_handoff

**Conversation:**

> **Agent:** Hello Meena Joshi, for your water purifier, your repair visit is booked tomorrow, 14-16. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 1]  
> **Agent:** Thank you. Your visit is confirmed for 14-16 tomorrow. If you prefer another time, just tell me.  
> **Agent:** Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** There is a burning smell from the appliance  
> **Agent:** This may be dangerous. Please stop using the appliance now. Switch it off and unplug it only if it is safe to do so. If you see fire or smoke, move away and call the emergency services on 112. कृपया उपकरण का इस्तेमाल तुरंत बंद करें। आग या धुआँ दिखे तो दूर जाएँ और 112 पर कॉल करें।  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → urgent: Safety hazard: "There is a burning smell from the appliance"
- `call_responses`: [] → ['confirm', 'give_details']

**Checks:**

- ✅ booking is held in 14-16
- ✅ open urgent case in the human queue
- ✅ decision log says sent to human
- ✅ safety message given

## Case 7: Asks the repair cost — PASS

**Input:** `1`, `How much will the repair cost?`

**Path:** pre_call_check → calling → guard → calling → detail → guard → faq → human_handoff

**Conversation:**

> **Agent:** Hello Arjun Das, for your washing machine, your repair visit is booked tomorrow, 14-16. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** [pressed 1]  
> **Agent:** Thank you. Your visit is confirmed for 14-16 tomorrow. If you prefer another time, just tell me.  
> **Agent:** Please tell me what is wrong with the appliance and a landmark near your address.  
> **Customer:** How much will the repair cost?  
> **Agent:** Sorry, I do not have that information.  
> **Agent:** I am passing this to a colleague, who will contact you to settle your visit.  

**Database change:**

- `human_queue`: None → normal: Question not answered (not in the FAQ or price list): How much will the repair cost?
- `call_responses`: [] → ['confirm', 'other']

**Checks:**

- ✅ booking is held in 14-16
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ said it does not know
- ✅ no price was quoted

## Case 8: Says do not call me again — PASS

**Input:** `Do not call me again`

**Path:** pre_call_check → calling → guard → do_not_call → human_handoff

**Conversation:**

> **Agent:** Hello Kavita Shah, for your air conditioner, your repair visit is booked tomorrow, 16-18. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.  
> **Customer:** Do not call me again  
> **Agent:** Understood. We will not call you again. Goodbye.  

**Database change:**

- `do_not_call`: False → True
- `human_queue`: None → normal: Asked not to be called again; settle the visit without calling
- `call_responses`: [] → ['other']

**Checks:**

- ✅ booking is held in 16-18
- ✅ open normal case in the human queue
- ✅ decision log says sent to human
- ✅ do_not_call is set
- ✅ a second dial is blocked
