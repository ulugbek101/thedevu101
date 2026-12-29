import re
from datetime import date
from importlib import import_module
from pathlib import Path
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.template.loader import get_template
from django.test import SimpleTestCase, TestCase
from django.urls import NoReverseMatch, reverse
from django.utils import translation

from .icons import DEFAULT_TECHNOLOGY_ICON, TECHNOLOGY_ICONS, TEXT_ICONS, add_icons, split_icon, technology_icon
from .management.commands.seed_demo import PROJECT_BODY, PROJECT_FEATURES
from .models import Job

# Места работы на сайте в порядке показа: (компания, должность ru, начало, конец, работает сейчас)
RESUME_JOBS = [
    ("UNITEL LLC", "Ведущий специалист по разработке корпоративных приложений", date(2025, 2, 1), None, True),
    ("NAJOT TA’LIM MARKAZI", "Специалист по обучению", date(2025, 10, 1), date(2026, 6, 30), False),
    ("UBRAINS", "Специалист по обучению", date(2023, 3, 1), date(2026, 6, 30), False),
]

# Имена файлов логотипов без расширения в том же порядке
RESUME_LOGO_STEMS = ["unitel", "najot-talim", "ubrains"]

CHALLENGE_URLS = (
    "/twelve-day-challenge/",
    "/twelve-day-challenge/uz/",
    "/twelve-day-challenge/callback/",
)


class ChallengeRemovedTests(TestCase):
    """Проверяет, что двенадцатидневный челлендж полностью удалён с сайта"""

    def test_challenge_pages_return_404(self):
        """Бывшие страницы челленджа отвечают 404, например /twelve-day-challenge/uz/ -> 404"""
        for url in CHALLENGE_URLS:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)

    def test_sitemap_has_no_challenge(self):
        """В sitemap.xml нет ни одной ссылки на /twelve-day-challenge/"""
        response = self.client.get("/sitemap.xml")
        self.assertNotContains(response, "twelve-day-challenge")

    def test_challenge_url_names_removed(self):
        """Имена маршрутов челленджа больше не резолвятся: reverse(name) -> NoReverseMatch"""
        url_names = ("twelve_day_challenge", "twelve_day_challenge_uz", "challenge_callback")
        for url_name in url_names:
            with self.subTest(url_name=url_name):
                with self.assertRaises(NoReverseMatch):
                    reverse(url_name)


class JobDurationTests(TestCase):
    """Проверяет подсчёт стажа по календарным месяцам включительно, как в hh.ru"""

    def test_finished_job_counts_both_edge_months(self):
        """Март 2024 — декабрь 2024 -> «10 months»"""
        job = Job(start_date=date(2024, 3, 1), end_date=date(2024, 12, 31))
        with translation.override("en"):
            self.assertEqual(job.duration, "10 months")

    def test_single_month_job(self):
        """Декабрь 2024 — декабрь 2024 -> «1 month», а не «Less than a month»"""
        job = Job(start_date=date(2024, 12, 1), end_date=date(2024, 12, 31))
        with translation.override("en"):
            self.assertEqual(job.duration, "1 month")

    def test_current_job_counts_current_month(self):
        """Февраль 2025 — по сей день при сегодняшней дате 27.11.2026 -> «1 year 10 months»"""
        job = Job(start_date=date(2025, 2, 1), is_current=True)
        today = date(2026, 11, 27)
        with mock.patch("app_main.models.timezone.localdate", return_value=today):
            with translation.override("en"):
                self.assertEqual(job.duration, "1 year 10 months")

    def test_future_start_shows_less_than_a_month(self):
        """Начало в будущем (01.12.2026 при сегодня 27.11.2026) -> «Less than a month» без падения"""
        job = Job(start_date=date(2026, 12, 1), is_current=True)
        today = date(2026, 11, 27)
        with mock.patch("app_main.models.timezone.localdate", return_value=today):
            with translation.override("en"):
                self.assertEqual(job.duration, "Less than a month")


