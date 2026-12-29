"""Заполняет базу демонстрационным содержимым: посты, новости, проекты, отзывы, комментарии

    python manage.py seed_demo            # только если постов ещё нет
    python manage.py seed_demo --force    # добавить ещё раз поверх существующих

Обложки и фото проектов рисуются на лету (Pillow), пользователи-рецензенты создаются
без пароля. Нужен для скриншотов в README и для локальной разработки с «живыми» данными.
"""

import io
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw, ImageFont

from app_main.models import Project, ProjectImage
from app_users.models import Review
from content.models import Comment, News, Post, Tag

PALETTE = (
    ((15, 122, 90), (10, 74, 55)),
    ((183, 121, 31), (120, 76, 14)),
    ((44, 82, 130), (20, 40, 70)),
    ((120, 60, 150), (60, 25, 85)),
    ((160, 60, 60), (90, 25, 25)),
    ((40, 110, 120), (15, 55, 65)),
)

TAGS = ("Django", "Python", "Telegram", "Docker", "PostgreSQL", "Frontend")

POSTS = (
    ("Django loyihalarini Docker bilan ishga tushirish", "Запуск Django-проектов в Docker",
     "Running Django projects with Docker", ("Docker", "Django")),
    ("Telegram bot uchun to'g'ri arxitektura", "Правильная архитектура Telegram-бота",
     "A sane architecture for Telegram bots", ("Telegram", "Python")),
    ("PostgreSQL indekslari: amaliy qo'llanma", "Индексы PostgreSQL: практическое руководство",
     "PostgreSQL indexes: a practical guide", ("PostgreSQL", "Django")),
    ("Tailwind bilan tez va yengil interfeys", "Быстрый и лёгкий интерфейс на Tailwind",
     "Fast, lightweight UI with Tailwind", ("Frontend",)),
    ("Django ORM: N+1 muammosini topish va tuzatish", "Django ORM: находим и чиним N+1",
     "Django ORM: finding and fixing N+1 queries", ("Django", "PostgreSQL")),
    ("Ko'p tilli sayt: modeltranslation tajribasi", "Многоязычный сайт: опыт с modeltranslation",
     "A multilingual site with modeltranslation", ("Django", "Python")),
)

NEWS = (
    ("Sayt yangi dizaynga o'tdi", "Сайт переехал на новый дизайн", "The site moved to a new design"),
    ("Docker orqali joylashtirish ishga tushdi", "Деплой через Docker запущен", "Docker-based deployment is live"),
    ("Yangi kurs: Django backend", "Новый курс: Django backend", "New course: Django backend"),
    ("Ochiq dars: Telegram botlar", "Открытый урок: Telegram-боты", "Open lesson: Telegram bots"),
)

PROJECTS = (
    ("E-commerce platform", "Onlayn do'kon: katalog, savat, to'lovlar", "Интернет-магазин: каталог, корзина, оплата",
     "Online store: catalogue, cart, payments", "https://example.com/shop"),
    ("Restaurant bot", "Restoran uchun buyurtma boti", "Бот заказов для ресторана", "Order bot for a restaurant",
     "https://t.me/example_bot"),
    ("School CRM", "Maktab uchun CRM va LMS", "CRM и LMS для школы", "CRM and LMS for a school", ""),
    ("News portal", "Yangiliklar portali, 3 tilda", "Новостной портал на 3 языках", "News portal in 3 languages",
     "https://example.com/news"),
    ("Real-time chat", "WebSocket asosidagi messenjer", "Мессенджер на WebSocket", "WebSocket-based messenger", ""),
    ("Analytics dashboard", "Sotuvlar bo'yicha hisobotlar", "Отчёты по продажам", "Sales reporting dashboard", ""),
)

PROJECT_DETAILS = (
    ("Django, PostgreSQL, Tailwind, Docker", 2025),
    ("Python, aiogram, Redis", 2024),
    ("Django, Channels, PostgreSQL", 2024),
)

