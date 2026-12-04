from django.urls import path
from . import views

app_name = "activities"
urlpatterns = [
    path("", views.index, name="index"),
    path("nova/", views.edit, name="create"),
    path("<int:pk>/editar/", views.edit, name="edit"),
    path("<int:pk>/excluir/", views.delete, name="delete"),
]
