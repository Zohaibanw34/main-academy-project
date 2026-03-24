
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include

urlpatterns = [
    # Fix admin logout 405 by handling GET/POST on /admin/logout/ ourselves
    path(
        "admin/logout/",
        auth_views.LogoutView.as_view(next_page="/login/"),
        name="admin_logout_fix",
    ),
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
]