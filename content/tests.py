from datetime import timedelta
from unittest import skipUnless

from django.conf import settings
from django.core.paginator import Paginator
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone, translation

from .models import News, Post, Tag

ENTRY_MODELS = (Post, News)
LIST_URL_NAMES = {Post: "content:post_list", News: "content:news_list"}


def create_entry(model, title, days_ago, **extra_fields):
    """Создаёт опубликованную запись с датой публикации days_ago дней назад

    Пример: create_entry(Post, "Django tips", days_ago=2) -> Post, опубликованный позавчера
    """
    fields = {
        "title": title,
        "body": "<p>Text</p>",
        "poster": "post-posters/test.jpg",
        "is_published": True,
        "published_at": timezone.now() - timedelta(days=days_ago),
    }
    fields.update(extra_fields)
    return model.objects.create(**fields)


def listed_titles(response):
    """Заголовки записей на текущей странице списка

    Пример: ответ /posts/ -> ["Entry 1", "Entry 2", "Entry 3", "Entry 4", "Entry 5"]
    """
    titles = []
    for entry in response.context["entries"]:
        titles.append(entry.title)
    return titles


def published_listing(model):
    """Запрос первой страницы списка: опубликованные, сначала новые, 5 штук

    Пример: published_listing(Post) -> WHERE is_published ORDER BY published_at DESC, created DESC LIMIT 5
    """
    return model.objects.filter(is_published=True).order_by("-published_at", "-created")[:5]


class EntryListingIndexTests(TestCase):
    """Проверяет индекс под список постов и новостей «сначала новые»"""

    def test_published_listing_index_exists(self):
        """content_post и content_news: индекс <таблица>_published_idx по (published_at, created)"""
        for model in ENTRY_MODELS:
            table_name = model._meta.db_table
            index_name = f"{table_name}_published_idx"
            with self.subTest(table=table_name):
                with connection.cursor() as cursor:
                    constraints = connection.introspection.get_constraints(cursor, table_name)
                self.assertIn(index_name, constraints)
                self.assertEqual(constraints[index_name]["columns"], ["published_at", "created"])

    @skipUnless(connection.vendor == "sqlite", "План запроса проверяется на SQLite, на котором идут тесты")
    def test_listing_query_uses_index_without_sorting(self):
        """План первой страницы: чтение из индекса, без временного B-дерева для сортировки"""
        for model in ENTRY_MODELS:
            with self.subTest(model=model.__name__):
                plan = published_listing(model).explain()
                self.assertIn(f"{model._meta.db_table}_published_idx", plan)
                self.assertNotIn("TEMP B-TREE", plan)


class DefaultLanguageTestCase(TestCase):
    """База для тестов страниц: каждый тест идёт на языке по умолчанию (uz)

    Пример: прошлый тест открыл /ru/... и LocaleMiddleware оставил ru -> здесь всё равно uz и ссылки /posts/
    """

    def setUp(self):
        """Включает язык по умолчанию на время теста и сбрасывает его после"""
        translation.activate(settings.LANGUAGE_CODE)
        self.addCleanup(translation.deactivate)


