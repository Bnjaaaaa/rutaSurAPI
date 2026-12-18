from rest_framework.routers import DefaultRouter

from .views import (CategoriaServicioViewSet, ClienteViewSet,
                    OrdenTrabajoViewSet, VehiculoViewSet)

# El router crea las rutas de lista y detalle de cada viewset
router = DefaultRouter()
router.register('clientes', ClienteViewSet)
router.register('categorias', CategoriaServicioViewSet)
router.register('vehiculos', VehiculoViewSet)
router.register('ordenes', OrdenTrabajoViewSet)

urlpatterns = router.urls
