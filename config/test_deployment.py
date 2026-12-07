import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase


ROOT = Path(__file__).resolve().parent.parent


class DeploymentSettingsTests(SimpleTestCase):
    def read_settings(self, content, overrides=None, code=None):
        with TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env.production.local"
            env_file.write_text(content, encoding="utf-8")
            # Não reutiliza a chave ou as credenciais do ambiente que roda os testes.
            env = {key: value for key, value in os.environ.items()
                   if not key.startswith(("DJANGO_", "POSTGRES_", "VERCEL_")) and key not in ("DB_ENGINE", "VERCEL")}
            env.update({
                "DJANGO_SETTINGS_MODULE": "config.settings", "DJANGO_ENV_FILE": str(env_file),
                "DJANGO_SECRET_KEY": "deployment-tests-only-secret-with-more-than-fifty-characters-825!",
                **(overrides or {}),
            })
            code = code or """
import json
from django.conf import settings
db = settings.DATABASES['default']
print(json.dumps({
    'engine': db['ENGINE'], 'name': str(db['NAME']), 'debug': settings.DEBUG,
    'age': db.get('CONN_MAX_AGE'), 'disable_cursors': db.get('DISABLE_SERVER_SIDE_CURSORS'),
    'options': db.get('OPTIONS'), 'secure_cookie': settings.SESSION_COOKIE_SECURE,
    'proxy': getattr(settings, 'SECURE_PROXY_SSL_HEADER', None),
    'hosts': settings.ALLOWED_HOSTS, 'origins': settings.CSRF_TRUSTED_ORIGINS,
}))
"""
            result = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT,
                                    check=True, capture_output=True, text=True)
            return json.loads(result.stdout)

    def test_selected_env_file_configures_postgres_and_serverless_pooler(self):
        settings = self.read_settings("DB_ENGINE=postgresql\nDJANGO_DEBUG=False\nPOSTGRES_DB=example_db\nDJANGO_TRUST_PROXY=True\n")
        self.assertEqual(settings["engine"], "django.db.backends.postgresql")
        self.assertEqual(settings["name"], "example_db")
        self.assertEqual(settings["age"], 0)
        self.assertTrue(settings["disable_cursors"])
        self.assertEqual(settings["options"]["sslmode"], "require")
        self.assertIsNone(settings["options"]["prepare_threshold"])
        self.assertFalse(settings["debug"])
        self.assertTrue(settings["secure_cookie"])
        self.assertEqual(settings["proxy"], ["HTTP_X_FORWARDED_PROTO", "https"])

    def test_local_sqlite_remains_available(self):
        settings = self.read_settings("DB_ENGINE=sqlite\nDJANGO_DEBUG=True\n")
        self.assertEqual(settings["engine"], "django.db.backends.sqlite3")
        self.assertTrue(settings["debug"])
        self.assertFalse(settings["secure_cookie"])

    def test_platform_environment_takes_precedence_over_env_file(self):
        settings = self.read_settings("DB_ENGINE=postgresql\nDJANGO_DEBUG=False\nPOSTGRES_DB=file_db\n", {
            "POSTGRES_DB": "platform_db",
        })
        self.assertEqual(settings["name"], "platform_db")

    def test_vercel_domains_are_added_with_explicit_hosts_preserved(self):
        settings = self.read_settings("DB_ENGINE=postgresql\nDJANGO_DEBUG=False\nDJANGO_ALLOWED_HOSTS=custom.example.com\n", {
            "VERCEL": "1", "VERCEL_URL": "deployment.vercel.app", "VERCEL_BRANCH_URL": "main.vercel.app",
            "VERCEL_PROJECT_PRODUCTION_URL": "custom.example.com",
        })
        self.assertCountEqual(settings["hosts"], ["custom.example.com", "deployment.vercel.app", "main.vercel.app"])
        self.assertCountEqual(settings["origins"], ["https://custom.example.com", "https://deployment.vercel.app", "https://main.vercel.app"])

    def test_platform_domains_are_ignored_outside_vercel_and_invalid_hosts_are_rejected(self):
        settings = self.read_settings("DB_ENGINE=postgresql\nDJANGO_DEBUG=False\n", {
            "VERCEL_URL": "deployment.vercel.app",
        })
        self.assertEqual(settings["hosts"], [])
        settings = self.read_settings("DB_ENGINE=postgresql\nDJANGO_DEBUG=False\n", {
            "VERCEL": "1", "VERCEL_URL": "https://invalid.example.com/path", "VERCEL_PROJECT_PRODUCTION_URL": "*.vercel.app",
        })
        self.assertEqual(settings["hosts"], [])
        self.assertEqual(settings["origins"], [])

    def test_settings_serialize_without_django_setup(self):
        data = self.read_settings(
            "DB_ENGINE=postgresql\nDJANGO_DEBUG=False\n",
            code="import json; from django.conf import settings; _ = settings.DEBUG; print(json.dumps(settings._wrapped.__dict__, default=str))",
        )
        self.assertEqual(data["UNFOLD"]["SITE_URL"], "/")
