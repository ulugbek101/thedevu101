from modeltranslation.translator import TranslationOptions, register

from .models import Job, Project, ProjectImage


@register(Project)
class ProjectTranslationOptions(TranslationOptions):
    fields = ("title", "description", "body", "features", "role")


@register(ProjectImage)
class ProjectImageTranslationOptions(TranslationOptions):
    fields = ("caption",)


@register(Job)
class JobTranslationOptions(TranslationOptions):
    fields = ("company", "position", "responsibilities")
