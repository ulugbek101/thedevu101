"""Снимает страницы сайта безголовым Chrome/Edge для README (docs/screenshots/*.webp)

    python scripts/screenshots.py                # сайт на http://127.0.0.1:8000
    python scripts/screenshots.py --base http://localhost:8000 --out docs/screenshots

Нужны: запущенный сайт с демо-данными (python manage.py seed_demo), Chrome или Edge,
пакет websocket-client (pip install websocket-client). Общение с браузером идёт по
Chrome DevTools Protocol: так можно открыть панель django-debug-toolbar и снять её.
"""

import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

try:
    from websocket import create_connection
except ImportError:  # pragma: no cover
    sys.exit("pip install websocket-client")

ROOT = Path(__file__).resolve().parent.parent

BROWSERS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "chromium-browser", "microsoft-edge",
)

# (имя файла, путь, тема, что сделать до снимка: None | "toolbar", полная страница?)
SHOTS = (
    ("home-light", "/", "light", None, True),
    ("home-dark", "/", "dark", None, True),
    ("home-ru", "/ru/", "light", None, False),
    ("posts", "/posts/", "light", None, True),
    ("post-detail", "/posts/running-django-projects-with-docker/", "light", None, True),
    ("projects", "/projects/", "light", None, True),
    ("project-detail", "/projects/e-commerce-platform/", "light", None, True),
    ("work-history", "/work/", "dark", None, True),
    ("debug-toolbar-home", "/", "light", "toolbar", False),
    ("debug-toolbar-post", "/posts/running-django-projects-with-docker/", "light", "toolbar", False),
)

OPEN_TOOLBAR_JS = """
(async () => {
  const handle = document.getElementById('djShowToolBarButton');
  if (handle) handle.click();
  await new Promise(r => setTimeout(r, 300));
  const link = document.querySelector('#djDebugPanelList a.SQLPanel');
  if (link) link.click();
  await new Promise(r => setTimeout(r, 1200));
  return !!document.querySelector('#SQLPanel');
})()
"""


def find_browser():
    for candidate in BROWSERS:
        if os.path.isfile(candidate):
            return candidate
        found = shutil.which(candidate)
        if found:
            return found
    sys.exit("Chrome or Edge not found")


class Browser:
    """Минимальный клиент Chrome DevTools Protocol поверх одной вкладки"""

    def __init__(self, width=1280, height=900):
        self.profile = tempfile.mkdtemp(prefix="shots-")
        self.port = 9333
        self.process = subprocess.Popen([
            find_browser(), "--headless=new", f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile}", f"--window-size={width},{height}",
            "--hide-scrollbars", "--no-first-run", "--disable-gpu", "about:blank",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.width, self.height = width, height
        self.next_id = 0
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json") as response:
                    tabs = json.load(response)
                page = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        else:
            sys.exit("browser did not start")
        self.ws = create_connection(page["webSocketDebuggerUrl"], suppress_origin=True)
        self.send("Page.enable")
        self.send("Runtime.enable")

    def send(self, method, **params):
        self.next_id += 1
        self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == self.next_id:
                return message.get("result", {})

    def wait_event(self, name, timeout=15):
        deadline = time.time() + timeout
        self.ws.settimeout(timeout)
        while time.time() < deadline:
            message = json.loads(self.ws.recv())
            if message.get("method") == name:
                return

    def evaluate(self, expression):
        result = self.send("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        return result.get("result", {}).get("value")

    def open(self, url, theme, base):
        self.send("Emulation.setDeviceMetricsOverride", width=self.width, height=self.height,
                  deviceScaleFactor=1, mobile=False)
        # Тема читается из localStorage до отрисовки, а безголовый Chrome по умолчанию
        # предпочитает тёмную: выставляем её заранее на дешёвой странице того же origin
        self.send("Page.navigate", url=base + "/robots.txt")
        self.wait_event("Page.loadEventFired")
        self.evaluate(f"localStorage.setItem('theme', '{theme}')")
        self.send("Page.navigate", url=url)
        self.wait_event("Page.loadEventFired")
        self.evaluate("document.fonts.ready.then(() => true)")
        time.sleep(0.6)

    def hide_toolbar(self):
        """Убирает django-debug-toolbar из DOM, чтобы снимок страницы был чистым"""
        self.evaluate("(() => { const t = document.getElementById('djDebug'); if (t) t.remove(); return true; })()")

    def screenshot(self, full_page):
        if full_page:
            height = int(self.evaluate("document.documentElement.scrollHeight"))
            self.send("Emulation.setDeviceMetricsOverride", width=self.width, height=min(height, 6000),
                      deviceScaleFactor=1, mobile=False)
            time.sleep(0.4)
        data = self.send("Page.captureScreenshot", format="png", captureBeyondViewport=full_page)
        return base64.b64decode(data["data"])

    def close(self):
        try:
            self.ws.close()
        finally:
            self.process.terminate()
            self.process.wait(timeout=10)
            shutil.rmtree(self.profile, ignore_errors=True)


def save_webp(png_bytes, target):
    from PIL import Image

    image = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    image.save(target, format="WEBP", quality=82, method=6)
    return target.stat().st_size // 1024


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    parser.add_argument("names", nargs="*", help="only these shots, e.g. projects project-detail (default: all)")
    args = parser.parse_args()
    shots = [shot for shot in SHOTS if not args.names or shot[0] in args.names]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    browser = Browser()
    try:
        for name, path, theme, action, full_page in shots:
            browser.open(args.base + path, theme, args.base)
            if action == "toolbar":
                opened = browser.evaluate(OPEN_TOOLBAR_JS)
                if not opened:
                    print(f"{name}: debug toolbar not found (DEBUG=1 and DEBUG_TOOLBAR=1 needed), skipped")
                    continue
                time.sleep(0.5)
            else:
                browser.hide_toolbar()
            size = save_webp(browser.screenshot(full_page), out / f"{name}.webp")
            print(f"{name}.webp  {size} KB")
    finally:
        browser.close()


if __name__ == "__main__":
    main()
