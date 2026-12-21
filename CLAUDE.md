# AI Governance Toolkit

Public portfolio project. `README.md` covers features, configuration and layout.

## Commands
```bash
pip install -r requirements-dev.txt
pytest -q
SEED_DEMO=true uvicorn app.main:app --reload
```
CI also runs `pip-audit -r requirements.txt`, `bandit -q -r app` and a Docker build.

## Easy to break
- **This repo is public.** No company names, internal details, real policies or server specifics. Example data stays fictional.
- **Requirement descriptions are our own short summaries.** Never paste text from ISO/IEC 42001 or the AICPA criteria: it is copyrighted.
- **The same code runs a private copy and a public read-only demo.** `READ_ONLY=true` must block every change and turn policy uploads off.
- **Quotes shown to the user are copied from the policy**, never generated.
- **Uploaded files are parsed only in the separate limited process** (`app/extract.py`), because untrusted files are the biggest risk here.
- **No external scripts, fonts or CDNs:** the Content-Security-Policy blocks them.

## Shipping
- Work on a branch, open a PR, and wait for `test` and `docker` to pass. Merge only when the maintainer asks: `main` is deployed automatically.

## Scope of work
- Run the tests for what you changed, once, then the full suite once at the end. Don't benchmark or re-run passing tests unless asked. For a bug that's hard to reproduce or a risky change such as a migration, check as much as you need to.
- Do what was asked. If you notice other work worth doing, list it at the end and leave it alone.
