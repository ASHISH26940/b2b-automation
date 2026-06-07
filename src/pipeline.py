import json
import os
from datetime import datetime

from src.models import Company, Contact, EmailDraft, PipelineResult
from src import ocean, prospeo, brevo
from src.config import Config

RUNS_DIR = "runs"
TEMPLATE_PATH = "templates/email.html"


def _load_template() -> str:
    path = os.environ.get("EMAIL_TEMPLATE", TEMPLATE_PATH)
    if not os.path.exists(path):
        print(f"  [WARN] template not found at {path}, using inline fallback")
        return (
            "<html><body style=\"font-family: Arial, sans-serif; line-height: 1.6; color: #333;\">\n"
            "  <p>Hi {first_name},</p>\n"
            "  <p>I saw you're {title} at {company}. You folks in the {industry} space don't usually have trouble getting attention.</p>\n"
            "  <p>We build tools that help teams like yours automate the repetitive parts of outbound without turning into spam.</p>\n"
            "  <p>If that sounds relevant, I'm happy to share more. If not, no worries at all.</p>\n"
            "  <p>Best,<br>{sender_name}</p>\n"
            "</body></html>"
        )
    with open(path) as f:
        return f.read()


def _ensure_run_dir(seed_domain: str) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(RUNS_DIR, f"{ts}_{seed_domain}")
    os.makedirs(path, exist_ok=True)
    return path


def _write_jsonl(path: str, items: list[dict]):
    with open(path, "w") as f:
        for item in items:
            f.write(json.dumps(item) + "\n")


_template_cache: str | None = None


def _generate_draft(contact: Contact) -> EmailDraft:
    global _template_cache
    if _template_cache is None:
        _template_cache = _load_template()

    first_name = contact.full_name.split()[0] if contact.full_name else "there"
    title = contact.enriched_title or contact.title or "working"
    industry = contact.company_industry or "your"

    html_body = _template_cache.replace("{first_name}", first_name)
    html_body = html_body.replace("{title}", title)
    html_body = html_body.replace("{company}", contact.company_domain)
    html_body = html_body.replace("{industry}", industry)
    html_body = html_body.replace("{sender_name}", Config.BREVO_SENDER_NAME or "Ashish")

    subject = f"Quick thought for {first_name} at {contact.company_domain}"

    return EmailDraft(
        to_name=contact.full_name,
        to_email=contact.email,
        company_domain=contact.company_domain,
        subject=subject,
        html_body=html_body,
    )