class JobPositionTests(TestCase):
    """Проверяет, что должность выводится на странице истории работы"""

    def test_work_history_page_shows_position(self):
        """У работы должность «Backend-разработчик» -> она есть на странице /work/"""
        job = Job(company="Acme", responsibilities="Код", start_date=date(2024, 1, 1))
        job.position = "Backend-разработчик"
        job.save()

        response = self.client.get(reverse("work_history"))

        self.assertContains(response, "Backend-разработчик")


class ResumeWorkHistoryTests(TestCase):
    """Проверяет историю работы, которую записывает миграция из резюме"""

    def test_jobs_match_resume(self):
        """Компании, должности и даты как в резюме, в его порядке и без лишних мест работы"""
        jobs = Job.objects.values_list("company_ru", "position_ru", "start_date", "end_date", "is_current")
        self.assertEqual(list(jobs), RESUME_JOBS)

    def test_company_name_is_same_in_every_language(self):
        """Название компании одинаково на uz/ru/en: «UNITEL LLC» -> «UNITEL LLC» везде"""
        names = list(Job.objects.values_list("company_uz", "company_ru", "company_en"))
        self.assertEqual(len(names), len(RESUME_JOBS))
        for uz_name, ru_name, en_name in names:
            with self.subTest(company=ru_name):
                self.assertEqual(uz_name, ru_name)
                self.assertEqual(en_name, ru_name)

    def test_every_language_is_filled(self):
        """Должность и обязанности есть на uz/ru/en, а пунктов обязанностей столько же, сколько в ru"""
        jobs = list(Job.objects.all())
        self.assertEqual(len(jobs), len(RESUME_JOBS))
        for job in jobs:
            ru_line_count = len(job.responsibilities_ru.splitlines())
            for language in ("uz", "ru", "en"):
                with self.subTest(company=job.company_ru, language=language):
                    responsibilities = getattr(job, f"responsibilities_{language}")
                    self.assertTrue(getattr(job, f"position_{language}"))
                    self.assertEqual(len(responsibilities.splitlines()), ru_line_count)

    def test_logos_match_companies(self):
        """Логотип привязан к своей компании: UNITEL -> unitel"""
        logo_stems = [Path(job.logo.name).stem for job in Job.objects.all()]
        self.assertEqual(logo_stems, RESUME_LOGO_STEMS)

    def test_logo_files_are_shipped(self):
        """Каждый логотип лежит в репозитории: media/job-logos/resume/unitel.webp существует"""
        for job in Job.objects.all():
            with self.subTest(logo=job.logo.name):
                logo_path = Path(settings.MEDIA_ROOT) / job.logo.name
                self.assertTrue(logo_path.is_file())

    def test_russian_page_shows_resume_position(self):
        """На /ru/work/ видны компания и должность из резюме"""
        # LocaleMiddleware оставит ru включённым после запроса: сбрасываем, чтобы не задеть другие тесты
        self.addCleanup(translation.deactivate)
        with translation.override("ru"):
            url = reverse("work_history")
        response = self.client.get(url)
        self.assertContains(response, "UNITEL LLC")
        self.assertContains(response, "Ведущий специалист по разработке корпоративных приложений")

    def test_migration_replaces_existing_jobs(self):
        """Миграция стирает прежнюю историю: старая запись + миграция -> только записи из её списка"""
        loader = MigrationLoader(connection)
        migration_keys = []
        for app_label, migration_name in loader.disk_migrations:
            if app_label == "app_main" and migration_name.endswith("_load_work_history"):
                migration_keys.append((app_label, migration_name))
        self.assertEqual(len(migration_keys), 1, "Не найдена миграция app_main/*_load_work_history")

        migration_key = migration_keys[0]
        historical_apps = loader.project_state(migration_key, at_end=False).apps
        migration_module = import_module(f"app_main.migrations.{migration_key[1]}")
        old_job = Job.objects.create(company="Old company", responsibilities="Old", start_date=date(2020, 1, 1))

        migration_module.load_work_history(historical_apps, None)

        self.assertFalse(Job.objects.filter(pk=old_job.pk).exists())
        self.assertEqual(Job.objects.count(), len(migration_module.WORK_HISTORY))

    def test_removed_job_is_found_by_month(self):
        """День начала могли поправить в админке: HamkorBank с 16.12.2024 тоже убирается, текущий NAJOT TA’LIM остаётся"""
        migration_module = import_module("app_main.migrations.0008_remove_old_jobs")
        Job.objects.create(company="HamkorBank", responsibilities="Old", start_date=date(2024, 12, 16))

        migration_module.remove_old_jobs(apps, None)

        companies = [job.company for job in Job.objects.all()]
        self.assertEqual(companies, [job[0] for job in RESUME_JOBS])


