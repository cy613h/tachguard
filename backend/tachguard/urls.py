from django.contrib import admin
from django.urls import path, include
from two_factor.urls import urlpatterns as two_factor_urls

from guard.two_factor_views import LoginView

# The library's pages, with its sign-in swapped for ours (it survives SMS problems)
_patterns, _app_name = two_factor_urls
_patterns = [path('account/login/', LoginView.as_view(), name='login')] + [
    p for p in _patterns if getattr(p, 'name', None) != 'login'
]

urlpatterns = [
    path('admin/', include((_patterns, _app_name))),     # /admin/account/login/, /admin/account/two_factor/setup/ ... (before the admin itself)
    path('admin/', admin.site.urls),
    path('api/v1/', include('guard.urls')),
]
