from django.db import migrations, models


def fill_names(apps, schema_editor):
    """Existing reviews get the author's account name so the cards keep a name."""
    Review = apps.get_model("app_users", "Review")
    for review in Review.objects.select_related("user"):
        user = review.user
        full = f"{user.first_name} {user.last_name}".strip()
        review.full_name = full or user.username
        review.save(update_fields=["full_name"])


class Migration(migrations.Migration):

    dependencies = [
        ("app_users", "0002_alter_review_options_review_order"),
    ]

    operations = [
        migrations.AddField(
            model_name="review",
            name="full_name",
            field=models.CharField(default="", max_length=120, verbose_name="full name"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="review",
            name="phone",
            field=models.CharField(blank=True, help_text="International format, e.g. +998 90 123 45 67. Never shown publicly.", max_length=32, verbose_name="phone number"),
        ),
        migrations.RunPython(fill_names, migrations.RunPython.noop),
        migrations.RemoveField(model_name="review", name="address"),
        migrations.RemoveField(model_name="review", name="country_flag"),
        migrations.RemoveField(model_name="review", name="profile_photo"),
    ]
