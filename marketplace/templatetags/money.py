from django import template

register = template.Library()


@register.filter
def pence_to_pounds(value):
    """Template filter: 1800 -> '£18.00'. Keeps money formatting in one
    place instead of repeating division-by-100 logic in every template."""
    if value is None:
        return ""
    return f"£{value / 100:.2f}"
