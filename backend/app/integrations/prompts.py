import json

from app.models.company import Company
from app.models.lead import Lead


def build_research_prompt(
    company: Company,
    lead: Lead,
    additional_context: str | None,
) -> str:
    context = {
        "company": {
            "name": company.name,
            "domain": company.normalized_domain,
            "industry": company.industry,
            "employee_range": company.employee_range,
            "employee_count": company.employee_count,
            "country": company.country,
            "website": company.website,
            "description": company.description,
        },
        "contact": {
            "name": " ".join(part for part in (lead.first_name, lead.last_name) if part),
            "job_title": lead.job_title,
        },
        "additional_user_context": additional_context,
    }
    return (
        "Research this company using web search and the supplied profile. Prefer the "
        "company's official site and reliable public sources. Never invent or infer as "
        "fact; leave unsupported fields null or empty and list them in unknown_fields. "
        "Separate sourced facts from sales-fit hypotheses. Do not put source URLs in "
        "the JSON; cite sources inline in your response so the API can retain citations. "
        "Return only a JSON object with summary, industry, business_model, employee_range, "
        "products_services (string array), potential_customer_fit, confidence_score "
        "(integer 0-100 reflecting evidence coverage), business_needs (string array), "
        "product_opportunities (string array), evidence_notes (string array), "
        "uncertainties (string array), and unknown_fields (string array). "
        f"Context: {json.dumps(context, ensure_ascii=False)}"
    )


def build_outreach_prompt(
    lead: Lead,
    company: Company | None,
    tone: str,
    additional_context: str | None,
    research: dict[str, object] | None = None,
    score: dict[str, object] | None = None,
) -> str:
    context = {
        "contact": {
            "first_name": lead.first_name,
            "last_name": lead.last_name,
            "job_title": lead.job_title,
        },
        "company": {
            "name": company.name if company else None,
            "industry": company.industry if company else None,
            "description": company.description if company else None,
        },
        "tone": tone,
        "additional_user_context": additional_context,
        "company_research": research,
        "transparent_icp_score": score,
    }
    return (
        "Draft a concise first-touch B2B sales email. Use only supplied facts. "
        "Do not pretend to have researched the recipient, do not invent company "
        "events or pain points, and do not claim a prior relationship. Include one "
        "low-pressure call to action. Return only a JSON object with subject and body "
        "as strings. This is an editable draft and must never be sent automatically.\n"
        f"Context: {json.dumps(context, ensure_ascii=False)}"
    )