class RobotsTxtTests(TestCase):
    """Проверяет robots.txt: служебные разделы закрыты на всех языках, Yandex получает свою группу"""

    def test_private_sections_are_disallowed_for_every_language(self):
        """/users/ закрыт и без префикса, и под /ru/, /en/; поиск ?q= тоже закрыт"""
        response = self.client.get("/robots.txt")
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        body = response.content.decode()
        for line in ("Disallow: /admin/", "Disallow: /users/", "Disallow: /ru/users/",
                     "Disallow: /en/users/", "Disallow: /comment/", "Disallow: /*?q="):
            with self.subTest(line=line):
                self.assertIn(line, body)
        self.assertNotIn("Disallow: /uz/", body)

    def test_yandex_group_has_clean_param_and_sitemap_is_absolute(self):
        """Группа User-agent: Yandex содержит Clean-param с utm-метками; Sitemap ведёт на SITE_URL"""
        body = self.client.get("/robots.txt").content.decode()
        self.assertIn("User-agent: Yandex", body)
        self.assertIn("Clean-param: utm_source&utm_medium", body)
        self.assertIn(f"Sitemap: {settings.SITE_URL}/sitemap.xml", body)


class HeadMetaTests(TestCase):
    """Проверяет мета-теги в <head>: robots, hreflang, canonical, JSON-LD, RSS"""

    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)
        self.addCleanup(translation.deactivate)

    def test_home_has_default_robots_canonical_and_structured_data(self):
        """Главная индексируется, canonical = SITE_URL/, есть JSON-LD с Person и ссылки на RSS"""
        response = self.client.get("/")
        self.assertContains(response, '<meta name="robots" content="index, follow, max-image-preview:large" />')
        self.assertContains(response, f'<link rel="canonical" href="{settings.SITE_URL}/" />')
        self.assertContains(response, '<script type="application/ld+json">')
        self.assertContains(response, '"@type": "Person"')
        self.assertContains(response, '"@type": "WebSite"')
        self.assertContains(response, 'type="application/rss+xml"')
        self.assertContains(response, f'href="{settings.SITE_URL}/posts/feed/"')

    def test_x_default_points_at_uzbek_url_from_every_language(self):
        """x-default на /ru/posts/ ведёт на /posts/ (язык по умолчанию), а не на /ru/posts/"""
        self.addCleanup(translation.deactivate)
        for url in ("/posts/", "/ru/posts/", "/en/posts/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response,
                    f'<link rel="alternate" hreflang="x-default" href="{settings.SITE_URL}/posts/" />',
                )
                self.assertContains(
                    response,
                    f'<link rel="alternate" hreflang="ru" href="{settings.SITE_URL}/ru/posts/" />',
                )

    def test_auth_pages_are_not_indexed(self):
        """Вход, регистрация и сброс пароля отдают noindex, nofollow"""
        for url in ("/users/login/", "/users/register/", "/users/password-reset/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, '<meta name="robots" content="noindex, nofollow" />')

    def test_verification_tags_render_only_when_configured(self):
        """GOOGLE_SITE_VERIFICATION="abc" -> тег google-site-verification есть, пусто -> нет"""
        response = self.client.get("/")
        self.assertNotContains(response, "google-site-verification")
        self.assertNotContains(response, "yandex-verification")
        with self.settings(GOOGLE_SITE_VERIFICATION="google-abc", YANDEX_VERIFICATION="yandex-xyz"):
            response = self.client.get("/")
        self.assertContains(response, '<meta name="google-site-verification" content="google-abc" />')
        self.assertContains(response, '<meta name="yandex-verification" content="yandex-xyz" />')


class AnalyticsTests(TestCase):
    """Проверяет счётчики: Google Analytics и Яндекс Метрика выводятся только с заданным id"""

    def test_no_counters_without_ids(self):
        """Пустые GA_MEASUREMENT_ID и YANDEX_METRIKA_ID -> в HTML нет gtag и mc.yandex.ru"""
        response = self.client.get("/")
        self.assertNotContains(response, "googletagmanager.com")
        self.assertNotContains(response, "mc.yandex.ru")

    def test_google_analytics_snippet(self):
        """GA_MEASUREMENT_ID="G-TEST123" -> подключён gtag.js и вызван gtag('config', 'G-TEST123')"""
        with self.settings(GA_MEASUREMENT_ID="G-TEST123"):
            response = self.client.get("/")
        self.assertContains(response, "https://www.googletagmanager.com/gtag/js?id=G-TEST123")
        self.assertContains(response, "gtag('config', 'G-TEST123')")

    def test_yandex_metrika_snippet(self):
        """YANDEX_METRIKA_ID="12345678" -> подключён tag.js, вызван ym(12345678, 'init') и есть noscript"""
        with self.settings(YANDEX_METRIKA_ID="12345678"):
            response = self.client.get("/")
        self.assertContains(response, "https://mc.yandex.ru/metrika/tag.js?id=12345678")
        self.assertContains(response, "ym(12345678, 'init'")
        self.assertContains(response, '<noscript><div><img src="https://mc.yandex.ru/watch/12345678"')


def demo_project(title="AZIYA PROM TORG", **extra):
    """Проект с обложкой (путь к файлу, без записи на диск) и двумя скриншотами

    Пример: demo_project("HITIUM", year=2025) -> /projects/hitium/ с галереей из 2 картинок
    """
    from .models import Project, ProjectImage

    fields = dict(
        link="https://example.com", description_uz="Qisqa tavsif", description_ru="Краткое описание",
        description_en="Short summary", body_en="First paragraph.\n\nSecond paragraph.", features_en="Catalog\nChat",
        technologies="Django, PostgreSQL, Tailwind", role_en="Back-end and front-end", year=2025,
    )
    fields.update(extra)
    project = Project(title=title, **fields)
    project.photo.name = "project-photos/cover.jpg"
    project.save()
    for n in range(2):
        shot = ProjectImage(project=project, caption_en=f"Screen {n}", order=n)
        shot.image.name = f"project-screens/shot-{n}.jpg"
        shot.save()
    return project


class ProjectPageTests(TestCase):
    """Проверяет страницу проекта: адрес, языки, SEO-теги, JSON-LD, sitemap"""

    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)
        self.addCleanup(translation.deactivate)

    def test_slug_is_built_from_title(self):
        """Пустой slug берётся из названия; у проекта без латиницы — из id"""
        project = demo_project()
        self.assertEqual(project.slug, "aziya-prom-torg")
        self.assertEqual(project.get_absolute_url(), "/projects/aziya-prom-torg/")
        cyrillic = demo_project("Проект")
        self.assertTrue(cyrillic.slug.startswith("project-"))

    def test_list_links_to_detail_page(self):
        """Карточка в списке ведёт на страницу проекта картинкой и заголовком, технологии — чипами"""
        project = demo_project()
        body = self.client.get(reverse("portfolio")).content.decode()
        self.assertEqual(body.count(f'href="{project.get_absolute_url()}"'), 3)
        self.assertIn("Django", body)

    def test_detail_page_in_every_language(self):
        """/projects/<slug>/ открывается на uz, /ru/ и /en/ с переводом описания"""
        demo_project()
        for prefix, expected in (("", "Qisqa tavsif"), ("/ru", "Краткое описание"), ("/en", "Short summary")):
            with self.subTest(prefix=prefix):
                response = self.client.get(f"{prefix}/projects/aziya-prom-torg/")
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected, response.content.decode())
        self.assertEqual(self.client.get("/projects/missing/").status_code, 404)

    def test_detail_page_shows_details_and_gallery(self):
        """На странице: абзацы «что сделано», список возможностей, технологии, год, роль, скриншоты"""
        body = self.client.get("/en/projects/aziya-prom-torg/").content.decode() if demo_project() else ""
        for text in ("<p>First paragraph.</p>", "Catalog", "Chat", "PostgreSQL", "2025", "Back-end and front-end",
                     "/media/project-screens/shot-0.jpg", "Screen 1", 'href="https://example.com"'):
            self.assertIn(text, body)

    def test_detail_page_seo_tags(self):
        """canonical и hreflang на все языки, og:image — обложка на SITE_URL, JSON-LD с CreativeWork и крошками"""
        project = demo_project()
        body = self.client.get("/ru/projects/aziya-prom-torg/").content.decode()
        site = settings.SITE_URL
        self.assertIn(f'<link rel="canonical" href="{site}/ru/projects/aziya-prom-torg/" />', body)
        self.assertIn(f'hreflang="uz" href="{site}/projects/aziya-prom-torg/"', body)
        self.assertIn(f'hreflang="en" href="{site}/en/projects/aziya-prom-torg/"', body)
        self.assertIn(f'hreflang="x-default" href="{site}/projects/aziya-prom-torg/"', body)
        self.assertIn(f'<meta property="og:image" content="{site}/media/project-photos/cover.jpg" />', body)
        self.assertIn('<meta property="og:title" content="AZIYA PROM TORG — Проекты — Ulugbek Umaraliyev" />', body)
        self.assertIn('<meta name="description" content="Краткое описание" />', body)
        self.assertIn('"@type": "CreativeWork"', body)
        self.assertIn('"keywords": ["Django", "PostgreSQL", "Tailwind"]', body)
        self.assertIn(f'"image": ["{site}/media/project-photos/cover.jpg", "{site}/media/project-screens/shot-0.jpg"', body)
        self.assertIn('"@type": "BreadcrumbList"', body)
        self.assertIn('"name": "Проекты"', body)
        self.assertIn(f'"item": "{site}/ru/projects/aziya-prom-torg/"', body)
        self.assertIn('"dateCreated": "2025"', body)
        self.assertIn('"url": "https://example.com"', body)
        self.assertEqual(project.get_absolute_url(), "/ru/projects/aziya-prom-torg/")

    def test_sitemap_lists_projects_with_cover(self):
        """В sitemap страница проекта на трёх языках с обложкой как image:loc, у /projects/ есть lastmod"""
        demo_project()
        body = self.client.get("/sitemap.xml").content.decode()
        site = settings.SITE_URL
        self.assertIn(f"<loc>{site}/projects/aziya-prom-torg/</loc>", body)
        self.assertIn(f"<loc>{site}/ru/projects/aziya-prom-torg/</loc>", body)
        self.assertIn(f'hreflang="x-default" href="{site}/projects/aziya-prom-torg/"', body)
        self.assertIn(f"<image:loc>{site}/media/project-photos/cover.jpg</image:loc>", body)
        self.assertIn("<image:title>AZIYA PROM TORG</image:title>", body)
        self.assertRegex(body, rf"<loc>{site}/projects/</loc>\s*<lastmod>")

    def test_detail_query_count_is_constant(self):
        """Страница проекта: проект + галерея = 2 запроса при любом числе скриншотов"""
        demo_project()
        with self.assertNumQueries(2):
            self.client.get("/projects/aziya-prom-torg/")


