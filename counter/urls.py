from django.urls import path
from . import views

app_name = "counter"
urlpatterns = [
    path("", views.index, name="index"),
    path("contagem/estado/", views.snapshot, name="snapshot"),
    path("contagem/<int:pk>/", views.change, name="change"),
]
