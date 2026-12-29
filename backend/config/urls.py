from django.urls import include, path

urlpatterns = [path("api/", include("planner.urls"))]

handler404 = "planner.views.not_found"
