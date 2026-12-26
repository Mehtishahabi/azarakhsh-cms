from django.urls import path

from . import views

app_name = "cms"
urlpatterns = [
    path("projects/", views.project_list, name="project_list"),
    path("projects/<str:slug>/", views.project_detail, name="project_detail"),
]
