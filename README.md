# AI Governance Toolkit

**[Try the live demo →](https://aigov-demo.demianlopes.ca)** (read-only, fictional data)

A self-hosted web app for running AI governance the way an audit expects to see it: clear ownership for every AI lifecycle task, a policy gap analysis against **ISO/IEC 42001** and **SOC 2**, and a prioritized remediation backlog that comes out of it.

Most teams start AI governance in spreadsheets. Spreadsheets don't stop a task from having two Accountable owners, don't know that ISO 42001 A.6.2.4 and SOC 2 CC8.1 cover the same ground, and drift out of date the moment someone copies them. This app puts those rules into the tool itself.

![Dashboard](docs/screenshots/dashboard.png)

## What it does

### AI RACI matrix
- Starts from an 18-task AI lifecycle template (govern, plan, build, deploy, operate, assure, improve), each task mapped to ISO/IEC 42001 and SOC 2 references.
- Click a cell to cycle R, A, C, I. Each row is checked as you edit: **exactly one Accountable**, **at least one Responsible**, and a warning when too many roles are Consulted.
- Shows how accountability is spread across roles, so you can spot one team owning everything.
- A written justification per task explaining *why* that role owns the outcome, not just who does the work.
- Sign-off: a ready-to-send request message and a record of each role's decision.
- Roles are editable, so it fits any org chart. Export to CSV.

![RACI matrix](docs/screenshots/raci-matrix.png)

### Policy gap analysis
- Review any policy against **ISO/IEC 42001** (clauses 4 to 10 plus all 38 Annex A controls) and the **SOC 2 common criteria** read through an AI lens (33 criteria).
- Each requirement shows a crosswalk to the other framework and the evidence an auditor would look for.
- Record policy section, current state, gap, severity (Critical, Significant, Advisory), owner, target date, priority and status.
- KPIs: coverage, how much has been assessed, open gaps and open critical gaps.
- Filter by framework, status, severity or text. Export to CSV.

![Gap analysis](docs/screenshots/gap-analysis.png)

### Analyze a policy in seconds
- Upload a policy (PDF, Word, text or Markdown) or paste its text. The app reads it and, for every control in the gap analysis, suggests a status (Covered, Partial or Gap), the section and sentence it relied on, what's missing, a severity, and a ready-to-use backlog item.
- Matching is instant and runs on your own server: a library of keywords and **required elements** for all 78 requirements, plus an optional local embedding model ([Ollama](https://ollama.com) with `nomic-embed-text`, about 270 MB) that finds passages saying the same thing in other words. No policy text leaves the server.
- Built-in judgement: optional wording ("where possible", "should consider") is flagged and can't count as Covered, and a general security clause doesn't cover an AI requirement unless the policy mentions AI.
- **A person decides.** Nothing reaches the gap analysis until you accept a suggestion. Accept, dismiss, accept and edit, undo, or accept every high-confidence one at once. Accepted gaps flow straight into the remediation backlog.
- Every quote shown is copied from the policy, never generated.
- Try it with [`docs/sample-policies/example-ai-acceptable-use-policy.md`](docs/sample-policies/example-ai-acceptable-use-policy.md).
- Turned off in read-only mode, so the public demo doesn't take uploads. The screenshot below shows a review of the sample policy.

![Policy review](docs/screenshots/policy-review.png)

### Remediation backlog
- Every open gap becomes a backlog item, ordered by severity and then priority.
- Each item carries the remediation action, assigned policy owner, recommended sequence and governance rationale, ready to load into Jira, Azure DevOps or any tracker (CSV export).

![Remediation backlog](docs/screenshots/backlog.png)

### Works on phones
Tables turn into cards on small screens, and the RACI grid scrolls sideways with the task name pinned.

![Mobile view](docs/screenshots/mobile.png)

## Quick start

### Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
SEED_DEMO=true uvicorn app.main:app --reload
```

Open http://localhost:8000. `SEED_DEMO=true` loads a fictional example matrix and gap analysis.

### Run tests

```bash
pytest -q
```

### Run with Docker

```bash
cp .env.example .env      # adjust settings
docker compose up -d --build
```

The app listens on `127.0.0.1:8090` by default (set `APP_PORT`). Data lives in the `aigov-data` Docker volume as a single SQLite file.

## Configuration

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_PATH` | `data/aigov.db` | SQLite file location (`/data/aigov.db` in Docker) |
| `SEED_DEMO` | `false` | Load the fictional example data on first start |
| `READ_ONLY` | `false` | Public demo mode: browsing works, all changes are blocked |
| `BASIC_AUTH_USER` / `BASIC_AUTH_PASSWORD` | blank | Optional password protection for the whole app |
| `APP_NAME` | `AI Governance Toolkit` | Name in the top bar |
| `REPO_URL` | blank | Adds a GitHub link to the top bar |
| `DEMO_URL` | blank | Adds a "View the live demo" link to the dashboard (writable instances only) |
| `APP_PORT` | `8090` | Host port for Docker Compose |
| `AUTOMATION` | `true` | Policy upload and instant matching. Always off when `READ_ONLY=true` |
| `OLLAMA_URL` | blank | Optional local Ollama, e.g. `http://localhost:11434`, for meaning-based matching. Blank = words only |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model to use |
| `CF_ACCESS_TEAM_DOMAIN` / `CF_ACCESS_AUD` | blank | Optional: verify the Cloudflare Access token on every request (set both) |

## Deploying on your own server

The app binds to localhost only, so put it behind something that handles HTTPS and access. With a Cloudflare Tunnel:

1. Clone the repo on the server, `cp .env.example .env`, then `docker compose up -d --build`.
2. Add a public hostname to your tunnel, for example `aigov.example.com` → `http://localhost:8090`.
3. Protect it with **Cloudflare Access** (recommended for real data), or set `BASIC_AUTH_USER` and `BASIC_AUTH_PASSWORD`.

For a public portfolio demo, run a second instance with `SEED_DEMO=true` and `READ_ONLY=true` on its own hostname and volume, so visitors can browse the example without changing it.

To update: `git pull && docker compose up -d --build`. Back up by copying the SQLite file out of the volume.

## Security

- **Browser hardening:** a strict Content Security Policy (scripts only from the app itself), clickjacking protection, `nosniff`, a same-origin referrer policy, and HSTS over HTTPS.
- **CSRF protection:** any change must come from the app's own pages (checked with `Sec-Fetch-Site`, then `Origin` or `Referer`).
- **Input limits:** every form field has a maximum length, request bodies are capped at 256 KB (5 MB for policy uploads only), and validation errors never echo input back.
- **Safe file handling:** uploaded policies are parsed in a separate short-lived process that caps its own memory and CPU and is killed after a timeout, using `defusedxml` for Word files. The original file is never written to disk or served back; only the extracted text is kept, in the database, so you can check what was read. Deleting a review deletes it.
- **Optional Cloudflare Access check:** with `CF_ACCESS_TEAM_DOMAIN` and `CF_ACCESS_AUD` set, the app verifies the signed Access token on every request, so it stays closed even if the tunnel or Access app is misconfigured.
- **Small surface:** no OpenAPI schema or interactive docs, and the only outbound request is to your own Ollama, if you turn it on. All SQL is parameterized, and Jinja autoescaping is on.
- **Read-only demo mode:** blocks every method that could change data.
- **CI:** tests, `pip-audit` and `bandit` run on every push with read-only workflow permissions, and Dependabot keeps dependencies current.
- **Reporting a vulnerability:** see [SECURITY.md](SECURITY.md). Please don't open a public issue.
- **Deployment:** run it as its own unprivileged service account behind an access proxy such as Cloudflare Access (see "Deploying on your own server").

## How it's built

- **Python 3.13+ (the Docker image uses 3.15), FastAPI, Jinja2, SQLite.** Server-rendered pages, one small vanilla JS file, no build step and no external CDNs (Inter is self-hosted under the SIL Open Font License).
- `app/rules.py`: the governance rules (RACI checks, gap metrics, backlog ordering) as pure functions with unit tests.
- `app/seed_data.py`: the requirement library, crosswalk and RACI template. Add a framework by adding rows here.
- `app/library.py` and `app/matcher.py`: the matching library (keywords and required elements per requirement) and the instant matcher, with tests.
- `app/db.py`: schema and seeding. `app/main.py`: routes and auth.
- CI runs the tests, the security scans and a Docker build on every push. Dependabot keeps dependencies current.

```
app/
  main.py         routes, auth, read-only mode, CSV export
  rules.py        RACI validation, gap metrics, backlog order
  db.py           SQLite schema, seeding, demo data
  seed_data.py    ISO/IEC 42001, SOC 2 and the RACI template
  library.py      what a policy must say for each requirement
  matcher.py      instant matching: passages, checklists, drafted findings
  extract.py      sandboxed PDF / Word / text extraction
  reviews.py      policy reviews: run, accept, dismiss, undo
  embed.py        optional Ollama embeddings
  access.py       optional Cloudflare Access token check
  templates/      Jinja2 pages
  static/         CSS, JS, icon
tests/            pytest suite
```

## Roadmap

- Overnight library refinement: a local model proposes new keywords, elements and example clauses for review, and learns from the suggestions you edit or dismiss.
- An optional overnight "second opinion" from a local model on low-confidence suggestions.
- AI system inventory with risk tiers, driving which Annex A controls apply and generating the Statement of Applicability.
- Governance KPIs over time (coverage trend, time to close gaps, overdue reviews).
- Evidence links per requirement.
- The 2027 SOC 2 Trust Services Criteria once final, with a transition gap view.

## A note on the standards

Requirement descriptions in this project are short summaries written for the tool. They are not the text of ISO/IEC 42001 or the AICPA Trust Services Criteria. The ISO 42001 to SOC 2 crosswalk is a starting point; confirm it against your auditor's mapping. This tool supports governance work and is not legal or audit advice.

## License

MIT
