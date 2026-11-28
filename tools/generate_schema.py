"""
tools/generate_schema.py
Stage E: Generate and validate JSON-LD structured data.
Produces LocalBusiness (trade subtype) + FAQPage schemas.
"""
import json
from typing import Any

try:
    import jsonschema
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False

# Map of service keywords to Schema.org LocalBusiness subtypes
SERVICE_TO_SCHEMA_TYPE = {
    "roof": "RoofingContractor",
    "roofing": "RoofingContractor",
    "hvac": "HVACBusiness",
    "heating": "HVACBusiness",
    "cooling": "HVACBusiness",
    "air conditioning": "HVACBusiness",
    "plumb": "Plumber",
    "plumbing": "Plumber",
    "fence": "GeneralContractor",
    "fencing": "GeneralContractor",
    "electric": "Electrician",
    "electrician": "Electrician",
    "paint": "HousePainter",
    "painting": "HousePainter",
    "landscap": "LandscapeService",
    "lawn": "LandscapeService",
    "concrete": "GeneralContractor",
    "general": "GeneralContractor",
}


def _detect_schema_type(primary_service: str) -> str:
    svc_lower = primary_service.lower()
    for keyword, schema_type in SERVICE_TO_SCHEMA_TYPE.items():
        if keyword in svc_lower:
            return schema_type
    return "HomeAndConstructionBusiness"


def generate_local_business_schema(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    website_url: str = "",
    phone: str = "",
    address_street: str = "",
    zip_code: str = "",
    rating: float = 0.0,
    review_count: int = 0,
    services_offered: list[str] | None = None,
    geo_lat: float | None = None,
    geo_lon: float | None = None,
) -> dict[str, Any]:
    """Generate a LocalBusiness JSON-LD schema dict."""
    schema_type = _detect_schema_type(primary_service)
    services_offered = services_offered or [primary_service]

    schema: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": business_name,
        "description": (
            f"{business_name} provides professional {primary_service} services in "
            f"{target_city}, {state_or_region}. Licensed, insured, and locally trusted."
        ),
        "url": website_url or f"https://www.{business_name.lower().replace(' ', '')}.com",
        "telephone": phone or "[YOUR PHONE NUMBER]",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": address_street or "[YOUR STREET ADDRESS]",
            "addressLocality": target_city,
            "addressRegion": state_or_region,
            "postalCode": zip_code or "[ZIP CODE]",
            "addressCountry": "US",
        },
        "areaServed": {
            "@type": "City",
            "name": target_city,
        },
        "hasOfferCatalog": {
            "@type": "OfferCatalog",
            "name": f"{primary_service.title()} Services",
            "itemListElement": [
                {
                    "@type": "Offer",
                    "itemOffered": {
                        "@type": "Service",
                        "name": svc.title(),
                    }
                }
                for svc in services_offered
            ],
        },
        "openingHoursSpecification": [
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "opens": "08:00",
                "closes": "18:00",
            },
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": ["Saturday"],
                "opens": "09:00",
                "closes": "14:00",
            },
        ],
        "priceRange": "$$",
        "currenciesAccepted": "USD",
        "paymentAccepted": "Cash, Credit Card, Check",
    }

    if rating > 0 and review_count > 0:
        schema["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": str(rating),
            "reviewCount": str(review_count),
            "bestRating": "5",
            "worstRating": "1",
        }

    if geo_lat is not None and geo_lon is not None:
        schema["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": geo_lat,
            "longitude": geo_lon,
        }

    return schema


def generate_faq_schema(faqs: list[dict[str, str]]) -> dict[str, Any]:
    """
    Generate a FAQPage JSON-LD schema.
    faqs: list of {"question": "...", "answer": "..."} dicts
    """
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": faq["question"],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": faq["answer"],
                },
            }
            for faq in faqs
        ],
    }


def default_faqs(primary_service: str, target_city: str, business_name: str) -> list[dict[str, str]]:
    """Generate sensible default FAQs for a local service business."""
    return [
        {
            "question": f"How much does {primary_service} cost in {target_city}?",
            "answer": (
                f"The cost of {primary_service} in {target_city} varies depending on the size of the job, "
                f"materials needed, and the complexity of the work. {business_name} offers free, "
                f"no-obligation estimates — contact us today for an accurate quote."
            ),
        },
        {
            "question": f"Are you licensed and insured in {target_city}?",
            "answer": (
                f"Yes. {business_name} is fully licensed and insured to perform {primary_service} in "
                f"{target_city} and surrounding areas. We carry general liability and workers' compensation insurance."
            ),
        },
        {
            "question": f"How quickly can you respond to a {primary_service} call in {target_city}?",
            "answer": (
                f"{business_name} offers same-day and next-day {primary_service} appointments in {target_city} "
                f"whenever possible. Emergency calls are responded to as quickly as possible."
            ),
        },
        {
            "question": f"Do you offer a warranty on your {primary_service} work?",
            "answer": (
                f"Yes. All {primary_service} work completed by {business_name} comes with a workmanship warranty. "
                f"We stand behind our work and will make it right if any issues arise."
            ),
        },
        {
            "question": f"What areas do you serve near {target_city}?",
            "answer": (
                f"{business_name} primarily serves {target_city} and the surrounding metro area. "
                f"Contact us to confirm service availability for your specific location."
            ),
        },
    ]


def validate_schema(schema: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Basic validation: checks required fields and JSON serializability.
    Returns (is_valid, list_of_errors).
    """
    errors: list[str] = []

    # Must be JSON-serializable
    try:
        json.dumps(schema)
    except (TypeError, ValueError) as e:
        errors.append(f"JSON serialization error: {e}")
        return False, errors

    # Required top-level fields
    required = ["@context", "@type"]
    if schema.get("@type") == "FAQPage":
        required.append("mainEntity")
    else:
        required.append("name")
    for field in required:
        if field not in schema:
            errors.append(f"Missing required field: '{field}'")

    if schema.get("@context") != "https://schema.org":
        errors.append("@context must be 'https://schema.org'")

    return len(errors) == 0, errors


def render_schema_script(schema: dict[str, Any]) -> str:
    """Render schema as a <script> tag string ready for HTML embedding."""
    return (
        '<script type="application/ld+json">\n'
        + json.dumps(schema, indent=2)
        + "\n</script>"
    )
