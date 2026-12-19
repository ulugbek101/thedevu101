from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.cache import cache_control

# Служебные разделы, которые поисковикам индексировать незачем: админка, загрузки
# редактора, переключатель языка, вход/регистрация/профиль, отправка комментариев.
PRIVATE_PATHS = ("/admin/", "/ckeditor5/", "/i18n/", "/users/", "/comment/")

# Параметры, которые не меняют содержимое страницы (метки рекламных кампаний):
# Yandex склеивает такие адреса в один, вместо того чтобы считать их дублями.
TRACKING_PARAMS = (
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "yclid", "gclid", "fbclid",
)


def language_prefixes():
    """Префиксы адресов для всех языков: язык по умолчанию без префикса

    Пример: LANGUAGES=(uz, ru, en), LANGUAGE_CODE="uz" -> ["", "/ru", "/en"]
    """
    prefixes = []
    for code, _name in settings.LANGUAGES:
        if code == settings.LANGUAGE_CODE:
            prefixes.append("")
        else:
            prefixes.append(f"/{code}")
    return prefixes


def disallow_rules():
    """Строки Disallow для служебных разделов на каждом языке плюс страницы поиска

    Пример: "/users/" -> "Disallow: /users/", "Disallow: /ru/users/", "Disallow: /en/users/"
    """
    rules = []
    for path in PRIVATE_PATHS:
        for prefix in language_prefixes():
            rules.append(f"Disallow: {prefix}{path}")
    # Результаты поиска (?q=...) — бесконечное число дублей списка
    rules.append("Disallow: /*?q=")
    rules.append("Disallow: /*&q=")
    return rules


@cache_control(max_age=86400)
def robots_txt(request):
    """robots.txt: всё открыто, кроме служебных разделов; у Yandex своя группа с Clean-param

    Yandex читает только «свою» группу, поэтому правила в ней повторяются целиком.
    """
    site_url = settings.SITE_URL.rstrip("/")
    rules = disallow_rules()
    lines = [
        "User-agent: *",
        "Allow: /",
        *rules,
        "",
        "User-agent: Yandex",
        "Allow: /",
        *rules,
        f"Clean-param: {'&'.join(TRACKING_PARAMS)}",
        "",
        f"Sitemap: {site_url}/sitemap.xml",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