class EntryListPaginationTests(DefaultLanguageTestCase):
    """Проверяет пагинацию списков постов и новостей: по 5 штук, сначала новые"""

    def test_first_page_shows_five_latest_published(self):
        """7 записей и свежий черновик -> на 1-й странице 5 самых новых опубликованных"""
        for model, url_name in LIST_URL_NAMES.items():
            with self.subTest(model=model.__name__):
                for number in range(1, 8):
                    create_entry(model, f"Entry {number}", days_ago=number)
                create_entry(model, "Draft", days_ago=0, is_published=False)

                response = self.client.get(reverse(url_name))

                expected = ["Entry 1", "Entry 2", "Entry 3", "Entry 4", "Entry 5"]
                self.assertEqual(listed_titles(response), expected)

    def test_second_page_shows_the_rest(self):
        """7 записей -> на 2-й странице 6-я и 7-я"""
        for number in range(1, 8):
            create_entry(Post, f"Entry {number}", days_ago=number)

        response = self.client.get(reverse("content:post_list"), {"page": 2})

        self.assertEqual(listed_titles(response), ["Entry 6", "Entry 7"])

    def test_page_numbers_are_elided_around_current_page(self):
        """13 страниц: на 8-й «1 … 7 8 9 … 13», на 3-й «1 2 3 4 … 13»"""
        for number in range(1, 66):
            create_entry(Post, f"Entry {number}", days_ago=number)
        ellipsis = Paginator.ELLIPSIS
        expected_by_page = {
            8: [1, ellipsis, 7, 8, 9, ellipsis, 13],
            3: [1, 2, 3, 4, ellipsis, 13],
        }
        for page_number, expected in expected_by_page.items():
            with self.subTest(page=page_number):
                response = self.client.get(reverse("content:post_list"), {"page": page_number})
                self.assertEqual(response.context.get("page_numbers"), expected)
                self.assertContains(response, 'aria-current="page"')


class EntryListSearchTests(DefaultLanguageTestCase):
    """Проверяет поиск по спискам и его работу вместе с пагинацией и тегами"""

    def test_search_matches_title_and_excerpt_in_any_language(self):
        """«боту» находит запись по русскому заголовку, «caching» — по английскому описанию"""
        create_entry(Post, "Telegram bot qo'llanma", days_ago=1, title_ru="Гайд по телеграм-боту")
        create_entry(Post, "Kesh haqida", days_ago=2, excerpt_en="All about caching")
        create_entry(Post, "Boshqa mavzu", days_ago=3)
        expected_by_query = {
            "боту": ["Telegram bot qo'llanma"],
            "caching": ["Kesh haqida"],
        }
        for query, expected in expected_by_query.items():
            with self.subTest(query=query):
                response = self.client.get(reverse("content:post_list"), {"q": query})
                self.assertEqual(listed_titles(response), expected)

    def test_page_links_keep_encoded_search_query(self):
        """Поиск «c++ & go» на 2 страницы: ссылка на 2-ю страницу несёт q=c%2B%2B+%26+go"""
        for number in range(1, 8):
            create_entry(Post, f"c++ & go {number}", days_ago=number)

        response = self.client.get(reverse("content:post_list"), {"q": "c++ & go"})

        self.assertContains(response, 'href="?q=c%2B%2B+%26+go&amp;page=2"')

    def test_tag_links_keep_search_query(self):
        """При поиске «django» ссылка на тег python сохраняет поиск: ?q=django&tag=python"""
        Tag.objects.create(name="Python", slug="python")
        create_entry(Post, "Django tips", days_ago=1)

        response = self.client.get(reverse("content:post_list"), {"q": "django"})

        self.assertContains(response, 'href="?q=django&amp;tag=python"')

    def test_search_form_keeps_active_tag(self):
        """На странице тега python форма поиска передаёт tag скрытым полем"""
        tag = Tag.objects.create(name="Python", slug="python")
        entry = create_entry(Post, "Django tips", days_ago=1)
        entry.tags.add(tag)

        response = self.client.get(reverse("content:post_list"), {"tag": "python"})

        self.assertContains(response, '<input type="hidden" name="tag" value="python"')

    def test_search_results_are_not_indexed(self):
        """Страница поиска закрыта от индексации (noindex, follow), обычный список открыт"""
        create_entry(Post, "Django tips", days_ago=1)

        search_response = self.client.get(reverse("content:post_list"), {"q": "django"})
        list_response = self.client.get(reverse("content:post_list"))

        self.assertContains(search_response, '<meta name="robots" content="noindex, follow"')
        self.assertNotContains(list_response, "noindex")
        self.assertContains(list_response, '<meta name="robots" content="index, follow, max-image-preview:large"')


