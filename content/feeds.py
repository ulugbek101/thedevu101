from django.conf import settings
from django.contrib.syndication.views import Feed
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import Truncator
from django.utils.translation import gettext as _

from .models import News, Post

FEED_SIZE = 20


class EntryFeed(Feed):
    """RSS-лента последних опубликованных записей на текущем языке

    Пример: GET /ru/posts/feed/ -> 20 последних постов с русскими заголовками и ссылками
    """

    model = None
    list_url_name = ""

    def link(self):
        return reverse(self.list_url_name)

    def items(self):
        return (
            self.model.objects.filter(is_published=True)
            .order_by("-published_at", "-created")[:FEED_SIZE]
        )

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.summary or Truncator(strip_tags(item.body)).chars(300)

    def item_pubdate(self, item):
        return item.published_at or item.created

    def item_updateddate(self, item):
        return item.updated

    def item_author_name(self, item):
        if item.author_id:
            return item.author.display_name
        return "Ulugbek Umaraliyev"

    def item_categories(self, item):
        return [tag.name for tag in item.tags.all()]

    def item_enclosure_url(self, item):
        if not item.poster:
            return None
        return f"{settings.SITE_URL.rstrip('/')}{item.poster.url}"

    def item_enclosure_length(self, item):
        try:
            return item.poster.size
        except (OSError, ValueError):
            return 0

    def item_enclosure_mime_type(self, item):
        name = (item.poster.name or "").lower()
        if name.endswith(".png"):
            return "image/png"
        if name.endswith(".webp"):
            return "image/webp"
        if name.endswith(".gif"):
            return "image/gif"
        return "image/jpeg"


class PostFeed(EntryFeed):
    model = Post
    list_url_name = "content:post_list"

    def title(self):
        return _("Posts — Ulugbek Umaraliyev")

    def description(self):
        return _("Articles and notes on web development, Django and Telegram bots.")


class NewsFeed(EntryFeed):
    model = News
    list_url_name = "content:news_list"

    def title(self):
        return _("News — Ulugbek Umaraliyev")

    def description(self):
        return _("Latest news and updates from Ulugbek Umaraliyev.")
