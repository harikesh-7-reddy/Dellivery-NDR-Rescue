# Competition evidence matrix

The statement lists six mandatory groups, two good-to-have groups and three bonuses. Engineering is a scored category. The old recovery ZIP reported 14 tests, 300 outcomes and 2,000 records. Those historical figures did not demonstrate a complete deployed group. No reliable count of previously verified live groups was available. The table distinguishes evidence here from the evaluator's later live check.

| Requirement and rubric | Recovery ZIP | Implementation and evidence | Release status |
|---|---|---|---|
| M1 Discovery, 10 | Short note | docs/discovery.md covers desk, customers, funnel, holdout, targets, scope and risks. Reviewed against brief and call. | Implemented |
| M2 TMS, 15 | In-memory call limiter and basic retries | tms.py, storage.py, engine.py. Persistent 30-per-minute budget, backoff, pagination, full real feed scan and real duplicate protection. | Verified against sandbox |
| M3 Agent, 20 | Limited greetings and confirmation checks | agent.py and policy.py. Reason-specific openings, four languages, slot, landmark, pincode, prepaid, refusal, abuse, confirmation, one reminder and queue. 300/300 and negative cases. | Verified locally and selected live cases |
| M4 Write-back, 15 | No durable pending write | engine.py and migrations/001.sql. Encrypted jobs, stable tokens and timeline. Five live action types. Worker retry with simulated loss. | Verified locally and against sandbox |
| M5 Console, 15 | Demo-oriented list with basic metrics | server.py and static/. Scoped chat, filters, takeover and resume, activity, timing and cost. Four browser scenarios. | Verified locally |
| M6 Safety, 10 | Partial suppression and local rules | policy.py, storage.py, server.py. No external LLM prompts, controlled logs, encrypted messages, customer STOP across cases, no offer templates and auth checks. | Verified locally, no external security audit |
| G1 Evaluation and cost, unallocated | Outcome script only | evaluate.py and engine.metrics. 300/300 plus estimated ₹ per confirmed rescue. | Verified locally. Actual delivered cost awaits a final feed |
| G2 Brand rules, unallocated | Table without controls | Brand endpoint, policy.py and desk. Tone, languages and actions, including recheck on confirmation. | Verified locally |
| Bonus voice, pooled +30 | Absent | voice.py and escalation worker. Explicit consent and Twilio integration. Mocked outbound request and duplicate guard. | Partial, live call blocked |
| Bonus serviceability, pooled +30 | Client without live proof | Live TMS pincode lookup, correction and accepted address change. | Verified against sandbox |
| Bonus native scripts, pooled +30 | Partial templates | Localized openings and summaries. Hindi address and Tamil prepaid live, plus fixture replay. | Verified locally and against sandbox |
| Engineering, 15 | Conflicting entry points and outdated instructions | Single FastAPI app, pinned dependencies, migration, Docker, tests, Git bundle, Fly wizard, operator and API guides. | Partial, external deployment and public repo pending |

The brief gives no separate numeric allocation for individual bonuses or G1/G2. The two evaluation endpoints are exercised through FastAPI. The supplied documents specify no separate AI tool-name schema. Polling satisfies the ingestion choice.

**Conservative implementation estimate: 83/130.** Discovery 9, TMS 14, agent 17, write-back 14, desk 13, safety 9, engineering 7, bonus 0 pending hosted verification. This is a judgment about available evidence, not a live contest grade. Original-language edge cases, access controls, single-host resilience and external checks limit confidence. Mandatory features must work on a live link to earn credit. The interview is scored separately. Ten of eleven groups have functional or documentary evidence. Voice remains provider-unverified.