class EntrySlugTests(DefaultLanguageTestCase):
    """Проверяет, что у записи всегда есть slug и ссылка на неё строится"""

    def test_slug_is_readable_or_falls_back_to_id(self):
        """«Django tips» -> "django-tips", «Привет, мир» -> первые 8 символов id, список открывается без 500"""
        latin_post = create_entry(Post, "Django tips", days_ago=1)
        cyrillic_post = create_entry(Post, "Привет, мир", days_ago=2)
        expected_slugs = [
            (latin_post, "django-tips"),
            (cyrillic_post, str(cyrillic_post.id)[:8]),
        ]
        for post, expected_slug in expected_slugs:
            with self.subTest(title=post.title):
                self.assertEqual(post.slug, expected_slug)
                self.assertEqual(post.get_absolute_url(), f"/posts/{expected_slug}/")

        # Падение view приходит ответом 500, как у посетителя, а не исключением в тесте
        self.client.raise_request_exception = False
        response = self.client.get(reverse("content:post_list"))

        self.assertEqual(response.status_code, 200)


class SitemapTests(DefaultLanguageTestCase):
    """Проверяет sitemap.xml: канонический домен, все языки, статические страницы, картинки"""

    def test_urls_use_site_url_not_request_host(self):
        """Ссылки начинаются с https://thedevu101.uz, а не с http://testserver"""
        create_entry(Post, "Django tips", days_ago=1)
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertNotIn("testserver", body)
        self.assertIn(f"<loc>{settings.SITE_URL}/</loc>", body)
        self.assertIn(f"<loc>{settings.SITE_URL}/posts/django-tips/</loc>", body)
        self.assertIn(f"<loc>{settings.SITE_URL}/ru/posts/django-tips/</loc>", body)

    def test_static_pages_and_x_default(self):
        """В sitemap есть /work/ и /projects/, у адресов hreflang x-default на uz-версию"""
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(f"<loc>{settings.SITE_URL}/work/</loc>", body)
        self.assertIn(f"<loc>{settings.SITE_URL}/projects/</loc>", body)
        self.assertIn(f'hreflang="x-default" href="{settings.SITE_URL}/work/"', body)
        self.assertIn(f'hreflang="en" href="{settings.SITE_URL}/en/work/"', body)

    def test_entry_posters_are_listed_as_images(self):
        """У записи с постером есть <image:loc> на файл постера; черновики в sitemap не попадают"""
        create_entry(News, "Launch", days_ago=1, poster="news-posters/launch.jpg")
        create_entry(News, "Draft", days_ago=0, is_published=False)
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(f"<image:loc>{settings.SITE_URL}/media/news-posters/launch.jpg</image:loc>", body)
        self.assertIn("<image:title>Launch</image:title>", body)
        self.assertNotIn("/news/draft/", body)


