# Requirements matrix — recovered Python version
| Requirement | Official points | Files | Status | Evidence / gap |
|---|---:|---|---|---|
| M1 discovery | 10 | docs/discovery.md | Partial | Document exists; final scope review needed |
| M2 TMS | 15 | tms.py | Partial | Retry, pagination, rate limit and stable keys; live and restart testing blocked |
| M3 conversation | 20 | agent.py, app.py | Partial | 300/300 offline; reminder runtime, hidden cases and reason-specific greetings not verified |
| M4 write-back | 15 | app.py, tms.py | Partial | Action mapping and limited timeline; live persistence and lost response unverified |
| M5 ops | 15 | static/index.html, app.py | Partial | Demo only; connected ops and filters incomplete |
| M6 safety | 10 | agent.py, app.py | Partial | STOP and no promises tested; raw customer text stored; cross-shipment opt-out absent |
| G1 evaluation/cost | not specified | evaluate.py | Partial | 300 samples; no cost accounting |
| G2 brand config | not specified | app.py | Missing | No brand policy configuration |
| Bonus voice | shared +30 | none | Missing | No provider |
| Bonus pincode | shared +30 | tms.py | Partial | Client exists; live check blocked |
| Bonus scripts | shared +30 | agent.py | Fully implemented offline | Hindi/Tamil templates; deployed behavior not verified |
| Engineering | 15 | README.md, ARCHITECTURE.md, Dockerfile | Partial | No current public deployment or Git history verified |
