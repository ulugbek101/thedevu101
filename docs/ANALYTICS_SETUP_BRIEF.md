# Brief for Claude (web): collect analytics IDs and verification codes for thedevu101.uz

Copy everything below this line and paste it into a Claude chat that has browser access.

---

I own the website **https://thedevu101.uz** (a personal Django site: posts, news, projects,
work history, in Uzbek / Russian / English). The site's code already has placeholders for
Google Analytics, Yandex.Metrika, Google Search Console and Yandex.Webmaster. I need you
to use the browser to create or open the accounts/properties and hand me back **exactly four
values** in the format at the end. Please work through the steps in order and stop to ask me
if a step needs a login, a phone code or a payment.

## 1. Google Analytics 4 → Measurement ID

1. Open https://analytics.google.com/ and sign in with my Google account.
2. If there is no property for this site yet: **Admin → Create → Property**.
   Property name: `thedevu101.uz`, reporting time zone: `Uzbekistan (GMT+5)`, currency: `UZS`.
   Business details: small, "Generate leads / Examine user behaviour" — any choice is fine.
3. Create a **Web** data stream: URL `https://thedevu101.uz`, stream name `thedevu101.uz`.
   Enhanced measurement can stay on.
4. Open the stream and copy the **Measurement ID**. It looks like `G-XXXXXXXXXX`.
   Do **not** copy the Stream ID (digits only) and do not give me the full gtag snippet;
   the snippet is already in the site, only the ID is needed.

## 2. Yandex.Metrika → counter number

1. Open https://metrika.yandex.ru/ and sign in with my Yandex account.
2. **Add counter** (Добавить счётчик). Name: `thedevu101.uz`, site address: `thedevu101.uz`,
   time zone: `(GMT+05:00) Tashkent`, currency: `UZS`.
   Turn on **Webvisor, scroll map, form analytics** (Вебвизор) — the site snippet already
   sends `webvisor: true`.
3. Accept the terms and create the counter. Skip the "install code" step (it is already in
   the site); choose "I will install the code later" if asked.
4. Copy the **counter number** (Номер счётчика). Digits only, e.g. `98765432`.

## 3. Google Search Console → HTML-tag verification code

1. Open https://search.google.com/search-console/ with the same Google account.
2. **Add property → URL prefix** (not "Domain"): `https://thedevu101.uz/`.
3. In the verification methods choose **HTML tag**. It shows a line like
   `<meta name="google-site-verification" content="AbCdEf...">`.
   Copy **only the value inside `content="..."`**.
4. **Do not click "Verify" yet** — the tag is not on the live site until I deploy. Leave the
   property pending; I will tell you when to verify.

## 4. Yandex.Webmaster → meta-tag verification code

1. Open https://webmaster.yandex.ru/ with the same Yandex account.
2. **Add site** (Добавить сайт): `https://thedevu101.uz`.
3. Choose the **Meta tag** (Мета-тег) verification method. It shows
   `<meta name="yandex-verification" content="0123456789abcdef" />`.
   Copy **only the value inside `content="..."`**.
4. **Do not click "Check" / "Проверить" yet**; I will deploy first and tell you.

## What to give me back

Reply with this block, filled in, and nothing else inside it (no quotes, no spaces):

```
GA_MEASUREMENT_ID=G-XXXXXXXXXX
YANDEX_METRIKA_ID=12345678
GOOGLE_SITE_VERIFICATION=paste-the-content-value-here
YANDEX_VERIFICATION=paste-the-content-value-here
```

Then add, outside the block, one line per service saying which account (email) it was created
under, so I can find it again. If any step failed, say which value is missing and why.

## Phase 2 (only after I say the site is deployed)

1. Google Search Console: open the property → **Verify**. Then **Sitemaps** → add
   `https://thedevu101.uz/sitemap.xml` → Submit.
2. Yandex.Webmaster: open the site → **Check**. Then **Indexing → Sitemap files**
   (Индексирование → Файлы Sitemap) → add `https://thedevu101.uz/sitemap.xml`.
   Also in **Settings → Site mirrors / Главное зеркало** make sure the main mirror is
   `https://thedevu101.uz` (no `www`).
3. Yandex.Metrika: open the counter → **Settings → Counter** and confirm the "Counter code
   installed" check turns green; if it offers to link the counter with Yandex.Webmaster,
   accept.
4. Google Analytics: open **Reports → Realtime** while I open the site, and confirm a
   visitor appears.
5. Tell me the result of each check in one line each.