PROJECT_BODY = {
    "uz": "[business] {lead}.\n\n[tools] Loyiha dizayndan joylashtirishgacha bajarildi.",
    "ru": "[business] {lead}.\n\n[tools] Проект выполнен от дизайна до развёртывания.",
    "en": "[business] {lead}.\n\n[tools] The project was delivered from design to deployment.",
}
PROJECT_FEATURES = {
    "uz": "[dashboard] Admin panel\n[language] Uch til\n[palette] Mobil versiya",
    "ru": "[dashboard] Админ-панель\n[language] Три языка\n[palette] Мобильная версия",
    "en": "[dashboard] Admin panel\n[language] Three languages\n[palette] Mobile layout",
}

REVIEWERS = (
    ("aziz", "Aziz", "Karimov", "+998901234567", 5, "Fast delivery, clean code and clear communication. Recommended!"),
    ("dilnoza", "Dilnoza", "Rashidova", "+998933334455", 5, "Our Telegram bot handles hundreds of orders a day without issues."),
    ("ivan", "Ivan", "Petrov", "+79161234567", 4, "Solid Django work and good documentation. Would work together again."),
    ("sara", "Sara", "Lee", "+4915112345678", 5, "Great attention to detail, the site is fast and looks beautiful."),
    ("bek", "Bekzod", "Tursunov", "+998951234567", 5, "Helped us migrate to PostgreSQL and Docker in two days."),
)

COMMENTS = (
    ("aziz", "Great write-up, this is exactly what I was looking for."),
    ("ivan", "Could you add a section about compose profiles?"),
    ("sara", "Thanks! Bookmarked."),
)

BODY = """<p>{lead}</p>
<h2>Why it matters</h2>
<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer nec odio. Praesent libero.
Sed cursus ante dapibus diam. Sed nisi. Nulla quis sem at nibh elementum imperdiet.</p>
<ul><li>Keep settings in <code>.env</code></li><li>One image for dev and prod</li><li>Measure before optimising</li></ul>
<h2>Step by step</h2>
<p>Duis sagittis ipsum. Praesent mauris. Fusce nec tellus sed augue semper porta. Mauris massa.
Vestibulum lacinia arcu eget nulla. Class aptent taciti sociosqu ad litora torquent per conubia nostra.</p>
<pre><code>docker compose up --build</code></pre>
<p>Curabitur sodales ligula in libero. Sed dignissim lacinia nunc. Curabitur tortor. Pellentesque nibh.</p>"""