def run_pipeline(
    seed_domain: str,
    max_companies: int = 5,
    max_contacts_per_company: int = 3,
    max_emails: int = 20,
    send: bool = False,
) -> PipelineResult:
    result = PipelineResult(seed_domain=seed_domain)
    run_dir = _ensure_run_dir(seed_domain)

    print(f"\n{'='*50}")
    print(f"Stage 1: Finding companies similar to {seed_domain}")
    print(f"{'='*50}")
    try:
        companies_data = ocean.search_lookalike(seed_domain, size=max_companies)
    except RuntimeError as e:
        print(f"  [ERROR] Ocean.io failed: {e}")
        companies_data = []

    if not companies_data:
        print("  No companies found. Pipeline stopped.")
        _write_jsonl(os.path.join(run_dir, "companies.jsonl"), [])
        return result

    result.companies = [Company(d["domain"], d["name"]) for d in companies_data[:max_companies]]
    _write_jsonl(os.path.join(run_dir, "companies.jsonl"), [c.__dict__ for c in result.companies])
    print(f"  → {len(result.companies)} companies saved")

    print(f"\n{'='*50}")
    print(f"Stage 2: Finding decision makers")
    print(f"{'='*50}")
    for company in result.companies:
        try:
            people = prospeo.search_people(company.domain)
        except RuntimeError as e:
            print(f"  [ERROR] Prospeo search failed for {company.domain}: {e}")
            continue

        for p in people[:max_contacts_per_company]:
            contact = Contact(
                person_id=p.get("person_id", ""),
                full_name=p.get("full_name", ""),
                title=p.get("title", ""),
                linkedin_url=p.get("linkedin_url", ""),
                company_domain=company.domain,
            )
            if contact.full_name and contact.linkedin_url:
                result.contacts.append(contact)

    _write_jsonl(os.path.join(run_dir, "decision_makers.jsonl"), [c.__dict__ for c in result.contacts])
    print(f"  → {len(result.contacts)} contacts saved")

    print(f"\n{'='*50}")
    print(f"Stage 3: Resolving emails via Prospeo enrich")
    print(f"{'='*50}")
    enriched = 0
    for contact in result.contacts:
        if max_emails and enriched >= max_emails:
            print(f"  Reached max {max_emails} emails, stopping enrich")
            break
        if not contact.linkedin_url:
            continue

        try:
            result_data = prospeo.enrich_email(contact.linkedin_url)
        except RuntimeError as e:
            print(f"  [ERROR] Prospeo enrich failed: {e}")
            continue

        if result_data:
            contact.email = result_data["email"]
            contact.enriched_title = result_data["enriched_title"]
            contact.company_industry = result_data["company_industry"]
            enriched += 1
        else:
            print(f"  [SKIP] no verified email for {contact.full_name}")

    contacts_with_email = [c for c in result.contacts if c.email]
    _write_jsonl(os.path.join(run_dir, "contacts.jsonl"), [c.__dict__ for c in contacts_with_email])
    print(f"  → {len(contacts_with_email)}/{len(result.contacts)} emails resolved")

    if not contacts_with_email:
        print("\nNo emails to send to. Pipeline finished.")
        return result

    print(f"\n{'='*50}")
    print(f"Stage 4: Generating email drafts")
    print(f"{'='*50}")
    for contact in contacts_with_email:
        draft = _generate_draft(contact)
        result.drafts.append(draft)

    _write_jsonl(os.path.join(run_dir, "drafts.jsonl"), [d.__dict__ for d in result.drafts])
    print(f"  → {len(result.drafts)} drafts generated")

    print(f"\n{'='*50}")
    print(f"CHECKPOINT")
    print(f"{'='*50}")
    print(f"  Companies found:    {len(result.companies)}")
    print(f"  Contacts found:     {len(result.contacts)}")
    print(f"  Emails resolved:    {len(contacts_with_email)}")
    print(f"  Drafts ready:       {len(result.drafts)}")
    print(f"\n  Preview (first {min(3, len(result.drafts))}):")
    for i, draft in enumerate(result.drafts[:3]):
        print(f"\n  --- Draft {i+1} ---")
        print(f"  To: {draft.to_name} <{draft.to_email}>")
        print(f"  Subject: {draft.subject}")
        print(f"  Body preview: {draft.html_body[:120]}...")

    if not send:
        print(f"\n  Dry run complete. Pass --send to fire emails.")
        print(f"  Run artifacts in: {run_dir}")
        return result

    print(f"\n{'='*50}")
    print(f"Stage 5: Sending emails via Brevo")
    print(f"{'='*50}")
    for draft in result.drafts:
        try:
            brevo.send_email(draft.to_email, draft.to_name, draft.subject, draft.html_body)
            result.sent_count += 1
        except RuntimeError as e:
            print(f"  [FAIL] {draft.to_email}: {e}")
            result.failed_count += 1

    print(f"\n  Sent: {result.sent_count} | Failed: {result.failed_count}")
    summary = {
        "seed_domain": seed_domain,
        "companies_found": len(result.companies),
        "contacts_found": len(result.contacts),
        "emails_resolved": len(contacts_with_email),
        "drafts_generated": len(result.drafts),
        "sent": result.sent_count,
        "failed": result.failed_count,
    }
    _write_jsonl(os.path.join(run_dir, "summary.json"), [summary])
    print(f"  Run artifacts in: {run_dir}")
    return result
