"""Общедоступные учебные документы мебельного магазина «Красный стул» (Глава 8)."""

VERSION = "2026-11-01"

PAGES = {
    "terms": (
        "legal.terms",
        [
            ("legal.terms.scope", ["legal.terms.scope_text"]),
            ("legal.terms.prices", ["legal.terms.prices_text"]),
            ("legal.terms.order", ["legal.terms.order_text"]),
            ("legal.terms.points", ["legal.terms.points_text"]),
            ("legal.terms.rights", ["legal.terms.rights_text"]),
        ],
    ),
    "privacy": (
        "legal.privacy",
        [
            ("legal.privacy.operator", ["legal.privacy.operator_text"]),
            ("legal.privacy.data", ["legal.privacy.data_text"]),
            ("legal.privacy.purposes", ["legal.privacy.purposes_text"]),
            ("legal.privacy.basis", ["legal.privacy.basis_text"]),
            ("legal.privacy.storage", ["legal.privacy.storage_text"]),
            ("legal.privacy.rights", ["legal.privacy.rights_text"]),
        ],
    ),
    "cookies": (
        "legal.cookies",
        [
            ("legal.cookies.essential", ["legal.cookies.essential_text"]),
            ("legal.cookies.optional", ["legal.cookies.optional_text"]),
            ("legal.cookies.external", ["legal.cookies.external_text"]),
        ],
    ),
    "delivery-returns": (
        "legal.delivery",
        [
            ("legal.delivery.conditions", ["legal.delivery.conditions_text"]),
            ("legal.delivery.withdrawal", ["legal.delivery.withdrawal_text"]),
            ("legal.delivery.returns", ["legal.delivery.returns_text"]),
            ("legal.delivery.defects", ["legal.delivery.defects_text"]),
        ],
    ),
    "seller": (
        "legal.seller",
        [
            ("legal.seller.details", ["legal.seller.details_text"]),
            ("legal.seller.contacts", ["legal.seller.contacts_text"]),
        ],
    ),
}


def page(slug: str):
    """Получение только заранее описанного документа без чтения произвольных файлов."""
    result = PAGES.get(slug)
    if not result:
        return None
    return {
        "legal_title": result[0],
        "legal_sections": result[1],
        "legal_slug": slug,
        "legal_version": VERSION,
    }
