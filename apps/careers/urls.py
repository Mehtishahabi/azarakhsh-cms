from django.urls import path

from . import views

app_name = "careers"
urlpatterns = [
    path("", views.position_list, name="list"),
    path("apply/", views.general_apply, name="apply"),
    path("<str:slug>/", views.position_detail, name="detail"),
]
