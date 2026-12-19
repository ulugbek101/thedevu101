from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from app_main.models import Project

from .models import News, Post


class CanonicalSite:
    """Подмена «текущего сайта» для sitemap: домен берётся из SITE_URL, а не из запроса

    Иначе при заходе через www.thedevu101.uz или по http за прокси ссылки в sitemap
    расходятся с canonical-адресами страниц.
    """

    def __init__(self):
        self.domain = urlsplit(settings.SITE_URL).netloc


class SiteSitemap(Sitemap):
    """Базовый sitemap: адреса на всех языках, с hreflang, всегда на канонический домен"""

    i18n = True          # emit one URL per language
    alternates = True    # with hreflang alternates
    x_default = True     # and x-default pointing at the default language

    def get_urls(self, page=1, site=None, protocol=None):
        protocol = urlsplit(settings.SITE_URL).scheme or "https"
        return super().get_urls(page=page, site=CanonicalSite(), protocol=protocol)


class EntrySitemap(SiteSitemap):
    changefreq = "weekly"
    priority = 0.8
    model = None

    def items(self):
        return self.model.objects.filter(is_published=True).order_by("-published_at", "-created")

    def lastmod(self, obj):
        return obj.updated


class PostSitemap(EntrySitemap):
    model = Post


class NewsSitemap(EntrySitemap):
    model = News


class ProjectSitemap(SiteSitemap):
    changefreq = "monthly"
    priority = 0.7

    def items(self):
        return Project.objects.all()

    def lastmod(self, obj):
        return obj.updated


def latest_update(*models):
    """Дата последнего изменения среди опубликованных записей указанных моделей или None

    Пример: latest_update(Post, News) -> updated самой свежей из постов и новостей
    """
    latest = None
    for model in models:
        queryset = model.objects.all()
        if any(field.name == "is_published" for field in model._meta.fields):
            queryset = queryset.filter(is_published=True)
        entry = queryset.order_by("-updated").first()
        if entry is not None and (latest is None or entry.updated > latest):
            latest = entry.updated
    return latest


class StaticSitemap(SiteSitemap):
    changefreq = "weekly"

    # (имя маршрута, приоритет, модели, по которым считается lastmod)
    PAGES = (
        ("index", 1.0, (Post, News)),
        ("content:post_list", 0.9, (Post,)),
        ("content:news_list", 0.9, (News,)),
        ("portfolio", 0.7, (Project,)),
        ("work_history", 0.6, ()),
    )

    def items(self):
        return [name for name, _priority, _models in self.PAGES]

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        for name, priority, _models in self.PAGES:
            if name == item:
                return priority
        return 0.5

    def lastmod(self, item):
        for name, _priority, models in self.PAGES:
            if name == item and models:
                return latest_update(*models)
        return None


sitemaps = {
    "static": StaticSitemap,
    "posts": PostSitemap,
    "news": NewsSitemap,
    "projects": ProjectSitemap,
}
