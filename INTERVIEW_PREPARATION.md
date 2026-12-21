# Walkthrough in plain English

A delivery failed. The courier system records why. This app opens a short conversation, checks what the customer wants, repeats the exact change, and waits for confirmation. The carrier remains authoritative. Operators can intervene. STOP overrides automation. A scheduled retry may still fail, so measure actual deliveries later.

## Follow one case in the code

Show a failed cash delivery. Choose COD_NOT_READY in the desk and send “Cash nahi tha. Online pay kar sakta hoon kya?” The payment-link request should be proposed. Take over before confirming and observe that the bot pauses. Resume, ask again and confirm. A demo action updates SQLite only. Repeat on an authorized sandbox shipment to show the carrier receipt.

1. `server.py` serves `static/index.html` and `static/desk.js`, authenticates and scopes requests. Its lifespan launches the workers. `engine.poll_once` consumes `tms.py` pages. `engine.start` de-duplicates and picks the opening.
2. `agent.step` interprets the message. `policy.py` contains language templates and brand constraints. A draft holds incomplete fields. A pending proposal holds exactly what the customer must confirm. Test what happens if the customer changes a slot.
3. `engine.process` turns a confirmed action into an encrypted SQLite job. `dispatch` calls `TMS.write`. Show `storage.py` and `migrations/001.sql`. The carrier action and database commit cannot share a transaction. A stable idempotency key bridges the failure window.
4. Open `test_workflow.py` for concurrent confirmations, restart recovery and STOP. Show `live_tests.py` for carrier evidence and `evaluate.py` for fixed-date offline labels. Explain why each answers a different question.
5. For hosting, `upgrade_ndr_rescue.py` checks the existing Singapore volume, requires a completed backup and updates the existing Machine. `container_start.py` drops privileges. `voice.py` is consent-gated and has only a substitute-provider test.

## Twenty-minute practice

Use three minutes for the workflow, five for a demo, five for the failing-write path, four for privacy and testing, and three for pilot metrics. Draw the state changes from memory and then verify them against the code.

## Fifty questions and concise answers

### Workflow and scope

1. **What is an NDR?** A report of an unsuccessful delivery attempt.
2. **What is RTO?** The shipment goes back to the sender. The brief puts the cost at ₹150–200.
3. **Where is the bottleneck?** Forty people call from spreadsheets and reach about 35% of customers, often too late.
4. **Who benefits?** Customers can reply in their language, couriers receive updated instructions, and the desk prioritizes exceptions.
5. **Why web chat?** It meets the permitted channel requirement without paid WhatsApp onboarding. Distribution of the link is a separate production integration.
6. **Why polling?** The client warned that webhooks drop events. Scheduled scans also recover after downtime.
7. **What is the response target?** First contact within 30 minutes of the attempt. A posted chat does not prove it was read.
8. **What stays out of scope?** Refunds, discounts, collecting payments, courier route planning and returns inferred from silence.

### Conversation decisions

9. **Where does the agent start?** start selects language, brand rules and a greeting for the failure reason.
10. **Is there an LLM?** No. Local patterns and a small text matcher handle this narrow task. This improves privacy and reproducibility but limits paraphrase coverage.
11. **Can similarity authorize a reschedule?** No. It only selects a clarification or suggests human support. A validated proposal and explicit confirmation are required.
12. **How do you detect language?** Script ranges and common Romanized words update the previous language. An ambiguous short reply retains context.
13. **What if a brand forbids prepaid?** The opening avoids that offer. Requests for a disabled action go to a person.
14. **How do you handle unsupported languages?** The first allowed language is a fallback. Detected disallowed switches trigger handoff. Unknown languages can still be misclassified.
15. **What is a draft?** Partially collected information, such as a date without a slot. It cannot trigger a write.
16. **What does “yes but afternoon instead” do?** It fails the strict confirmation match. The slot changes and a new confirmation is requested.
17. **How are dates validated?** Compare the proposed IST date against today through three days ahead and exclude Sunday. Recheck before dispatch.
18. **How do you fix an address?** Collect a numbered address, landmark and six-digit code and use the shipment city. Ask the TMS whether the code is serviceable.
19. **What if the pincode API times out?** Clear approval and return an unavailable result. The customer must resend before an address can be confirmed.
20. **Who sends the payment link?** The TMS after accepting prepaid mode. The chat never collects payment credentials.
21. **What if someone never ordered it?** Confirm a return and only then send an RTO request. Do not argue.
22. **What if someone abuses the agent?** End politely and mark the conversation closed. There is no automatic financial or return action.
23. **Why is STOP different?** It is a consent decision. Suppression must work immediately, including in human mode and during a carrier outage.
24. **What happens when nobody replies?** One reminder, then human escalation. An optional authorized voice call can occur at escalation.

