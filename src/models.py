from dataclasses import dataclass, field


@dataclass
class Company:
    domain: str
    name: str = ""


@dataclass
class Contact:
    person_id: str
    full_name: str
    title: str
    linkedin_url: str
    company_domain: str
    email: str = ""
    enriched_title: str = ""
    company_industry: str = ""


@dataclass
class EmailDraft:
    to_name: str
    to_email: str
    company_domain: str
    subject: str
    html_body: str


@dataclass
class PipelineResult:
    seed_domain: str
    companies: list[Company] = field(default_factory=list)
    contacts: list[Contact] = field(default_factory=list)
    drafts: list[EmailDraft] = field(default_factory=list)
    sent_count: int = 0
    failed_count: int = 0
