# Release checkpoint · inbox-v2

Local QA passed 84 register entries, with zero failures and five blocked checks. The aggregate fixtures contain 300 conversation cases and 2,000 events. See TEST_CASES.csv and TEST_REPORT.md.

The existing site at https://ndr-rescue-cc19017d2810.fly.dev/ responded successfully on 21 December 2026. Operator and evaluator routes were private. This workspace had no authenticated Fly CLI or operator token. No hosted deployment changes were made. No new hosting application or volume was requested.

Run `py -3.12 upgrade_ndr_rescue.py` on the authorized computer. It runs local QA, checks the existing Singapore target, verifies a completed snapshot, updates the current application and performs authenticated read-only checks. No public mode change. Live voice, native Windows, cloud Docker runtime and anonymous evaluator checks remain open. The owner controls publication, submission and maintaining service through 31 January 2027.