class ProjectStoreLinkTests(TestCase):
    """Проверяет кнопки App Store и Google Play на странице проекта"""

    def test_store_badges_and_jsonld(self):
        """Обе ссылки заданы -> две кнопки и обе ссылки в sameAs; без ссылок кнопок нет"""
        from .models import Project

        project = Project.objects.create(
            title="Mobile app", description="An app",
            app_store_link="https://apps.apple.com/app/id1", google_play_link="https://play.google.com/store/apps/details?id=x",
        )
        project.photo.name = "project-photos/x.jpg"
        project.save()

        response = self.client.get(project.get_absolute_url())

        self.assertContains(response, 'href="https://apps.apple.com/app/id1"', count=1)
        self.assertContains(response, 'href="https://play.google.com/store/apps/details?id=x"', count=1)
        self.assertContains(response, "#i-apple")
        self.assertContains(response, '"sameAs": ["https://apps.apple.com/app/id1", "https://play.google.com/store/apps/details?id=x"]')

        project.app_store_link = project.google_play_link = ""
        project.save()
        self.assertNotContains(self.client.get(project.get_absolute_url()), "btn-store")


class SplitIconTests(SimpleTestCase):
    """Проверяет разбор отметки с иконкой в начале строки"""

    def test_mark_becomes_icon(self):
        """«[chart] Аналитика» -> иконка chart и текст без скобок"""
        self.assertEqual(split_icon("[chart] Аналитика"), ("chart", "Аналитика"))

    def test_text_without_mark_stays(self):
        """«Аналитика» -> иконки нет, текст прежний"""
        self.assertEqual(split_icon("Аналитика"), ("", "Аналитика"))

    def test_unknown_name_stays_in_text(self):
        """«[chrat] Аналитика» -> опечатка остаётся на виду, иконки нет"""
        self.assertEqual(split_icon("[chrat] Аналитика"), ("", "[chrat] Аналитика"))

    def test_mark_works_only_at_the_beginning(self):
        """«Отчёты [chart]» -> обычный текст"""
        self.assertEqual(split_icon("Отчёты [chart]"), ("", "Отчёты [chart]"))


