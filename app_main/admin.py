from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from modeltranslation.admin import TabbedTranslationAdmin, TranslationStackedInline

from .models import Job, Project, ProjectImage


class ProjectImageInline(TranslationStackedInline):
    model = ProjectImage
    extra = 1
    fields = ("image", "caption", "order")


@admin.register(Project)
class ProjectAdmin(TabbedTranslationAdmin):
    list_display = ("title", "slug", "year", "is_featured", "order", "created")
    list_editable = ("is_featured", "order")
    search_fields = ("title", "description", "technologies")
    inlines = (ProjectImageInline,)
    fieldsets = (
        (None, {"fields": ("title", "slug", "link", "repo_link", "app_store_link", "google_play_link", "photo", "is_featured", "order")}),
        (_("Content"), {"fields": ("description", "body", "features")}),
        (_("Details"), {"fields": ("technologies", "role", "year")}),
    )


@admin.register(Job)
class JobAdmin(TabbedTranslationAdmin):
    list_display = ("company", "position", "start_date", "end_date", "is_current", "order")
    list_editable = ("is_current", "order")
    list_filter = ("is_current",)
    search_fields = ("company", "position", "responsibilities")