def make_image(text, size, colors):
    """JPEG-обложка с диагональным градиентом и подписью; возвращает ContentFile

    Пример: make_image("Docker", (1200, 750), PALETTE[0]) -> зелёная картинка 1200x750
    """
    width, height = size
    (r1, g1, b1), (r2, g2, b2) = colors
    image = Image.new("RGB", size)
    pixels = image.load()
    for y in range(height):
        for x in range(0, width, 4):
            t = (x / width + y / height) / 2
            color = (int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t))
            for dx in range(4):
                if x + dx < width:
                    pixels[x + dx, y] = color
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=max(28, width // 22))
    except TypeError:  # старый Pillow без параметра size
        font = ImageFont.load_default()
    draw.text((width * 0.06, height * 0.72), text, fill=(255, 255, 255), font=font)
    draw.rectangle((width * 0.06, height * 0.66, width * 0.06 + 80, height * 0.66 + 6), fill=(255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=82)
    return ContentFile(buffer.getvalue(), name=f"{slugify(text) or 'image'}.jpg")


class Command(BaseCommand):
    help = "Fill the database with demo posts, news, projects, reviews and comments"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Add demo content even if posts already exist")

    def handle(self, *args, **options):
        if Post.objects.exists() and not options["force"]:
            self.stdout.write("Posts already exist; nothing done. Use --force to add demo content anyway.")
            return
        random.seed(7)
        users = self.create_users()
        tags = {name: Tag.objects.get_or_create(name=name)[0] for name in TAGS}
        posts = self.create_entries(Post, POSTS, tags, users)
        self.create_entries(News, [(uz, ru, en, ()) for uz, ru, en in NEWS], tags, users)
        self.create_projects()
        self.create_reviews(users)
        self.create_comments(posts[0], users)
        self.stdout.write(self.style.SUCCESS(
            f"Demo content created: {Post.objects.count()} posts, {News.objects.count()} news, "
            f"{Project.objects.count()} projects, {Review.objects.count()} reviews, {Comment.objects.count()} comments."
        ))

    def create_users(self):
        User = get_user_model()
        users = {}
        for username, first, last, *_rest in REVIEWERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "email": f"{username}@example.com"},
            )
            if created:
                user.set_unusable_password()
                user.save()
            users[username] = user
        return users

    def create_entries(self, model, rows, tags, users):
        entries = []
        now = timezone.now()
        for index, (uz, ru, en, tag_names) in enumerate(rows):
            slug = slugify(en)
            entry = model(
                title_uz=uz, title_ru=ru, title_en=en,
                slug_uz=slug, slug_ru=slug, slug_en=slug,
                excerpt_uz=f"{uz}: qisqacha va amaliy.", excerpt_ru=f"{ru}: коротко и по делу.",
                excerpt_en=f"{en}: short and practical.",
                meta_description_en=f"{en} — notes and examples from real projects.",
                body_uz=BODY.format(lead=uz), body_ru=BODY.format(lead=ru), body_en=BODY.format(lead=en),
                author=users["aziz"],
                is_published=True,
                published_at=now - timedelta(days=index * 5 + 1),
                views=random.randint(40, 900),
            )
            entry.poster.save(f"{slug}.jpg", make_image(en, (1200, 750), PALETTE[index % len(PALETTE)]), save=False)
            entry.save()
            entry.tags.set([tags[name] for name in tag_names])
            entries.append(entry)
        return entries

    def create_projects(self):
        for index, (title, uz, ru, en, link) in enumerate(PROJECTS):
            if Project.objects.filter(title=title).exists():
                continue
            technologies, year = PROJECT_DETAILS[index % len(PROJECT_DETAILS)]
            project = Project(
                title=title, link=link, description_uz=uz, description_ru=ru, description_en=en,
                body_uz=PROJECT_BODY["uz"].format(lead=uz), body_ru=PROJECT_BODY["ru"].format(lead=ru),
                body_en=PROJECT_BODY["en"].format(lead=en),
                features_uz=PROJECT_FEATURES["uz"], features_ru=PROJECT_FEATURES["ru"], features_en=PROJECT_FEATURES["en"],
                technologies=technologies, year=year, role_uz="Backend va frontend", role_ru="Бэкенд и фронтенд",
                role_en="Back-end and front-end", is_featured=index < 4, order=index,
            )
            project.photo.save(f"{slugify(title)}.jpg", make_image(title, (1200, 750), PALETTE[(index + 2) % len(PALETTE)]), save=False)
            project.save()
            for n, caption in enumerate(("Home page", "Admin panel")):
                shot = ProjectImage(project=project, caption_en=caption, caption_ru=caption, caption_uz=caption, order=n)
                shot.image.save(f"{slugify(title)}-{n}.jpg", make_image(f"{title}: {caption}", (1200, 750), PALETTE[(index + n + 3) % len(PALETTE)]), save=False)
                shot.save()

    def create_reviews(self, users):
        for index, (username, first, last, phone, rate, body) in enumerate(REVIEWERS):
            Review.objects.get_or_create(
                user=users[username], body=body,
                defaults={"full_name": f"{first} {last}", "phone": phone, "rate": rate, "approved": True, "order": index},
            )

    def create_comments(self, post, users):
        first = None
        for username, body in COMMENTS:
            comment = Comment.objects.create(post=post, author=users[username], body=body, parent=first)
            if first is None:
                first = comment
