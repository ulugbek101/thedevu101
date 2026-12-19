from django.conf import settings
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _

from app_users.forms import ReviewForm
from app_users.models import Review
from content.models import Post

from .models import Job, Project


def index(request):
    context = {
        # Карточки показывают теги каждой записи: без prefetch это по запросу на карточку
        "featured_posts": Post.objects.filter(is_published=True).prefetch_related("tags")[:3],
        "reviews": Review.objects.filter(approved=True).select_related("user"),
        "review_form": ReviewForm(),
        "meta_title": _("Ulugbek Umaraliyev — Full-Stack Developer"),
        "meta_description": _(
            "Full-Stack developer with 5+ years of experience building web apps and "
            "Telegram bots. Projects, posts, news and reviews."
        ),
    }
    return render(request, "app_main/index.html", context)


def portfolio(request):
    context = {
        "projects": Project.objects.all(),
        "meta_title": _("Projects — Ulugbek Umaraliyev"),
        "meta_description": _("Web apps, Telegram bots and other projects built by Ulugbek Umaraliyev."),
    }
    return render(request, "app_main/portfolio.html", context)


def project_detail(request, slug):
    # Галерея нужна в шаблоне и в JSON-LD: тянем её одним запросом вместе с проектом
    project = get_object_or_404(Project.objects.prefetch_related("images"), slug=slug)
    context = {
        "project": project,
        "meta_title": f"{project.title} — {_('Projects')} — Ulugbek Umaraliyev",
        "meta_description": project.description or _("Web apps, Telegram bots and other projects built by Ulugbek Umaraliyev."),
        "og_image_url": f"{settings.SITE_URL.rstrip('/')}{project.photo.url}" if project.photo else None,
        "canonical": project.get_absolute_url(),
    }
    return render(request, "app_main/project_detail.html", context)


def work_history(request):
    context = {
        "jobs": Job.objects.all(),
        "meta_title": _("Work history — Ulugbek Umaraliyev"),
        "meta_description": _("Work experience and career history of Full-Stack developer Ulugbek Umaraliyev."),
    }
    return render(request, "app_main/work_history.html", context)
