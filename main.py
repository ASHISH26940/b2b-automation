#!/usr/bin/env python3
import argparse

from src import brevo
from src.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="Automated B2B Cold Outreach Pipeline")
    parser.add_argument("domain", help="Seed company domain (e.g. stripe.com)")
    parser.add_argument("--send", action="store_true", help="Actually send emails after checkpoint")
    parser.add_argument("--max-companies", type=int, default=5, help="Max similar companies to find")
    parser.add_argument("--max-contacts", type=int, default=3, help="Max contacts per company")
    parser.add_argument("--max-emails", type=int, default=20, help="Max emails to resolve and send")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt")

    args = parser.parse_args()

    print(f"B2B Outreach Pipeline")
    print(f"Seed domain: {args.domain}")
    print()

    result = run_pipeline(
        seed_domain=args.domain,
        max_companies=args.max_companies,
        max_contacts_per_company=args.max_contacts,
        max_emails=args.max_emails,
        send=False,
    )

    if not result.drafts:
        print("\nNo drafts to send. Done.")
        return

    if not args.send:
        print(f"\nDry run complete. Pass --send to fire emails.")
        return

    if not args.yes:
        print(f"\nSend {len(result.drafts)} emails? [y/N] ", end="")
        choice = input().strip().lower()
        if choice != "y":
            print("Cancelled.")
            return

    print(f"\n{'='*50}")
    print(f"Sending emails via Brevo")
    print(f"{'='*50}")
    sent = 0
    failed = 0
    for draft in result.drafts:
        try:
            brevo.send_email(draft.to_email, draft.to_name, draft.subject, draft.html_body)
            sent += 1
        except RuntimeError as e:
            print(f"  [FAIL] {draft.to_email}: {e}")
            failed += 1

    print(f"\nSent: {sent} | Failed: {failed}")


if __name__ == "__main__":
    main()
