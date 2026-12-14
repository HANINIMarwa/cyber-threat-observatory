from django.urls import path, include

urlpatterns = [
    path("api/", include("incidents_api.urls")),
]
