from django.urls import path

from . import views

app_name = "training"

urlpatterns = [
    path("builder/", views.builder, name="builder"),
    path("builder/save/", views.save_session, name="save"),
    path("builder/<int:pk>/", views.builder, name="edit"),
    path("add-drill/", views.add_drill, name="add_drill"),
    path("<int:pk>/duplicate/", views.duplicate_session, name="duplicate"),
    path("<int:pk>/delete/", views.delete_session, name="delete"),
]
