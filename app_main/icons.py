"""Иконки в текстах проектов

Отметка в начале строки или абзаца задаёт иконку: "[chart] Аналитика"
Рисунки лежат в templates/components: общие в _icons.html, для проектов в _project_icons.html
"""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

# Иконки для возможностей и абзацев, те же имена показаны в админке
TEXT_ICONS = (
    "article", "attendance", "bell", "bolt", "business", "card", "catalog", "chart", "cloud", "dashboard",
    "download", "facebook", "fingerprint", "gift", "headset", "help", "instagram", "key", "language", "lock",
    "mail", "money", "palette", "people", "photos", "schedule", "school", "search", "server", "settings",
    "sms", "star", "store", "telegram", "terminal", "tiktok", "today", "tools", "translate", "verified",
    "youtube",
)

# Логотипы технологий: название строчными буквами, без версии
TECHNOLOGY_ICONS = {
    "aiogram": "telegram",
    "asyncpg": "database",
    "curl_cffi": "curl",
    "django": "django",
    "django channels": "bolt",
    "django rest framework": "django",
    "django-modeltranslation": "translate",
    "django-unfold": "dashboard",
    "docker": "docker",
    "eas update": "cloud",
    "expo": "expo",
    "expo push": "bell",
    "ffmpeg": "ffmpeg",
    "liquid glass": "apple",
    "nginx": "nginx",
    "postgresql": "postgresql",
    "python": "python",
    "react native": "react",
    "redis": "redis",
    "tailwind": "tailwind",
    "tailwind css": "tailwind",
    "typescript": "typescript",
    "yt-dlp": "download",
}
DEFAULT_TECHNOLOGY_ICON = "code"

# Отметка в начале строки: "[chart] Аналитика"
ICON_MARK = re.compile(r"^\s*\[([\w-]+)\]\s*", re.MULTILINE)

# Хвост названия, который не влияет на логотип: " 3.12" или " (iOS 26)"
VERSION_OR_NOTE = re.compile(r"\s*(\(.*\)|[\d.]+)$")


def split_icon(text):
    """Отделяет отметку с иконкой от текста

    Пример: "[chart] Аналитика" -> ("chart", "Аналитика"), "Аналитика" -> ("", "Аналитика")
    """
    mark = ICON_MARK.match(text)
    if not mark or mark[1] not in TEXT_ICONS:
        return "", text
    return mark[1], text[mark.end():]


def validate_icons(text):
    """Не даёт сохранить отметку, для которой нет рисунка

    Пример: "[chart] Аналитика" подходит, "[chrat] Аналитика" -> ValidationError «Нет такой иконки: chrat…»
    """
    unknown = [name for name in ICON_MARK.findall(text) if name not in TEXT_ICONS]
    if unknown:
        raise ValidationError(
            _("No such icon: %(names)s. The names are listed above the form."),
            params={"names": ", ".join(unknown)},
        )


def add_icons(texts, default_icon=""):
    """Готовит тексты с отметками для шаблона, без отметки берёт иконку по умолчанию

    Пример: ["[chart] Отчёты", "Чат"], "check" -> [{"icon": "chart", "text": "Отчёты"}, {"icon": "check", "text": "Чат"}]
    """
    items = []
    for source in texts:
        icon, text = split_icon(source)
        items.append({"icon": icon or default_icon, "text": text})
    return items


def technology_icon(name):
    """Подбирает логотип технологии, версия и пояснение в скобках не мешают

    Пример: "Python 3.12" -> "python", "Liquid Glass (iOS 26)" -> "apple", "Fortran" -> "code"
    """
    base_name = VERSION_OR_NOTE.sub("", name).lower()
    return TECHNOLOGY_ICONS.get(base_name, DEFAULT_TECHNOLOGY_ICON)
