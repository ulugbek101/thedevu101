"""Убирает из истории работы три места, которые владелец больше не показывает на сайте"""

from django.db import migrations

# Компания, год и месяц начала: у NAJOT TA’LIM есть и другая запись, она остаётся
REMOVED_JOBS = (
    ("HamkorBank", 2024, 12),
    ("NAJOT TA’LIM MARKAZI", 2024, 3),
    ("Moondiggy Dijital Ajans", 2022, 8),
)


def remove_old_jobs(apps, schema_editor):
    """Удаляет записи из REMOVED_JOBS: было 6 мест работы -> осталось 3"""
    Job = apps.get_model("app_main", "Job")
    for company, year, month in REMOVED_JOBS:
        Job.objects.filter(company=company, start_date__year=year, start_date__month=month).delete()


class Migration(migrations.Migration):
    """Одноразовое удаление, откат ничего не восстанавливает"""

    dependencies = [
        ("app_main", "0007_project_text_icons"),
    ]

    operations = [
        migrations.RunPython(remove_old_jobs, migrations.RunPython.noop),
    ]
