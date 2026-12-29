"""Idempotent synthetic seed data loader for local demos and testing.

All companies, domains, and contacts are fictional (.example TLD).
No scraped or real personal data is included.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.company import Company
from app.models.enums import LeadStatus, UserRole
from app.models.lead import Lead
from app.models.user import User
from app.utils.normalization import normalize_email

SYNTHETIC_USERS = [
    {
        "email": "gtm.demo@salesauto.example",
        "full_name": "Alex Rivera (Demo)",
        "role": UserRole.GTM_ENGINEER,
    }
]

SYNTHETIC_COMPANIES = [
    {
        "name": "NordVault Financial",
        "normalized_domain": "nordvault.example",
        "industry": "FinTech",
        "employee_range": "51-200",
        "employee_count": 140,
        "country": "Germany",
        "website": "https://nordvault.example",
        "description": "B2B treasury automation platform serving mid-market European CFO teams.",
    },
    {
        "name": "CloudLoom SaaS",
        "normalized_domain": "cloudloom.example",
        "industry": "B2B SaaS",
        "employee_range": "51-200",
        "employee_count": 95,
        "country": "United Kingdom",
        "website": "https://cloudloom.example",
        "description": "Workflow orchestration software preparing for enterprise security reviews.",
    },
    {
        "name": "MedBridge Systems",
        "normalized_domain": "medbridge.example",
        "industry": "HealthTech",
        "employee_range": "201-500",
        "employee_count": 260,
        "country": "Netherlands",
        "website": "https://medbridge.example",
        "description": (
            "Clinic intake and interoperability platform handling regulated patient data."
        ),
    },
    {
        "name": "PayHarbor Labs",
        "normalized_domain": "payharbor.example",
        "industry": "FinTech",
        "employee_range": "11-50",
        "employee_count": 38,
        "country": "France",
        "website": "https://payharbor.example",
        "description": "Embedded invoicing and payout APIs for vertical SaaS marketplaces.",
    },
    {
        "name": "GridSight AI",
        "normalized_domain": "gridsight.example",
        "industry": "AI / Data",
        "employee_range": "51-200",
        "employee_count": 112,
        "country": "Sweden",
        "website": "https://gridsight.example",
        "description": "Industrial energy forecasting platform selling into regulated utilities.",
    },
    {
        "name": "CraftDesk Commerce",
        "normalized_domain": "craftdesk.example",
        "industry": "E-commerce",
        "employee_range": "11-50",
        "employee_count": 24,
        "country": "Spain",
        "website": "https://craftdesk.example",
        "description": "Boutique storefront analytics tool focused on independent online brands.",
    },
    {
        "name": "SecuFlow DevTools",
        "normalized_domain": "secuflow.example",
        "industry": "Cybersecurity",
        "employee_range": "51-200",
        "employee_count": 78,
        "country": "Germany",
        "website": "https://secuflow.example",
        "description": "CI/CD secrets hygiene and posture checks for distributed engineering orgs.",
    },
    {
        "name": "HarborPrint Local",
        "normalized_domain": "harborprint.example",
        "industry": "Print Services",
        "employee_range": "1-10",
        "employee_count": 6,
        "country": "Ireland",
        "website": "https://harborprint.example",
        "description": "Regional print fulfillment shop serving local retail businesses.",
    },
]

SYNTHETIC_LEADS = [
    (
        "hanna.weber@nordvault.example", "Hanna", "Weber",
        "VP of Security & Compliance", "nordvault.example",
        "inbound_web", LeadStatus.QUALIFIED, -4,
    ),
    (
        "lukas.meyer@nordvault.example", "Lukas", "Meyer",
        "Head of Engineering", "nordvault.example",
        "csv_import", LeadStatus.NEW, -1,
    ),
    (
        "sophie.clarke@cloudloom.example", "Sophie", "Clarke",
        "CTO", "cloudloom.example",
        "inbound_web", LeadStatus.NEW, -2,
    ),
    (
        "david.patel@cloudloom.example", "David", "Patel",
        "RevOps Manager", "cloudloom.example",
        "partner_referral", LeadStatus.NURTURING, 5,
    ),
    (
        "emma.vandenberg@medbridge.example", "Emma", "van den Berg",
        "Chief Information Security Officer", "medbridge.example",
        "webhook", LeadStatus.QUALIFIED, -3,
    ),
    (
        "thomas.deboer@medbridge.example", "Thomas", "de Boer",
        "Compliance Lead", "medbridge.example",
        "csv_import", LeadStatus.CONTACTED, 2,
    ),
    (
        "camille.dubois@payharbor.example", "Camille", "Dubois",
        "Co-Founder & CEO", "payharbor.example",
        "inbound_web", LeadStatus.NEW, None,
    ),
    (
        "jonas.berg@gridsight.example", "Jonas", "Berg",
        "VP Engineering", "gridsight.example",
        "webhook", LeadStatus.NEW, -5,
    ),
    (
        "marta.silva@craftdesk.example", "Marta", "Silva",
        "Marketing Coordinator", "craftdesk.example",
        "csv_import", LeadStatus.NURTURING, 10,
    ),
    (
        "felix.schmidt@secuflow.example", "Felix", "Schmidt",
        "Head of Governance", "secuflow.example",
        "partner_referral", LeadStatus.QUALIFIED, -1,
    ),
    (
        "nina.keller@secuflow.example", "Nina", "Keller",
        "Security Operations Analyst", "secuflow.example",
        "csv_import", LeadStatus.NEW, None,
    ),
    (
        "owen.murphy@harborprint.example", "Owen", "Murphy",
        "Operations Assistant", "harborprint.example",
        "manual", LeadStatus.DISQUALIFIED, None,
    ),
]


def seed_database(db: Session) -> dict[str, int]:
    """Insert synthetic demo records idempotently and return counts created."""
    created_users = 0
    created_companies = 0
    created_leads = 0

    for user_data in SYNTHETIC_USERS:
        existing_user = db.scalar(select(User).where(User.email == user_data["email"]))
        if not existing_user:
            db.add(User(**user_data))
            created_users += 1

    company_map: dict[str, Company] = {}
    for company_data in SYNTHETIC_COMPANIES:
        domain = company_data["normalized_domain"]
        existing_company = db.scalar(select(Company).where(Company.normalized_domain == domain))
        if not existing_company:
            existing_company = Company(**company_data)
            db.add(existing_company)
            db.flush()
            created_companies += 1
        company_map[domain] = existing_company

    now = datetime.now(UTC)
    for email, first, last, title, domain, source, status, followup_offset_days in SYNTHETIC_LEADS:
        norm_email = normalize_email(email)
        existing_lead = db.scalar(select(Lead).where(Lead.normalized_email == norm_email))
        if not existing_lead:
            followup_at = (
                now + timedelta(days=followup_offset_days)
                if followup_offset_days is not None
                else None
            )
            db.add(
                Lead(
                    company_id=company_map[domain].id,
                    email=email,
                    normalized_email=norm_email,
                    first_name=first,
                    last_name=last,
                    job_title=title,
                    source=source,
                    status=str(status),
                    next_followup_at=followup_at,
                )
            )
            created_leads += 1

    db.commit()
    return {
        "users_created": created_users,
        "companies_created": created_companies,
        "leads_created": created_leads,
    }


if __name__ == "__main__":
    with SessionLocal() as session:
        summary = seed_database(session)
        print(f"Seed complete: {summary}")
