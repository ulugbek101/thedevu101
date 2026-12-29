"""Убирает из истории работы три места, которые владелец больше не показывает на сайте"""

from datetime import date

from django.db import migrations

# Компания и начало работы: у NAJOT TA’LIM есть и другая запись, она остаётся
REMOVED_JOBS = (
    ("HamkorBank", date(2024, 12, 1)),
    ("NAJOT TA’LIM MARKAZI", date(2024, 3, 1)),
    ("Moondiggy Dijital Ajans", date(2022, 8, 1)),
)


def remove_old_jobs(apps, schema_editor):
    """Удаляет записи из REMOVED_JOBS: было 6 мест работы -> осталось 3"""
    Job = apps.get_model("app_main", "Job")
    for company, start_date in REMOVED_JOBS:
        Job.objects.filter(company=company, start_date=start_date).delete()


class Migration(migrations.Migration):
    """Одноразовое удаление, откат ничего не восстанавливает"""

    dependencies = [
        ("app_main", "0007_project_text_icons"),
    ]

    operations = [
        migrations.RunPython(remove_old_jobs, migrations.RunPython.noop),
    ]
