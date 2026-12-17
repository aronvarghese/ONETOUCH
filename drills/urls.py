from django.urls import path

from . import views

app_name = "drills"

urlpatterns = [
    path("", views.library, name="library"),
    path("<slug:slug>/", views.detail, name="detail"),
    path("<slug:slug>/favourite/", views.toggle_favourite, name="favourite"),
]
