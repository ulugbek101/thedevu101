from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from .models import Review

User = get_user_model()

PASSWORD = "Sup3r-Secret-Pass!"
REGISTRATION_DATA = {
    "username": "newuser",
    "email": "newuser@example.com",
    "password1": PASSWORD,
    "password2": PASSWORD,
}


class RegistrationTests(TestCase):
    """Проверяет регистрацию нового пользователя"""

    def setUp(self):
        """Ошибка во view приходит ответом 500, как у пользователя, а не исключением в тесте"""
        self.client.raise_request_exception = False

    def test_registration_logs_user_in_and_redirects_home(self):
        """Валидная форма -> редирект на главную (302), и новый пользователь сразу вошёл"""
        response = self.client.post(reverse("register"), REGISTRATION_DATA)

        self.assertRedirects(response, reverse("index"), fetch_redirect_response=False)
        new_user = User.objects.get(username="newuser")
        self.assertEqual(self.client.session.get("_auth_user_id"), str(new_user.pk))


class SafeNextRedirectTests(TestCase):
    """Проверяет, что next после входа и регистрации ведёт только на этот же сайт"""

    def test_registration_redirects_only_to_local_next(self):
        """Регистрация: next=https://evil.example -> на главную, next=/posts/ -> на /posts/"""
        cases = [
            ("user1", "https://evil.example/phish", reverse("index")),
            ("user2", "/posts/", "/posts/"),
        ]
        for username, next_url, expected_url in cases:
            with self.subTest(next=next_url):
                self.client.logout()
                form_data = dict(REGISTRATION_DATA, username=username, email=f"{username}@example.com")
                form_data["next"] = next_url

                response = self.client.post(reverse("register"), form_data)

                self.assertRedirects(response, expected_url, fetch_redirect_response=False)

    def test_login_redirects_only_to_local_next(self):
        """Вход: next=//evil.example -> на главную, next=/posts/ -> на /posts/"""
        User.objects.create_user(username="olduser", email="old@example.com", password=PASSWORD)
        cases = [
            ("//evil.example", reverse("index")),
            ("/posts/", "/posts/"),
        ]
        for next_url, expected_url in cases:
            with self.subTest(next=next_url):
                self.client.logout()
                form_data = {"username": "olduser", "password": PASSWORD, "next": next_url}

                response = self.client.post(reverse("login"), form_data)

                self.assertRedirects(response, expected_url, fetch_redirect_response=False)


class ReviewFormTests(TestCase):
    """Проверяет форму отзыва: имя и телефон обязательны, телефон проверяется на сервере"""

    def setUp(self):
        self.user = User.objects.create_user(
            username="reviewer", email="reviewer@example.com", password=PASSWORD,
            first_name="Aziz", last_name="Karimov",
        )
        self.client.login(username="reviewer", password=PASSWORD)
        self.data = {"full_name": "Aziz Karimov", "phone": "+998 (90) 123-45-67", "rate": "4", "body": "Great work!"}

    def post(self, **changes):
        return self.client.post(reverse("create_review"), dict(self.data, **changes))

    def test_valid_review_is_saved_unapproved_with_normalised_phone(self):
        """Валидная форма -> отзыв сохранён без одобрения, телефон приведён к E.164"""
        response = self.post()

        self.assertRedirects(response, "/#reviews", fetch_redirect_response=False)
        review = Review.objects.get()
        self.assertEqual((review.full_name, review.phone, review.rate), ("Aziz Karimov", "+998901234567", 4))
        self.assertEqual(review.phone_display, "+998 90 123 45 67")
        self.assertFalse(review.approved)
        self.assertEqual(review.user, self.user)

    def test_bad_phone_is_rejected(self):
        """Без кода страны, слишком короткий или с буквами -> отзыв не создаётся, пользователь видит причину"""
        for phone in ("901234567", "+998 90 12", "+998 90 abc 45 67", ""):
            with self.subTest(phone=phone):
                response = self.post(phone=phone)

                self.assertEqual(Review.objects.count(), 0)
                levels = [m.level_tag for m in get_messages(response.wsgi_request)]
                self.assertIn("error", levels)

    def test_name_and_body_are_required(self):
        """Пустое имя или пустой текст -> отзыв не создаётся"""
        for changes in ({"full_name": " "}, {"full_name": "1"}, {"body": "  "}):
            with self.subTest(changes=changes):
                self.post(**changes)

                self.assertEqual(Review.objects.count(), 0)

    def test_anonymous_visitor_is_sent_to_login(self):
        """Без входа форма недоступна: редирект на страницу входа"""
        self.client.logout()

        response = self.post()

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        self.assertEqual(Review.objects.count(), 0)

    def test_home_page_shows_name_and_stars_but_no_phone_or_photo(self):
        """На главной виден автор и оценка; телефон, адрес и аватар не выводятся"""
        Review.objects.create(user=self.user, full_name="Dilnoza Rashidova", phone="+998933334455", rate=5, body="Superb", approved=True)

        response = self.client.get(reverse("index"))

        self.assertContains(response, "Dilnoza Rashidova")
        self.assertContains(response, "Superb")
        self.assertNotContains(response, "+998933334455")
        self.assertNotContains(response, "+998 93")
        self.assertNotContains(response, "#i-place")
        self.assertNotContains(response, "rounded-full object-cover")
        self.assertContains(response, 'id="review-phone"')
        self.assertContains(response, 'rows="5"')
