# thedevu101.uz

Personal website of Ulugbek Umaraliyev, Full-Stack developer: posts, news, projects,
work history and reviews, in three languages (Uzbek by default, Russian under `/ru/`,
English under `/en/`).

Django 5.1 · PostgreSQL / SQLite · Tailwind CSS · Docker Compose · gunicorn + nginx

> The source code is proprietary. See [LICENSE](LICENSE) before using any part of it.

## Screenshots

All screenshots are taken from a local instance filled with demo data
(`python manage.py seed_demo`), not from the live site.

| Home (light) | Home (dark) |
| --- | --- |
| ![Home page, light theme](docs/screenshots/home-light.webp) | ![Home page, dark theme](docs/screenshots/home-dark.webp) |

| Posts | Post with comments |
| --- | --- |
| ![Posts list with tags and search](docs/screenshots/posts.webp) | ![Post detail with threaded comments](docs/screenshots/post-detail.webp) |

| Projects | Project page |
| --- | --- |
| ![Projects grid](docs/screenshots/projects.webp) | ![Project page with details, technologies and screenshots](docs/screenshots/project-detail.webp) |

| Work history (dark) | Home in Russian |
| --- | --- |
| ![Work history timeline](docs/screenshots/work-history.webp) | ![Home page in Russian](docs/screenshots/home-ru.webp) |

## Quick start with Docker (recommended)

Requirements: Docker with Compose v2.

```bash
git clone git@github.com:ulugbek101/thedevu101.git
cd thedevu101
cp .env.example .env        # edit SECRET_KEY at least; DEBUG=1 for development
```

### Development mode (`DEBUG=1`)

SQLite in `./db.sqlite3`, Django development server with auto-reload, the
Django Debug Toolbar enabled:

```bash
docker compose up --build
```

Open http://127.0.0.1:8000/. Fill the database with demo content and create an admin:

```bash
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py createsuperuser
```

### Production mode (`DEBUG=0`)

PostgreSQL runs in the `db` container, the app runs under gunicorn on
`127.0.0.1:8000`, and nginx on the host proxies to it and serves `./staticfiles`
and `./media` directly (see [DEPLOY.md](DEPLOY.md) and `deploy/nginx.conf.sample`):

```bash
DEBUG=0 docker compose --profile prod up -d --build
```

The entrypoint waits for PostgreSQL, applies migrations, runs `collectstatic` and
starts gunicorn. `DEBUG` given on the command line overrides the value in `.env`,
so the same file serves both modes.

Useful commands:

```bash
docker compose logs -f web                                  # application log
docker compose run --rm web python manage.py migrate       # any manage.py command
docker compose --profile prod down                         # stop everything (data stays in the pgdata volume)
```

## Running without Docker

```bash
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                              # set DEBUG=1 for SQLite
python manage.py migrate
python manage.py seed_demo                        # optional demo content
python manage.py runserver
```

## Configuration (`.env`)

