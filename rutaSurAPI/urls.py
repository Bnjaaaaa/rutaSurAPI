from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from taller.errores import no_encontrado

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/token/', TokenObtainPairView.as_view()),
    path('api/token/refresh/', TokenRefreshView.as_view()),
    path('api/', include('taller.urls')),
    # Cualquier otra ruta responde 404 en JSON (también con DEBUG=True)
    re_path(r'^.*$', no_encontrado),
]

handler400 = 'taller.errores.solicitud_incorrecta'
handler404 = 'taller.errores.no_encontrado'
handler500 = 'taller.errores.error_servidor'
