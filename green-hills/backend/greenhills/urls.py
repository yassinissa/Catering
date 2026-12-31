from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from bookings import views
from content import views as content_views
from luma import views as luma_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/bookings/', views.create_booking, name='create-booking'),
    path('api/content/', content_views.content, name='content'),
    path('api/menu/', content_views.menu, name='menu'),
    path('api/luma/offer/', luma_views.offer, name='luma-offer'),
    path('api/luma/orders/', luma_views.create_order, name='luma-order'),
    path('api/health/', views.health, name='health'),
]


def uploads(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)


if not settings.CLOUDINARY_ENABLED:
    # photos and videos uploaded in the admin and saved on this computer (local runs)
    urlpatterns.append(re_path(r'^uploads/(?P<path>.*)$', uploads))

# Luma pre-orders: the same React app with its own title for link previews
urlpatterns.append(re_path(r'^luma/?$', luma_views.page, name='luma'))

# everything else is the React website
urlpatterns.append(re_path(r'^(?!static/|admin|api/|uploads/).*$', views.frontend, name='frontend'))
