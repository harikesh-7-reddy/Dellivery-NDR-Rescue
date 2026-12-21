# Owner checklist

- [ ] Install and verify the existing private release using DEPLOYMENT_GUIDE.md. Check chat, analytics, a sandbox action and operator takeover. Keep private links and tokens confidential.
- [ ] Use **public-source.bundle** for the repository. This is a privacy-filtered export of genuine commits. The original history.bundle and authorized project materials in this ZIP are private. Do not upload the ZIP or the original bundle.
- [ ] Create an empty private repository under your account after the competition unlock, without a generated README. Review the entire clone and history before pushing. Replace the URL placeholders.

```powershell
git clone .\public-source.bundle ..\NDR-Publish
Set-Location ..\NDR-Publish
git log --oneline
git status
git remote remove origin
git remote add origin https://github.com/YOUR_USERNAME/YOUR_EMPTY_REPOSITORY.git
git push -u origin main
```

- [ ] Review the repository in GitHub and change visibility only when approved. Verify anonymous cloning. Use only genuine changes on actual work days. All work in this export so far is dated 21 December. No five-day history is claimed.
- [ ] Approve evaluator access separately. Verify the public test routes with disposable credentials and a clean browser. Ensure operator data stays private. No registration is required by the official problem.
- [ ] Read the walkthrough and explain the confirmation, retry, STOP, session, metric and migration paths from code. Declare AI use honestly.
- [ ] Submit personally before 27 December 2026 at 11:59 PM IST. Links lock at submission. Monitor the host through 31 January 2027.

## Three lines

NDR Rescue helps customers reschedule, correct addresses, switch to prepaid or confirm returns in multilingual web chat.
FastAPI and SQLite power a Recovery Inbox with carrier retries, human takeover and cost tracking.
Next I would verify final deliveries and compare RTO rates with a matched holdout.

