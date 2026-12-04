from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import AccountPasswordChangeForm


class LoginSecurityTests(TestCase):
    def test_repeated_login_failures_are_locked_out(self):
        for _ in range(5):
            response = self.client.post(reverse("login"), {"username": "inexistente", "password": "errada"})
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Aguarde", status_code=429)


class PasswordChangeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Current-Account-Password-749!"
        cls.user = User.objects.create_user("jackson", password=cls.password)
        cls.user.groups.add(Group.objects.get(name="Operadores"))

    def test_success_updates_password_keeps_session_and_confirms_change(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("password_change"), {
            "old_password": self.password,
            "new_password1": "Updated-Account-Password-825!",
            "new_password2": "Updated-Account-Password-825!",
        }, follow=True)
        self.assertContains(response, "Senha atualizada com sucesso.")
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Updated-Account-Password-825!"))
        self.assertFalse(self.user.check_password(self.password))

    def test_invalid_input_keeps_password_unchanged(self):
        self.client.force_login(self.user)
        for old, new, confirmation, error_field in (
            ("Senha errada", "Updated-Account-Password-825!", "Updated-Account-Password-825!", "old_password"),
            (self.password, "1234", "1234", "new_password2"),
            (self.password, "Updated-Account-Password-825!", "Diferente-826!", "new_password2"),
        ):
            with self.subTest(error_field=error_field, new=new):
                response = self.client.post(reverse("password_change"), {
                    "old_password": old, "new_password1": new, "new_password2": confirmation,
                })
                self.assertEqual(response.status_code, 200)
                self.assertIn(error_field, response.context["form"].errors)
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password(self.password))

    @override_settings(AUTH_PASSWORD_VALIDATORS=[{
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12},
    }])
    def test_guidance_follows_configured_password_policy(self):
        form = AccountPasswordChangeForm(self.user, data={
            "old_password": self.password, "new_password1": "Curta-789!", "new_password2": "Curta-789!",
        })
        self.assertIn("12 caracteres", str(form.fields["new_password1"].help_text))
        self.assertFalse(form.is_valid())
