"""Privacy-preserving identifiers for natural-person contractors."""
import hashlib
import hmac


def contractor_label(document_type: str | None, document: str | None, salt: str) -> str | None:
    """Return a stable pseudonym for a natural person and a public key for a company.

    Never persist the input document for natural persons. The keyed hash is resistant to
    offline enumeration when the salt remains secret.
    """
    if not document:
        return None
    normalized_type = (document_type or "").strip().casefold()
    normalized_document = "".join(ch for ch in document if ch.isalnum())
    company_types = {
        "nit",
        "número de identificación tributaria",
        "numero de identificacion tributaria",
    }
    if normalized_type not in company_types:
        digest = hmac.new(
            salt.encode(), normalized_document.encode(), hashlib.sha256
        ).hexdigest()[:8]
        return f"Persona natural #{digest}"
    return f"NIT {normalized_document}"
