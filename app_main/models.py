import re
import uuid

from django.db import models
from django.urls import reverse
from django.utils.text import normalize_newlines, slugify
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from .icons import add_icons, technology_icon, validate_icons


class Project(models.Model):
    """A portfolio project with its own detail page (/projects/<slug>/)."""

    title = models.CharField(_("title"), max_length=255, unique=True)
    slug = models.SlugField(
        _("slug"), max_length=255, unique=True, blank=True,
        help_text=_("Address of the project page; filled from the title when empty. Same in every language."),
    )
    link = models.URLField(_("link"), max_length=255, blank=True)
    repo_link = models.URLField(_("source code"), max_length=255, blank=True)
    app_store_link = models.URLField(
        _("App Store link"), max_length=255, blank=True,
        help_text=_("For mobile apps: the app's App Store page."),
    )
    google_play_link = models.URLField(
        _("Google Play link"), max_length=255, blank=True,
        help_text=_("For mobile apps: the app's Google Play page."),
    )
    description = models.TextField(
        _("description"), null=True, blank=True,
        help_text=_("Short summary: shown on the card, in search results and when the link is shared."),
    )
    body = models.TextField(
        _("what was done"), blank=True, validators=[validate_icons],
        help_text=_("The full story: separate paragraphs with an empty line. A paragraph may start with its icon: [lock] Sign-in."),
    )
    features = models.TextField(
        _("features"), blank=True, validators=[validate_icons],
        help_text=_("What the site has — one feature per line. A line may start with its icon: [chart] Analytics."),
    )
    technologies = models.CharField(
        _("technologies"), max_length=255, blank=True,
        help_text=_("Comma-separated, for example: Django, PostgreSQL, Tailwind."),
    )
    role = models.CharField(_("role"), max_length=255, blank=True, help_text=_("For example: design, back-end and deployment."))
    year = models.PositiveSmallIntegerField(_("year"), null=True, blank=True)
    photo = models.ImageField(_("photo"), upload_to="project-photos/")

    is_featured = models.BooleanField(_("featured"), default=False)
    order = models.PositiveIntegerField(_("order"), default=0)

    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("order", "-created")
        verbose_name = _("project")
        verbose_name_plural = _("projects")

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self.build_slug()
        super().save(*args, **kwargs)

    def build_slug(self):
        """Slug from the title, or from the id when the title has no Latin letters

        Пример: "AZIYA PROM TORG" -> "aziya-prom-torg"
        """
        return slugify(self.title, allow_unicode=False) or f"project-{str(self.id)[:8]}"

    def get_absolute_url(self):
        return reverse("project_detail", kwargs={"slug": self.slug})

    @property
    def store_links(self):
        """[(label, url, icon)] for the store badges, App Store first."""
        links = []
        if self.app_store_link:
            links.append(("App Store", self.app_store_link, "i-apple"))
        if self.google_play_link:
            links.append(("Google Play", self.google_play_link, "i-google-play"))
        return links

    @property
    def technology_list(self):
        return [item.strip() for item in (self.technologies or "").split(",") if item.strip()]

    @property
    def feature_list(self):
        return [line.strip() for line in (self.features or "").splitlines() if line.strip()]

    @property
    def paragraph_list(self):
        """Абзацы рассказа, между ними пустая строка: "Вход.\n\nСервер." -> ["Вход.", "Сервер."]"""
        text = normalize_newlines(self.body or "").strip()
        return re.split(r"\n\s*\n", text) if text else []

    @property
    def technology_items(self):
        """Технологии с логотипами: "Django 5.1" -> [{"icon": "django", "text": "Django 5.1"}]"""
        return [{"icon": technology_icon(name), "text": name} for name in self.technology_list]

    @property
    def feature_items(self):
        """Возможности с иконками, без отметки ставится галочка: "Чат" -> [{"icon": "check", "text": "Чат"}]"""
        return add_icons(self.feature_list, default_icon="check")

    @property
    def paragraph_items(self):
        """Абзацы с иконками, без отметки иконки нет: "[lock] Вход." -> [{"icon": "lock", "text": "Вход."}]"""
        return add_icons(self.paragraph_list)


class ProjectImage(models.Model):
    """A screenshot in the gallery of a project page."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="images", verbose_name=_("project"))
    image = models.ImageField(_("image"), upload_to="project-screens/")
    caption = models.CharField(_("caption"), max_length=255, blank=True)
    order = models.PositiveIntegerField(_("order"), default=0)

    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("order", "created")
        verbose_name = _("project image")
        verbose_name_plural = _("project images")

    def __str__(self):
        return self.caption or self.image.name


class Job(models.Model):
    """A position in the work-history timeline (newest first)."""

    company = models.CharField(_("company"), max_length=255)
    position = models.CharField(_("position"), max_length=255, blank=True)
    logo = models.ImageField(
        _("logo"), upload_to="job-logos/", null=True, blank=True,
        help_text=_("Shown as a round avatar."),
    )
    responsibilities = models.TextField(
        _("responsibilities"),
        help_text=_("What you did here — one item per line is rendered as a list."),
    )
    start_date = models.DateField(_("worked from"))
    end_date = models.DateField(
        _("worked until"), null=True, blank=True,
        help_text=_("Leave empty and tick “currently working here” for an ongoing job."),
    )
    is_current = models.BooleanField(
        _("currently working here"), default=False,
        help_text=_("Ongoing — the end date is treated as today when computing duration."),
    )
    order = models.PositiveIntegerField(
        _("order"), default=0,
        help_text=_("Lower numbers appear first. Ties fall back to newest start date."),
    )

    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("order", "-start_date")
        verbose_name = _("job")
        verbose_name_plural = _("work history")

    @property
    def effective_end(self):
        """Actual end date, or today for an ongoing position."""
        if self.is_current or not self.end_date:
            return timezone.localdate()
        return self.end_date

    @property
    def duration(self):
        """Стаж в календарных месяцах включительно, как в hh.ru, с переводом

        Пример: март 2024 — декабрь 2024 -> «10 months», февраль 2025 — по сей день
        (ноябрь 2026) -> «1 year 10 months», начало в будущем -> «Less than a month»
        """
        start, end = self.start_date, self.effective_end
        if not start:
            return ""
        # Оба крайних месяца считаются целиком: декабрь — декабрь -> 1 месяц
        months = (end.year - start.year) * 12 + (end.month - start.month) + 1
        months = max(months, 0)
        years, months = divmod(months, 12)
        parts = []
        if years:
            parts.append(ngettext("%(n)d year", "%(n)d years", years) % {"n": years})
        if months:
            parts.append(ngettext("%(n)d month", "%(n)d months", months) % {"n": months})
        if not parts:
            # Обычный gettext, а не ленивый _: join принимает только str
            parts.append(gettext("Less than a month"))
        return " ".join(parts)

    def __str__(self):
        end = _("present") if self.is_current else (self.end_date or "—")
        return f"{self.company} ({self.start_date} – {end})"
