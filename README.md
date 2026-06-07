# Outreach Pipeline

Give it one company domain. It finds similar companies, finds their decision makers, finds their emails, and writes draft emails. No sending unless you explicitly tell it to.

## How it works

```
You type:  python3 main.py stripe.com
           ↓
Stage 1 — Ocean.io finds companies like stripe.com
           (razorpay.com, adyen.com, etc.)
           ↓
Stage 2 — Prospeo finds decision makers at those companies
           (CEO, VP, Director, Founder — only those titles)
           ↓
Stage 3 — Prospeo resolves each LinkedIn URL into a verified email
           ↓
Stage 4 — Generates HTML email drafts with a generic pitch
           ↓
You see a checkpoint: companies found, contacts, emails, drafts
Pipeline stops. Nothing is sent.
```

To actually send (if you ever want to): `python3 main.py stripe.com --send`

## Setup

Create `.env` in this directory with these values:

```
OCEAN_API_TOKEN=your_token
PROSPEO_API_KEY=your_key
BREVO_API_KEY=your_key
BREVO_SENDER_EMAIL=ashish@kaizol.in
BREVO_SENDER_NAME=Ashish
```

Ocean.io and Prospeo keys are required. Brevo keys are only needed if you use `--send` later.

## Usage

```
python3 main.py <domain> [options]
```

Options:

| Flag | Default | What it does |
|------|---------|-------------|
| `--max-companies` | 5 | Max similar companies to find |
| `--max-contacts` | 3 | Max contacts per company |
| `--max-emails` | 20 | Max emails to resolve total |
| `--send` | off | Actually send the emails |
| `--yes` | off | Skip confirmation prompt (use with --send) |

## Output

Every run creates a folder `runs/<timestamp>_<domain>/` with JSONL files:

- `companies.jsonl` — similar companies found
- `decision_makers.jsonl` — people found at those companies
- `contacts.jsonl` — people with resolved emails
- `drafts.jsonl` — the generated email drafts

## What it doesn't do

- No permission to email database
- No email templates you can customize (the pitch is hardcoded right now)
- No dedup across runs (each run is independent)