class TechnologyIconTests(SimpleTestCase):
    """Проверяет выбор логотипа по названию технологии"""

    def test_version_and_note_are_ignored(self):
        """«Python 3.12» -> python, «Liquid Glass (iOS 26)» -> apple, «Docker» -> docker"""
        self.assertEqual(technology_icon("Python 3.12"), "python")
        self.assertEqual(technology_icon("Liquid Glass (iOS 26)"), "apple")
        self.assertEqual(technology_icon("Docker"), "docker")

    def test_unknown_technology_gets_common_icon(self):
        """«Fortran 90» -> code"""
        self.assertEqual(technology_icon("Fortran 90"), "code")


class IconSpriteTests(SimpleTestCase):
    """Проверяет, что у каждого имени иконки есть рисунок"""

    def read_ids(self):
        """Имена рисунков из обоих наборов: <symbol id="i-chart"> -> ["chart", ...]"""
        ids = []
        for name in ("components/_icons.html", "components/_project_icons.html"):
            source = Path(get_template(name).origin.name).read_text(encoding="utf-8")
            ids.extend(re.findall(r'<symbol id="i-([a-z0-9-]+)"', source))
        return ids

    def test_every_icon_is_drawn(self):
        """Имена для текстов и технологий есть в наборах, например chart -> i-chart"""
        used = {*TEXT_ICONS, *TECHNOLOGY_ICONS.values(), DEFAULT_TECHNOLOGY_ICON}
        self.assertEqual(used - set(self.read_ids()), set())

    def test_icons_do_not_repeat(self):
        """Оба набора стоят на одной странице, поэтому одинаковых id в них нет"""
        ids = self.read_ids()
        self.assertEqual(len(ids), len(set(ids)))