### Carrier and storage

25. **What makes a repeated event safe?** A unique tenant and NDR identifier. The AWB connects later attempts on the same shipment.
26. **How does pagination work?** Request up to 50 records, follow next_page until empty and reject a repeated page cursor.
27. **How do you respect 30 calls per minute?** Reserve a timestamp in a short SQLite transaction before every application request and retry. Wait outside the transaction when full.
28. **Why add jitter?** Small random delays reduce synchronized retries after a service interruption.
29. **What if the server committed but the reply vanished?** Retry the same payload and Idempotency-Key. The sandbox should return the same effect.
30. **What does the lost-receipt test establish?** Two successful HTTP submissions with one matching carrier event after a locally injected lost first response.
31. **What happens after a process crash?** Persisted jobs and encrypted tenant credentials let a new worker resume without relying on RAM.
32. **What happens on a definitive rejection?** Mark the sync problem and route to a human. Avoid automatically repeating an invalid request.
33. **Why SQLite?** The pilot fits one server and local transactions. More replicas would require coordinated locking and shared storage.
34. **What does WAL do?** It separates recent writes into a log so reads can overlap a writer. SQLite still serializes writes.
35. **Why store a compact summary?** The overview can compute counts without decrypting every message. Authorized details are fetched separately.
36. **What is the race between STOP and a reminder?** The same customer lock serializes them. The worker reloads status before acting. Already sent messages cannot be recalled.
37. **Can two confirmations book twice?** Within this deployment the lock serializes them. Terminal state and the carrier key provide additional protection.
38. **How do you explain a wrong reschedule to Ritu?** “I’ll pause further changes on this case, compare the customer confirmation with the carrier timeline and contact the desk before correcting the route. I’ll check similar cases and add a regression test for the cause.” Never claim the correction succeeded until verified.

### Safety, testing and rollout

39. **What does the browser store?** An eight-hour HttpOnly operator cookie or a single-chat URL fragment. Logout revokes the server session. It never receives the polling key.
40. **What is encrypted?** Conversation state, chat messages, credentials and queued payloads. Limited metadata such as AWB remains accessible to the database owner.
41. **Why fingerprint customers?** A keyed digest of a normalized number lets STOP follow the customer without storing a searchable raw phone list. Missing phone numbers limit matching.
42. **How do you prevent prompt injection?** Customer text cannot supply executable code, endpoint names or authorization. Only fixed actions are dispatched.
43. **How is customer HTML handled?** The UI uses textContent. A restrictive content policy and a browser test provide further checks.
44. **How do you prevent unauthorized tools?** Operator routes check credentials and ownership. Evaluator and chat capabilities have different signatures and scopes.
45. **What did 300/300 measure?** Correct labeled outcomes on supplied examples with offline actions, address fields and slots. It says nothing definitive about hidden language variants.
46. **What did the browser tests cover?** Login, a confirmed change, filters, mobile chat, takeover, STOP, safe rendering, logout and reopening after a process restart.
47. **How is cost per rescue calculated?** Outbound message and accepted call counts times configurable rates, divided by confirmed recovery actions. With zero rescues it is undefined.
48. **What is the month-one target?** RTO below 24% from 31%, reattempt success above 70% and median resolution under two hours.
49. **What would you measure in week one?** Contact delay, response, real delivered outcomes, wrong slots, duplicate actions, opt-out breaches, handoff backlog and spend. Compare similar holdout shipments.
50. **What would you change for a larger rollout?** Add secure customer link delivery, a delivered-status feed, multi-operator audit identities, revocable sessions, managed shared storage and observed language failure cases.


## Explain the upgrade by tracing one example

An operator chooses Demo or TMS sandbox. Search and counts are scoped to that workspace. A posted chat, a customer reply and a final delivery are three different observations. One confirmed recovery in 2,003 posted conversations is 0.0499%. With 2,009 outgoing posts at ₹0.30, the estimate is ₹602.70 per rescue. That is a worked example, not a verified count of a private cloud database.

Trace the request ID from static/desk.js into engine.receipt_for. A retry uses the same key. A new customer turn gets a different key, even when the text matches. Partial address and date fields may survive takeover, but an old approval cannot authorize a write on return. Show the Hindi, Hinglish, Tamil and Telugu cases in test_inbox.py. Explain how the protected pre-v2 database copy complements the Fly snapshot and why a failed snapshot prevents deployment.
