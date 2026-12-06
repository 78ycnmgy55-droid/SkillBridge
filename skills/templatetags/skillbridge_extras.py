from decimal import Decimal, InvalidOperation

from django import template


register = template.Library()


@register.filter
def currency(value):
    try:
        return f"{Decimal(value):,.2f}"
    except (InvalidOperation, TypeError, ValueError):
        return value


@register.filter
def status_badge_class(value):
    return {
        "PENDING": "warning",
        "ACCEPTED": "primary",
        "REJECTED": "danger",
        "CANCELLED": "secondary",
        "COMPLETED": "success",
    }.get(str(value).upper(), "secondary")