class ProjectIconTests(TestCase):
    """Проверяет иконки на странице проекта: возможности, абзацы и технологии"""

    def setUp(self):
        translation.activate(settings.LANGUAGE_CODE)
        self.addCleanup(translation.deactivate)

    def open_page(self, **fields):
        """HTML английской страницы проекта, например open_page(features_en="[chart] Analytics")"""
        demo_project(**fields)
        return self.client.get("/en/projects/aziya-prom-torg/").content.decode()

    def test_feature_shows_its_icon(self):
        """«[chart] Analytics» -> рисунок chart и текст без скобок"""
        body = self.open_page(features_en="[chart] Analytics\nChat")
        self.assertIn('<use href="#i-chart"/></svg><span>Analytics</span>', body)
        self.assertNotIn("[chart]", body)

    def test_feature_without_mark_keeps_the_check(self):
        """«Chat» -> прежняя галочка"""
        body = self.open_page(features_en="[chart] Analytics\nChat")
        self.assertIn('<use href="#i-check"/></svg><span>Chat</span>', body)

    def test_paragraph_shows_its_icon(self):
        """Абзац «[lock] Sign-in» -> рисунок lock, строки одного абзаца не распадаются"""
        body = self.open_page(body_en="[lock] Sign-in\r\nand Face ID.\r\n\r\nThe second paragraph.")
        self.assertInHTML('<span class="story-icon"><svg class="ic"><use href="#i-lock"/></svg></span>', body)
        self.assertIn("<p>Sign-in<br>and Face ID.</p>", body)

    def test_paragraph_without_mark_has_no_icon(self):
        """Обычный абзац -> просто текст, без пустой плитки"""
        body = self.open_page(body_en="The first.\n\nThe second.")
        self.assertIn("<p>The first.</p>", body)
        self.assertIn("<p>The second.</p>", body)
        self.assertNotIn("story-icon", body)

    def test_technologies_have_their_own_block(self):
        """«Django 5.1, Fortran» -> блок с логотипом и названием, список в карточке остаётся"""
        body = self.open_page(technologies="Django 5.1, Fortran")
        self.assertInHTML('<h2 class="mb-5 font-serif text-2xl font-semibold">Technologies</h2>', body)
        self.assertInHTML('<li class="tech-card"><svg class="ic"><use href="#i-django"/></svg>Django 5.1</li>', body)
        self.assertInHTML('<li class="tech-card"><svg class="ic"><use href="#i-code"/></svg>Fortran</li>', body)
        self.assertIn('<span class="tag-chip">Django 5.1</span>', body)

    def test_project_without_technologies_has_no_block(self):
        """Технологии не указаны -> ни блока, ни заголовка"""
        self.assertNotIn("tech-card", self.open_page(technologies=""))

    def test_project_icons_are_only_on_project_pages(self):
        """Рисунки для проектов есть на странице проекта, а на главной их нет"""
        self.assertIn('<symbol id="i-chart"', self.open_page())
        self.assertNotContains(self.client.get("/"), '<symbol id="i-chart"')


