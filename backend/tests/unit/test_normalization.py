from app.utils.normalization import (
    clean_optional_text,
    extract_company_domain_from_email,
    is_valid_email,
    normalize_domain,
    normalize_email,
)


def test_normalize_email() -> None:
    assert normalize_email("  Alice.Smith@Acme.Example  ") == "alice.smith@acme.example"


def test_is_valid_email() -> None:
    assert is_valid_email("user@company.example") is True
    assert is_valid_email("invalid-email") is False
    assert is_valid_email("missing@domain") is False


def test_normalize_domain() -> None:
    assert normalize_domain("https://www.Acme.Example/pricing?ref=1") == "acme.example"
    assert normalize_domain("sub.acme.example") == "sub.acme.example"
    assert normalize_domain("   ") is None
    assert normalize_domain("notadomain") is None


def test_extract_company_domain_skips_free_providers() -> None:
    assert extract_company_domain_from_email("cto@nordvault.example") == "nordvault.example"
    assert extract_company_domain_from_email("person@gmail.com") is None
    assert extract_company_domain_from_email("person@Outlook.com") is None


def test_clean_optional_text() -> None:
    assert clean_optional_text("  VP   of  Security ") == "VP of Security"
    assert clean_optional_text("   ") is None
    assert clean_optional_text(None) is None
