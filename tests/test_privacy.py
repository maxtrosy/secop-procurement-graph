"""Privacy tests for natural-person contractor identifiers."""
from secopgraph.privacy import contractor_label


def test_natural_person_identifier_is_hashed_and_stable() -> None:
    raw_id = "123.456.789"
    label = contractor_label("CC", raw_id, "unit-test-salt")
    assert label is not None
    assert label.startswith("Persona natural #")
    assert raw_id not in label
    assert label == contractor_label("CC", raw_id, "unit-test-salt")
    assert label != contractor_label("CC", raw_id, "different-salt")


def test_company_nit_remains_identifiable() -> None:
    assert contractor_label("NIT", "900.123.456-7", "salt") == "NIT 9001234567"


def test_missing_identifier_stays_missing() -> None:
    assert contractor_label("CC", None, "salt") is None
