import csv
import io
import re
from typing import Any

from app.core.exceptions import AppException
from app.models.enums import LeadStatus
from app.utils.normalization import clean_optional_text

MAX_CSV_BYTES = 5 * 1024 * 1024  # 5 MB safety limit
MAX_CSV_ROWS = 5_000

HEADER_ALIASES: dict[str, str] = {
    "email": "email",
    "work_email": "email",
    "email_address": "email",
    "first_name": "first_name",
    "firstname": "first_name",
    "last_name": "last_name",
    "lastname": "last_name",
    "full_name": "full_name",
    "name": "full_name",
    "job_title": "job_title",
    "title": "job_title",
    "role": "job_title",
    "phone": "phone",
    "phone_number": "phone",
    "source": "source",
    "status": "status",
    "company": "company_name",
    "company_name": "company_name",
    "organization": "company_name",
    "domain": "company_domain",
    "company_domain": "company_domain",
    "website": "company_website",
    "company_website": "company_website",
    "industry": "company_industry",
    "company_industry": "company_industry",
    "employee_range": "company_employee_range",
    "company_size": "company_employee_range",
    "company_employee_range": "company_employee_range",
    "employee_count": "company_employee_count",
    "employees": "company_employee_count",
    "company_employee_count": "company_employee_count",
    "country": "company_country",
    "company_country": "company_country",
    "description": "company_description",
    "company_description": "company_description",
}


def normalize_header(raw_header: str) -> str:
    cleaned = raw_header.lstrip("\ufeff").strip().lower()
    cleaned = re.sub(r"[\s\-]+", "_", cleaned)
    return HEADER_ALIASES.get(cleaned, cleaned)


def parse_csv_bytes(content: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    """Decode and parse uploaded CSV bytes into normalized headers and (line_no, row) pairs."""
    if not content:
        raise AppException("Uploaded CSV file is empty", code="empty_csv", status_code=400)
    if len(content) > MAX_CSV_BYTES:
        raise AppException(
            f"CSV file exceeds maximum allowed size of {MAX_CSV_BYTES // (1024 * 1024)} MB",
            code="csv_too_large",
            status_code=413,
        )

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppException(
            "CSV file must be UTF-8 encoded",
            code="invalid_encoding",
            status_code=400,
        ) from exc

    stream = io.StringIO(text, newline="")
    reader = csv.reader(stream)
    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise AppException(
            "Uploaded CSV file has no header row", code="empty_csv", status_code=400
        ) from exc

    headers = [normalize_header(h) for h in raw_headers]
    if "email" not in headers:
        raise AppException(
            "CSV is missing required 'email' column",
            code="missing_required_columns",
            status_code=400,
        )
    if "first_name" not in headers and "full_name" not in headers:
        raise AppException(
            "CSV must contain either a 'first_name' or 'full_name' column",
            code="missing_required_columns",
            status_code=400,
        )

    rows: list[tuple[int, dict[str, str]]] = []
    for line_number, values in enumerate(reader, start=2):
        # Skip completely blank trailing lines
        if not values or all(not cell.strip() for cell in values):
            continue
        if len(rows) >= MAX_CSV_ROWS:
            raise AppException(
                f"CSV exceeds maximum supported row limit ({MAX_CSV_ROWS} rows)",
                code="too_many_rows",
                status_code=400,
            )
        row_dict: dict[str, str] = {}
        for idx, header in enumerate(headers):
            if header:
                row_dict[header] = values[idx].strip() if idx < len(values) else ""
        if len(values) > len(headers):
            row_dict["__extra_columns__"] = str(len(values) - len(headers))
        rows.append((line_number, row_dict))

    return headers, rows


def map_row_to_lead_payload(row: dict[str, str]) -> dict[str, Any]:
    """Transform a normalized CSV row dict into LeadCreate kwargs."""
    if "__extra_columns__" in row:
        raise ValueError(
            f"Row has {row['__extra_columns__']} unexpected extra column(s)"
        )

    first_name = clean_optional_text(row.get("first_name"))
    last_name = clean_optional_text(row.get("last_name")) or ""
    full_name = clean_optional_text(row.get("full_name"))
    if not first_name and full_name:
        parts = full_name.split(" ", 1)
        first_name = parts[0]
        if not last_name and len(parts) > 1:
            last_name = parts[1]

    raw_emp_count = clean_optional_text(row.get("company_employee_count"))
    emp_count: int | None = None
    if raw_emp_count is not None:
        cleaned_num = raw_emp_count.replace(",", "")
        try:
            emp_count = int(cleaned_num)
        except ValueError as exc:
            raise ValueError(
                f"Invalid employee_count '{raw_emp_count}': must be an integer"
            ) from exc

    raw_status = clean_optional_text(row.get("status"))
    status_value = LeadStatus.NEW
    if raw_status:
        try:
            status_value = LeadStatus(raw_status.lower())
        except ValueError as exc:
            allowed = ", ".join(s.value for s in LeadStatus)
            raise ValueError(f"Invalid status '{raw_status}'. Allowed: {allowed}") from exc

    return {
        "email": row.get("email", ""),
        "first_name": first_name or "",
        "last_name": last_name,
        "job_title": clean_optional_text(row.get("job_title")),
        "phone": clean_optional_text(row.get("phone")),
        "source": clean_optional_text(row.get("source")) or "csv_import",
        "status": status_value,
        "company_name": clean_optional_text(row.get("company_name")),
        "company_domain": clean_optional_text(row.get("company_domain")),
        "company_website": clean_optional_text(row.get("company_website")),
        "company_industry": clean_optional_text(row.get("company_industry")),
        "company_employee_range": clean_optional_text(row.get("company_employee_range")),
        "company_employee_count": emp_count,
        "company_country": clean_optional_text(row.get("company_country")),
        "company_description": clean_optional_text(row.get("company_description")),
    }
