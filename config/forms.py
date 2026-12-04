from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
    get_default_password_validators,
)
from django.utils.html import format_html, format_html_join


class AccountPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Senha atual"
        self.fields["old_password"].help_text = "Digite a senha que você usa para entrar."
        self.fields["new_password1"].label = "Nova senha"
        self.fields["new_password2"].label = "Confirme a nova senha"
        self.fields["new_password2"].help_text = "Digite novamente a nova senha."
        requirements = []
        for validator in get_default_password_validators():
            if isinstance(validator, MinimumLengthValidator):
                text = f"Use pelo menos {validator.min_length} caracteres."
            elif isinstance(validator, UserAttributeSimilarityValidator):
                text = "Evite seu nome, usuário e outros dados pessoais."
            elif isinstance(validator, CommonPasswordValidator):
                text = "Evite senhas comuns e fáceis de adivinhar."
            elif isinstance(validator, NumericPasswordValidator):
                text = "Não use apenas números."
            else:
                text = validator.get_help_text()
            requirements.append((text,))
        self.fields["new_password1"].help_text = format_html(
            "<ul>{}</ul>", format_html_join("", "<li>{}</li>", requirements),
        ) if requirements else ""
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
