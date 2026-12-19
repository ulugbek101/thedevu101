import re

from django.conf import settings

# Идентификаторы счётчиков вставляются в <script> как есть, поэтому допускаем
# только их штатный формат: GA4 — "G-" и буквы/цифры, Метрика — только цифры.
GA_ID_PATTERN = re.compile(r"^G-[A-Z0-9]+$")
METRIKA_ID_PATTERN = re.compile(r"^\d+$")


def site_meta(request):
    """Expose canonical site info to every template (for SEO / Open Graph)."""
    return {
        "SITE_URL": settings.SITE_URL,
        "SITE_DOMAIN": settings.SITE_DOMAIN,
        "SITE_NAME": settings.SITE_NAME,
    }


def valid_id(value, pattern):
    """Значение, если оно подходит под формат, иначе пустая строка

    Пример: valid_id("G-ABC123", GA_ID_PATTERN) -> "G-ABC123", valid_id("abc", ...) -> ""
    """
    value = (value or "").strip()
    if pattern.match(value):
        return value
    return ""


def analytics(request):
    """Счётчики и коды подтверждения сайта: пустое значение — тег не выводится

    Пример: GA_MEASUREMENT_ID="G-ABC123" -> в <head> появится gtag.js, "" -> ничего
    """
    return {
        "GA_MEASUREMENT_ID": valid_id(settings.GA_MEASUREMENT_ID, GA_ID_PATTERN),
        "YANDEX_METRIKA_ID": valid_id(settings.YANDEX_METRIKA_ID, METRIKA_ID_PATTERN),
        "GOOGLE_SITE_VERIFICATION": settings.GOOGLE_SITE_VERIFICATION,
        "YANDEX_VERIFICATION": settings.YANDEX_VERIFICATION,
    }