| Variable | Purpose |
| --- | --- |
| `DEBUG` | `1`: SQLite + dev server + debug toolbar. `0`: PostgreSQL + gunicorn. |
| `SECRET_KEY` | Django secret key. |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Hosts the site answers for. |
| `SITE_DOMAIN`, `SITE_URL` | Canonical host, used for `canonical`, hreflang, sitemap, feeds and Open Graph URLs. |
| `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, `PGPORT` | PostgreSQL (with Compose `PGHOST=db`). |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `NOTIFY_EMAILS` | SMTP for password resets, comment and review notifications. |
| `GOOGLE_SOCIAL_*`, `GITHUB_SOCIAL_*` | OAuth sign-in (blank disables the provider). |
| `GA_MEASUREMENT_ID` | Google Analytics 4 id (`G-…`); blank = no tag rendered. |
| `YANDEX_METRIKA_ID` | Yandex.Metrika counter number; blank = no tag rendered. |
| `GOOGLE_SITE_VERIFICATION`, `YANDEX_VERIFICATION` | `content` values of the search-console verification meta tags. |
| `DEBUG_TOOLBAR` | `0` hides the debug toolbar even when `DEBUG=1`. |

`docs/ANALYTICS_SETUP_BRIEF.md` is a paste-ready brief for collecting the four
analytics and verification values.

## Icons on project pages

A paragraph of the project story or a feature may start with an icon name in square
brackets, in every language. The page draws the icon and hides the mark:

```text
[chart] Analytics by class and teacher
```

The project form in the admin lists every icon with its name, and a mistyped name is
refused on save. The names are in `app_main/icons.py`, the drawings in
`templates/components/_project_icons.html`. Technology logos need no marks: they are
found by name (`Python 3.12` gets the Python logo), an unknown technology gets a common icon.

## SEO

- `robots.txt` (generated): private sections closed for every language prefix, search
  result pages excluded, a separate `User-agent: Yandex` group with `Clean-param` for
  tracking parameters, and the sitemap URL.
- `sitemap.xml` (generated): every page in all three languages with `hreflang`
  alternates and `x-default`, `lastmod`, and poster images for posts and news.
  URLs always use `SITE_URL`, regardless of the request host.
- RSS feeds: `/posts/feed/` and `/news/feed/` (per language).
- `<head>`: title and description per page, `canonical`, `hreflang` links,
  `robots` meta (`noindex` on auth pages and search results), Open Graph and Twitter
  cards with per-entry posters, `article:*` tags, and JSON-LD structured data
  (`WebSite` + `Person` on every page, `BlogPosting`/`NewsArticle` + `BreadcrumbList` on entries).
- Analytics and search-console tags render only when the matching `.env` value is set.

## Performance

- Fonts are self-hosted (`assets/fonts/`, generated `assets/css/fonts.css`) with
  `font-display: swap` and per-script `unicode-range`, so no request goes to Google
  Fonts and a page downloads only the subsets it needs. Re-fetch with
  `python scripts/fetch_fonts.py`.
- The hero photo and all icons (inline SVG sprite) are local too; the site makes no
  third-party request unless analytics ids are configured.
- Tailwind is compiled to `assets/css/app.css` (`scripts/build_css.sh`), no CDN.
- Database queries are prefetched so page cost does not grow with content; the counts
  are locked in by tests (`content.tests.QueryCountTests`):

  | Page | Queries |
  | --- | --- |
  | Home | 3 |
  | Posts / news list (5 per page) | 4 |
  | Post / news detail with comments and replies | 6 |

  The same numbers in the Django Debug Toolbar (`DEBUG=1`):

  | Home | Post detail |
  | --- | --- |
  | ![Debug toolbar on the home page](docs/screenshots/debug-toolbar-home.webp) | ![Debug toolbar on a post page](docs/screenshots/debug-toolbar-post.webp) |

## Tests

```bash
docker compose exec web python manage.py test
# or without Docker:
python manage.py test
```

Screenshots for this README are produced by `python scripts/screenshots.py` against a
running instance (needs Chrome or Edge and `pip install websocket-client`).

## Project layout

| Path | Contents |
| --- | --- |
| `PROJECT/` | Settings, root URLs, WSGI/ASGI. |
| `app_main/` | Home, projects, work history, robots.txt, SEO template tags, `seed_demo`. |
| `content/` | Posts, news, tags, comments, sitemaps, feeds. |
| `app_users/` | Login, registration, profile, password reset, reviews, CV download. |
| `accounts/` | Custom user model. |
| `templates/`, `assets/` | Base templates and SEO/analytics components; CSS, fonts, JS, images. |
| `locale/` | UI translations (uz, ru). |
| `docker/`, `docker-compose.yml`, `Dockerfile` | Container setup. |
| `deploy/` | nginx and systemd samples for the server. |
| `docs/` | Analytics brief and screenshots. |

## Deployment

See [DEPLOY.md](DEPLOY.md).

## License

Proprietary. Copyright © Ulugbek Umaraliyev, all rights reserved. No copying, use or
distribution without written permission; see [LICENSE](LICENSE).