class ProjectAdminIconTests(TestCase):
    """Проверяет отметки с иконками при правке проекта в админке"""

    def test_unknown_icon_is_refused(self):
        """«[chrat] Отчёты» в русских возможностях -> ошибка у этого поля, в ней есть имя chrat"""
        project = demo_project()
        project.features_ru = "[chart] Аналитика\n[chrat] Отчёты"
        with self.assertRaises(ValidationError) as caught:
            project.full_clean()
        self.assertIn("chrat", caught.exception.message_dict["features_ru"][0])

    def test_icons_of_paragraphs_are_checked_too(self):
        """«[lok] Вход» во втором абзаце рассказа -> ошибка у поля body_en"""
        project = demo_project()
        project.body_en = "[lock] Sign-in.\r\n\r\n[lok] Face ID."
        with self.assertRaises(ValidationError) as caught:
            project.full_clean()
        self.assertIn("lok", caught.exception.message_dict["body_en"][0])

    def test_known_icons_are_accepted(self):
        """Верные отметки и скобки внутри текста -> проект сохраняется"""
        project = demo_project()
        project.features_ru = "[chart] Аналитика\nЭкспорт [Excel]"
        project.full_clean()

    def test_form_shows_icons_with_names(self):
        """Над полями проекта в админке каждая иконка с её именем, например рисунок и «chart»"""
        admin = get_user_model().objects.create_superuser("admin", "admin@example.com", "pass")
        self.client.force_login(admin)
        body = self.client.get(reverse("admin:app_main_project_add")).content.decode()
        for name in TEXT_ICONS:
            with self.subTest(icon=name):
                self.assertInHTML(f'<li><svg><use href="#i-{name}"/></svg>{name}</li>', body)
                self.assertIn(f'<symbol id="i-{name}"', body)


