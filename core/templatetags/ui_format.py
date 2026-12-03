"""Filtry do wyświetlania kwot i zmian (karta wartości portfela, kafelki).

Kwoty przychodzą już sformatowane przez fmt_2 ("84 312.47") albo jako liczby.
"""
from django import template

register = template.Library()


def _to_float(value):
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace(" ", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


@register.filter
def tone(value):
    """Klasa koloru dla zmiany: is-up / is-down / is-flat (css: .tone-*)."""
    number = _to_float(value)
    if number is None or round(number, 2) == 0:
        return "is-flat"
    return "is-up" if number > 0 else "is-down"


@register.filter
def arrow(value):
    """▲ dla wzrostu, ▼ dla spadku, nic dla zera."""
    number = _to_float(value)
    if number is None or round(number, 2) == 0:
        return ""
    return "▲" if number > 0 else "▼"


@register.filter
def signed(value):
    """Dokleja "+" do dodatniej wartości ("-" ma już wartość ujemna); "-0.00" -> "0.00"."""
    text = str(value)
    number = _to_float(value)
    if number is None:
        return text
    if round(number, 2) > 0 and not text.startswith("+"):
        return "+" + text
    if round(number, 2) == 0 and text.startswith("-"):
        return text[1:]
    return text


@register.filter
def money_int(value):
    """Część całkowita kwoty sformatowanej przez fmt_2: "84 312.47" -> "84 312"."""
    return str(value).rsplit(".", 1)[0]


@register.filter
def money_frac(value):
    """Grosze z separatorem: "84 312.47" -> ".47" (pusto, gdy brak części ułamkowej)."""
    parts = str(value).rsplit(".", 1)
    return "." + parts[1] if len(parts) == 2 else ""


RANGE_SHORT = {"1m": "1M", "3m": "3M", "6m": "6M", "ytd": "YTD", "1y": "1Y", "all": "MAX"}
RANGE_LONG = {
    "1m": "past month", "3m": "past 3 months", "6m": "past 6 months",
    "ytd": "year to date", "1y": "past year", "all": "all time",
}


@register.filter
def range_short(value):
    return RANGE_SHORT.get(value or "all", "MAX")


@register.filter
def range_long(value):
    return RANGE_LONG.get(value or "all", "all time")
