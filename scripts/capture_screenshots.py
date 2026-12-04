"""Gera as imagens do README com dados fictícios em um banco de testes isolado.

Requer Chrome e Selenium no Python usado para executar este arquivo.
Não usa o banco local da aplicação nem cria uma conta de demonstração nele.
"""
import base64
import os
from pathlib import Path
import sys
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlencode


ROOT = Path(__file__).resolve().parent.parent
# Permite usar o Selenium já instalado no Python do sistema e o Django da .venv.
for site_packages in [ROOT / ".venv/Lib/site-packages", *ROOT.glob(".venv/lib/python*/site-packages")]:
    if site_packages.is_dir():
        sys.path.insert(0, str(site_packages))
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"
os.environ.setdefault("SE_CACHE_PATH", str(ROOT / ".qa/selenium-cache"))
os.environ.setdefault("SE_AVOID_STATS", "true")

import django

django.setup()

from django.contrib.auth.models import Group, User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test.runner import DiscoverRunner
from django.utils import timezone
from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from activities.models import Activity
from counter.services import register


class DocumentationScreenshots(StaticLiveServerTestCase):
    """Usa o ciclo do Django para criar e descartar o banco temporário."""

    def test_capture(self):
        output = ROOT / "docs/images"
        output.mkdir(parents=True, exist_ok=True)
        password = "Documentation-Only-Password-953!"
        User.objects.create_superuser("gestor.demo", first_name="Ana", password=password)
        marina = User.objects.create_user("marina.demo", first_name="Marina", password=password)
        rafael = User.objects.create_user("rafael.demo", first_name="Rafael", password=password)
        operators = Group.objects.get(name="Operadores")
        marina.groups.add(operators)
        rafael.groups.add(operators)

        definitions = [
            ("Buggy VR", "Uma experiência de realidade virtual para todas as idades.", [marina, rafael], [28, 45, 42]),
            ("Piscina aquática", "Participações nas atividades da área aquática.", [marina], [19, 37, 31]),
            ("Parquinho", "Brincadeiras e diversão no espaço infantil.", [rafael], [24, 22, 26]),
            ("Quadra de esportes", "Atividades esportivas e recreação em equipe.", [rafael], [12, 8, 0]),
        ]
        today = timezone.localdate()
        hours = [9, 10, 11, 12, 14, 15, 16, 18, 19]
        activities = []
        for index, (name, description, team, daily_totals) in enumerate(definitions):
            activity = Activity.objects.create(name=name, description=description)
            activity.operators.set(team)
            activities.append(activity)
            for offset, total in zip((-2, -1, 0), daily_totals):
                day = today + timedelta(days=offset)
                for number in range(total):
                    timestamp = datetime.combine(day, datetime.min.time(), tzinfo=timezone.get_current_timezone()).replace(
                        hour=hours[(number + index) % len(hours)], minute=(number * 7) % 60,
                    )
                    with patch("counter.services.timezone.now", return_value=timestamp):
                        register(activity.pk, team[number % len(team)], 1, uuid.uuid4())
        Activity.objects.filter(pk=activities[-1].pk).update(active=False)

        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1280,960")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-proxy-server")
        options.add_argument("--force-device-scale-factor=1")
        browser = webdriver.Chrome(options=options)
        wait = WebDriverWait(browser, 20, ignored_exceptions=(StaleElementReferenceException,))

        def capture(filename):
            # Aguarda a fonte local e captura a página inteira sem recortar o conteúdo.
            browser.execute_async_script("const done = arguments[0]; document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(done)));")
            browser.execute_script("document.activeElement.blur(); window.scrollTo(0,0)")
            size = browser.execute_cdp_cmd("Page.getLayoutMetrics", {})["cssContentSize"]
            result = browser.execute_cdp_cmd("Page.captureScreenshot", {
                "format": "png", "captureBeyondViewport": True,
                "clip": {"x": 0, "y": 0, "width": size["width"], "height": size["height"], "scale": 1},
            })
            (output / filename).write_bytes(base64.b64decode(result["data"]))
            print(f"Captura salva: docs/images/{filename}")

        def login(username):
            browser.get(self.live_server_url + "/entrar/")
            browser.find_element(By.NAME, "username").send_keys(username)
            browser.find_element(By.NAME, "password").send_keys(password)
            browser.find_element(By.CSS_SELECTOR, "button[type=submit]").click()
            wait.until(EC.url_to_be(self.live_server_url + "/"))
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".counter-card")))

        try:
            browser.get(self.live_server_url + "/entrar/")
            capture("entrada.png")
            login("marina.demo")
            browser.get(self.live_server_url + f"/?activity={activities[0].pk}")
            self.assertEqual(browser.find_element(By.CSS_SELECTOR, "[data-count]").text, "42")
            capture("contador.png")
            browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                "width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True,
            })
            capture("contador-celular.png")
            browser.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})
            browser.get(self.live_server_url + "/senha/")
            capture("minha-conta.png")
            browser.find_element(By.CSS_SELECTOR, ".logout").click()
            wait.until(EC.url_contains("/entrar/"))
            login("gestor.demo")
            browser.get(self.live_server_url + "/atividades/")
            capture("atividades.png")
            browser.get(self.live_server_url + f"/atividades/{activities[0].pk}/editar/")
            capture("atribuicao-operadores.png")
            query = urlencode({"start": (today - timedelta(days=2)).isoformat(), "end": today.isoformat()})
            browser.get(self.live_server_url + "/relatorios/?" + query)
            self.assertEqual(browser.find_element(By.CSS_SELECTOR, ".metric-value").text, "294")
            capture("relatorios.png")
            browser.get(self.live_server_url + "/admin/")
            wait.until(lambda b: b.find_element(By.CSS_SELECTOR, ".cf-admin").is_displayed())
            capture("administracao.png")
        finally:
            browser.quit()


if __name__ == "__main__":
    raise SystemExit(bool(DiscoverRunner(verbosity=1).run_tests(["__main__.DocumentationScreenshots"])))