class FeedTests(DefaultLanguageTestCase):
    """Проверяет RSS-ленты постов и новостей"""

    def test_post_feed_lists_published_entries(self):
        """/posts/feed/ -> RSS 2.0 с опубликованным постом, без черновика, с постером как enclosure"""
        create_entry(Post, "Django tips", days_ago=1, excerpt="Short summary")
        create_entry(Post, "Draft", days_ago=0, is_published=False)
        response = self.client.get(reverse("content:post_feed"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("application/rss+xml", response["Content-Type"])
        body = response.content.decode()
        self.assertIn("<title>Django tips</title>", body)
        self.assertIn("<description>Short summary</description>", body)
        self.assertIn(f'url="{settings.SITE_URL}/media/post-posters/test.jpg"', body)
        self.assertIn('<enclosure', body)
        self.assertNotIn("Draft", body)

    def test_feed_url_is_not_shadowed_by_entry_slug(self):
        """/news/feed/ — лента, а не 404 «запись с slug=feed»"""
        response = self.client.get("/news/feed/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("<rss", response.content.decode())


class EntryStructuredDataTests(DefaultLanguageTestCase):
    """Проверяет JSON-LD и Open Graph на странице записи"""

    def test_post_detail_has_blogposting_and_breadcrumbs(self):
        """Пост -> BlogPosting с datePublished, картинкой по SITE_URL и BreadcrumbList Home > Posts > Title"""
        tag = Tag.objects.create(name="python")
        post = create_entry(Post, "Django tips", days_ago=1, meta_description="Tips for Django")
        post.tags.add(tag)
        response = self.client.get(post.get_absolute_url())
        body = response.content.decode()
        self.assertIn('"@type": "BlogPosting"', body)
        self.assertIn('"headline": "Django tips"', body)
        self.assertIn('"description": "Tips for Django"', body)
        self.assertIn(f'"image": ["{settings.SITE_URL}/media/post-posters/test.jpg"]', body)
        self.assertIn('"keywords": ["python"]', body)
        self.assertIn('"@type": "BreadcrumbList"', body)
        self.assertIn('"position": 3, "name": "Django tips"', body)
        self.assertIn('<meta property="og:type" content="article" />', body)
        self.assertIn('<meta property="article:tag" content="python" />', body)
        self.assertIn('<meta property="article:published_time" content="', body)
        self.assertIn(f'<meta property="og:image" content="{settings.SITE_URL}/media/post-posters/test.jpg" />', body)

    def test_news_detail_is_news_article(self):
        """Новость -> NewsArticle"""
        news = create_entry(News, "Launch", days_ago=1)
        body = self.client.get(news.get_absolute_url()).content.decode()
        self.assertIn('"@type": "NewsArticle"', body)
        self.assertNotIn('"@type": "BlogPosting"', body)


def demo_entries(model, count):
    """count опубликованных записей, у каждой по два тега

    Пример: demo_entries(Post, 6) -> 6 постов с тегами, самый свежий — "Entry 1"
    """
    tags = [Tag.objects.create(name=f"tag-{n}") for n in range(2)]
    entries = []
    for n in range(1, count + 1):
        entry = create_entry(model, f"Entry {n}", days_ago=n, excerpt="Summary")
        entry.tags.set(tags)
        entries.append(entry)
    return entries


class QueryCountTests(DefaultLanguageTestCase):
    """Проверяет, что число SQL-запросов не растёт с числом записей (нет N+1)

    Числа — те, что показывает панель SQL django-debug-toolbar при DEBUG=1.
    """

    def test_home_page_query_count_is_constant(self):
        """Главная: последние посты, их теги одним запросом, отзывы = 3 запроса при любом числе записей"""
        demo_entries(Post, 1)
        with self.assertNumQueries(3):
            self.client.get("/")

        demo_entries(Post, 6)
        with self.assertNumQueries(3):
            response = self.client.get("/")
        self.assertEqual(len(response.context["featured_posts"]), 3)

    def test_list_page_query_count_is_constant(self):
        """Список постов: count для пагинации, страница, теги страницы, все теги = 4 запроса"""
        demo_entries(Post, 1)
        with self.assertNumQueries(4):
            self.client.get(reverse("content:post_list"))

        demo_entries(Post, 12)
        with self.assertNumQueries(4):
            response = self.client.get(reverse("content:post_list"))
        self.assertEqual(len(response.context["entries"]), 5)

    def test_detail_page_query_count_is_constant(self):
        """Страница поста: запись с автором, теги, +1 просмотр, комментарии, ответы, их число = 6 запросов"""
        from django.contrib.auth import get_user_model

        from .models import Comment

        user = get_user_model().objects.create_user("reader", password="x", first_name="Rea", last_name="Der")
        post = demo_entries(Post, 1)[0]
        post.author = user
        post.save()
        url = post.get_absolute_url()

        first = Comment.objects.create(post=post, author=user, body="First")
        Comment.objects.create(post=post, author=user, body="Reply", parent=first)
        with self.assertNumQueries(6):
            self.client.get(url)

        for n in range(5):
            comment = Comment.objects.create(post=post, author=user, body=f"Comment {n}")
            for m in range(3):
                Comment.objects.create(post=post, author=user, body=f"Reply {n}.{m}", parent=comment)
        with self.assertNumQueries(6):
            response = self.client.get(url)
        self.assertEqual(response.context["comment_count"], 2 + 5 * 4)
