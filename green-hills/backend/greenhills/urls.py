from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from bookings import views
from luma import views as luma

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/bookings/', views.create_booking, name='create-booking'),
    path('api/health/', views.health, name='health'),
    path('api/luma/offer/', luma.offer, name='luma-offer'),
    path('api/luma/orders/', luma.create_order, name='luma-order'),
    path('uploads/<path:path>', serve, {'document_root': settings.MEDIA_ROOT}),
    re_path(r'^luma/?$', luma.page, name='luma'),
    # everything else is the React website
    re_path(r'^(?!static/|admin/|api/).*$', views.frontend, name='frontend'),
]
