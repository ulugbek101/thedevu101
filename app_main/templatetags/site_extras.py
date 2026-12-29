import hashlib
import json

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.urls import reverse, translate_url
from django.utils.safestring import mark_safe
from django.utils.translation import get_language, gettext

register = template.Library()

_STATIC_VERSIONS = {}


@register.simple_tag
def static_v(path):
    """`{% static %}` plus a content hash: ``/static/css/app.css?v=1a2b3c4d``.

    nginx caches /static/ for 30 days, so without this visitors keep an old
    stylesheet or script after a deploy. The hash is computed once per process
    from the source file and changes whenever the file changes.
    """
    version = _STATIC_VERSIONS.get(path)
    if version is None:
        version = "0"
        source = finders.find(path)
        if source:
            with open(source, "rb") as handle:
                version = hashlib.md5(handle.read()).hexdigest()[:8]
        if not settings.DEBUG:
            _STATIC_VERSIONS[path] = version
    return f"{static(path)}?v={version}"

OWNER_NAME = "Ulugbek Umaraliyev"
OWNER_PROFILES = (
    "https://github.com/ulugbek101",
    "https://t.me/thedevu101",
)


@register.simple_tag(takes_context=True)
def alternate_links(context):
    """Return [{'code', 'url'}] absolute alternate URLs for each language.

    For pages whose path is the same across languages (home, lists, static),
    Django's translate_url swaps the language prefix correctly. Detail pages
    with translated slugs pass an explicit ``alternate_urls`` dict in context,
    which takes precedence.

    The list ends with ``x-default`` pointing at the default-language (Uzbek)
    URL, as search engines expect for visitors whose language we don't serve.
    """
    request = context.get("request")
    explicit = context.get("alternate_urls")  # {'uz': '/...', 'ru': '/ru/...'}
    links = []
    for code, _name in settings.LANGUAGES:
        if explicit and code in explicit:
            path = explicit[code]
        elif request is not None:
            path = translate_url(request.get_full_path(), code)
        else:
            continue
        links.append({"code": code, "url": _absolute(path)})
    for link in links:
        if link["code"] == settings.LANGUAGE_CODE:
            links.append({"code": "x-default", "url": link["url"]})
            break
    return links


@register.simple_tag(takes_context=True)
def canonical_url(context):
    explicit = context.get("canonical")
    if explicit:
        return _absolute(explicit)
    request = context.get("request")
    return _absolute(request.get_full_path()) if request else settings.SITE_URL


def _absolute(path):
    if path.startswith("http"):
        return path
    return f"{settings.SITE_URL.rstrip('/')}{path}"


@register.simple_tag(takes_context=True)
def jsonld(context):
    """Структурированные данные schema.org (JSON-LD) для текущей страницы

    На каждой странице: WebSite и Person (владелец сайта). На странице поста или
    новости дополнительно BlogPosting/NewsArticle и BreadcrumbList.
    Пример: /posts/django-tips/ -> @graph из WebSite, Person, BlogPosting, BreadcrumbList
    """
    site_url = settings.SITE_URL.rstrip("/")
    language = get_language() or settings.LANGUAGE_CODE
    person_id = f"{site_url}/#person"
    website_id = f"{site_url}/#website"

    person = {
        "@type": "Person",
        "@id": person_id,
        "name": OWNER_NAME,
        "url": f"{site_url}/",
        "jobTitle": gettext("Full-Stack Developer"),
        "sameAs": list(OWNER_PROFILES),
    }
    website = {
        "@type": "WebSite",
        "@id": website_id,
        "url": f"{site_url}/",
        "name": settings.SITE_NAME,
        "inLanguage": language,
        "publisher": {"@id": person_id},
    }
    graph = [website, person]

    entry = context.get("entry")
    if entry is not None and context.get("og_type") == "article":
        graph.extend(_article_graph(context, entry, language, person_id, site_url))
    project = context.get("project")
    if project is not None:
        graph.extend(_project_graph(context, project, language, person_id, site_url))

    data = {"@context": "https://schema.org", "@graph": graph}
    # "</" внутри строки закрыл бы тег <script>: экранируем, как делает json_script
    return mark_safe(json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def _article_graph(context, entry, language, person_id, site_url):
    """Узлы Article и BreadcrumbList для страницы записи"""
    kind = context.get("kind", "post")
    canonical = _absolute(context.get("canonical") or entry.get_absolute_url())
    if kind == "news":
        article_type = "NewsArticle"
        section_name = gettext("News")
        section_url = _absolute(reverse("content:news_list"))
    else:
        article_type = "BlogPosting"
        section_name = gettext("Posts")
        section_url = _absolute(reverse("content:post_list"))

    article = {
        "@type": article_type,
        "@id": f"{canonical}#article",
        "mainEntityOfPage": canonical,
        "url": canonical,
        "headline": entry.title[:110],
        "description": entry.meta_description or entry.excerpt,
        "inLanguage": language,
        "author": {"@id": person_id},
        "publisher": {"@id": person_id},
        "isPartOf": {"@id": f"{site_url}/#website"},
    }
    if entry.published_at:
        article["datePublished"] = entry.published_at.isoformat()
    if entry.updated:
        article["dateModified"] = entry.updated.isoformat()
    image = context.get("og_image_url")
    if image:
        article["image"] = [image]
    keywords = [tag.name for tag in entry.tags.all()]
    if keywords:
        article["keywords"] = keywords

    breadcrumbs = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": gettext("Home"), "item": f"{site_url}/"},
            {"@type": "ListItem", "position": 2, "name": section_name, "item": section_url},
            {"@type": "ListItem", "position": 3, "name": entry.title, "item": canonical},
        ],
    }
    return [article, breadcrumbs]


def _project_graph(context, project, language, person_id, site_url):
    """Узлы CreativeWork и BreadcrumbList для страницы проекта

    Пример: /projects/hitium/ -> CreativeWork с url сайта проекта, обложкой, технологиями
    как keywords и хлебные крошки Главная > Проекты > HITIUM
    """
    canonical = _absolute(context.get("canonical") or project.get_absolute_url())
    work = {
        "@type": "CreativeWork",
        "@id": f"{canonical}#project",
        "mainEntityOfPage": canonical,
        "name": project.title,
        "description": project.description or "",
        "inLanguage": language,
        "author": {"@id": person_id},
        "creator": {"@id": person_id},
        "isPartOf": {"@id": f"{site_url}/#website"},
    }
    same_as = [url for url in (project.link, project.app_store_link, project.google_play_link) if url]
    if same_as:
        work["url"] = same_as[0]
        work["sameAs"] = same_as
    if project.year:
        work["dateCreated"] = str(project.year)
    if project.updated:
        work["dateModified"] = project.updated.isoformat()
    images = []
    if context.get("og_image_url"):
        images.append(context["og_image_url"])
    images.extend(_absolute(shot.image.url) for shot in project.images.all())
    if images:
        work["image"] = images
    if project.technology_list:
        work["keywords"] = project.technology_list

    breadcrumbs = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": gettext("Home"), "item": f"{site_url}/"},
            {"@type": "ListItem", "position": 2, "name": gettext("Projects"), "item": _absolute(reverse("portfolio"))},
            {"@type": "ListItem", "position": 3, "name": project.title, "item": canonical},
        ],
    }
    return [work, breadcrumbs]


@register.filter
def stars(rate):
    """Return a list [True, True, ..., False] of length 5 for star rendering."""
    rate = int(rate or 0)
    return [i < rate for i in range(5)]
