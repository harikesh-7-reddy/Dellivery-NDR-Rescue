# Owner checklist

- [ ] Test privately. Read the source, AI usage and interview notes. Check an opt-out and a duplicate confirmation on separate shipments.
- [ ] Restore history using the commands below in the extracted NDR-Rescue directory. Review staged and historical content and confirm all public redistribution permissions. Private datasets, the history bundle and runtime keys are Git-ignored. Do not upload the ZIP itself to the public repository.
- [ ] Create a new empty GitHub repository after the 21 December unlock. Keep it private until you approve publication. Use real commits on days you actually work. This archive contains one day of development. No backdating.
- [ ] After reviewing the private repository, publish it using GitHub visibility settings. Test its anonymous clone. Supply the authorized pilot pack separately for test reproduction.
- [ ] Approve evaluator access separately, follow DEPLOYMENT_GUIDE.md, run public smoke tests, check the site in incognito, and monitor uptime through 31 January 2027.
- [ ] Confirm the contest's solo and AI rules, understand each file and attest only to statements you can honestly make. Submit the public repo, HTTPS URL and three lines personally by 27 December 2026, 11:59 PM IST. Links lock upon submission.

## Windows PowerShell

```powershell
git clone .\history.bundle ..\NDR-Publish
Set-Location ..\NDR-Publish
git log --oneline
git status
git remote remove origin
git remote add origin https://github.com/YOUR_USERNAME/YOUR_EMPTY_REPO.git
git push -u origin main
```

Replace both placeholders after creating your own private GitHub repository. Use Git Credential Manager when prompted. The clone contains committed code. The local ZIP-only fixtures remain in the original extraction.

## Three lines

Dellivery NDR Rescue helps customers reschedule, fix an address, switch to prepaid or confirm a return in four languages.
FastAPI and SQLite power web chat, safe TMS retries, one reminder and human takeover.
Next I would measure delivered rescues and RTO reduction against a matched pilot group.

