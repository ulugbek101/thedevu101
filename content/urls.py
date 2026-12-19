from django.urls import path

from . import views
from .feeds import NewsFeed, PostFeed

app_name = "content"

urlpatterns = [
    path("posts/", views.post_list, name="post_list"),
    path("news/", views.news_list, name="news_list"),

    # Ленты стоят раньше детальных страниц: иначе "feed" примется за slug записи
    path("posts/feed/", PostFeed(), name="post_feed"),
    path("news/feed/", NewsFeed(), name="news_feed"),

    path("posts/<slug:slug>/", views.post_detail, name="post_detail"),
    path("news/<slug:slug>/", views.news_detail, name="news_detail"),

    path("comment/<str:kind>/<uuid:pk>/", views.comment_create, name="comment_create"),
    path("comment/<uuid:pk>/delete/", views.comment_delete, name="comment_delete"),
]
