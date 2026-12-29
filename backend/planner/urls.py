from django.urls import path

from . import views

urlpatterns = [
    path("plan", views.PlanView.as_view()),
    path("corridor", views.CorridorView.as_view()),
    path("places", views.PlaceSearchView.as_view()),
    path("timezone", views.TimezoneView.as_view()),
]
