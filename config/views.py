from django.contrib import messages
from django.contrib.auth.views import PasswordChangeView
from django.urls import reverse_lazy

from .forms import AccountPasswordChangeForm


class AccountPasswordChangeView(PasswordChangeView):
    template_name = "registration/password_change.html"
    form_class = AccountPasswordChangeForm
    success_url = reverse_lazy("counter:index")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Senha atualizada com sucesso. Use a nova senha no próximo acesso.")
        return response