class HomeNumbersTests(TestCase):
    """Проверяет цифры об опыте и проектах на главной"""

    def test_experience_and_projects_in_every_language(self):
        """На uz, ru и en опыт «3+» и проектов «30+», прежних «5+» и «40+» нет нигде"""
        self.addCleanup(translation.deactivate)
        for url, experience in (("/", "3+ yil"), ("/ru/", "3+ года"), ("/en/", "3+ years")):
            with self.subTest(url=url):
                body = self.client.get(url).content.decode()
                self.assertIn(experience, body)
                self.assertIn("</svg>3+</div>", body)
                self.assertIn("</svg>30+</div>", body)
                for old_number in ("5+", "40+", "более 5"):
                    self.assertNotIn(old_number, body)


class DemoProjectTextsTests(SimpleTestCase):
    """Проверяет тексты демо-проектов: по ним видно, как выглядят иконки"""

    def test_every_text_has_its_icon(self):
        """У абзацев и возможностей на каждом языке свои иконки, например у «Три языка» это language"""
        for language in PROJECT_BODY:
            texts = PROJECT_BODY[language].split("\n\n") + PROJECT_FEATURES[language].splitlines()
            icons = [item["icon"] for item in add_icons(texts)]
            with self.subTest(language=language):
                self.assertEqual(icons, ["business", "tools", "dashboard", "language", "palette"])


class CompiledStylesTests(SimpleTestCase):
    """Проверяет, что классы из шаблонов есть в собранном app.css"""

    TEMPLATE_FOLDERS = ("templates", "app_main/templates/app_main", "app_users/templates", "content/templates")

    @staticmethod
    def special_classes(template):
        """Классы с прозрачностью и своими значениями: class="flex bg-paper/80 w-[90%]" -> ["bg-paper/80", "w-[90%]"]"""
        attributes = re.findall(r'class="([^"]*)"', template)
        names = re.sub(r"{%.*?%}|{{.*?}}", " ", " ".join(attributes)).split()
        return [name for name in names if "/" in name or "[" in name]

    @staticmethod
    def css_name(class_name):
        r"""Имя класса в стилях: bg-paper/80 -> bg-paper\/80"""
        return re.sub(r"([^\w-])", r"\\\1", class_name).replace("\\,", "\\2c ")

    def test_special_classes_are_compiled(self):
        """Класс без правила в стилях молча не работает: для bg-paper/80 в app.css должно быть правило"""
        styles = (settings.BASE_DIR / "assets/css/app.css").read_text(encoding="utf-8")
        for folder in self.TEMPLATE_FOLDERS:
            for path in (settings.BASE_DIR / folder).rglob("*.html"):
                for class_name in self.special_classes(path.read_text(encoding="utf-8")):
                    with self.subTest(template=path.name, class_name=class_name):
                        self.assertIn(self.css_name(class_name), styles)


class SmallScreenTests(TestCase):
    """Проверяет, что главная и шапка рассчитаны на узкие экраны"""

    def test_home_heading_shrinks_on_phones(self):
        """Размер заголовка главной зависит от ширины экрана: в 48 точек слово «промышленного» шире телефона"""
        body = self.client.get("/ru/").content.decode()
        heading = body[body.index("<h1"):body.index("</h1>")]
        self.assertIn("text-[clamp(2rem,10vw,3rem)]", heading)

    def test_tablet_gets_menu_button(self):
        """Полное меню в шапке появляется с 1024 точек, на планшете вместо него кнопка: "lg:flex", а не "md:flex" """
        body = self.client.get("/").content.decode()
        header = body[body.index("<header"):body.index("</header>")]
        self.assertNotIn("md:", header)
        self.assertEqual(header.count("lg:hidden"), 2)
        self.assertEqual(header.count("lg:flex"), 1)
