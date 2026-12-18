from rest_framework import viewsets
from rest_framework.exceptions import ValidationError

from .models import CategoriaServicio, Cliente, OrdenTrabajo, Vehiculo
from .permissions import PermisoPorRol, rol_de
from .serializers import (CategoriaServicioSerializer, ClienteSerializer,
                          OrdenTrabajoSerializer, VehiculoSerializer)


class BaseViewSet(viewsets.ModelViewSet):
    permission_classes = [PermisoPorRol]
    recurso = ''
    # Ruta desde el modelo hasta el correo del cliente dueño (para el rol Cliente)
    campo_correo = None

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        # El rol Cliente solo ve lo suyo (lo ajeno responde 404)
        if self.campo_correo and rol_de(user) == 'Cliente':
            if not user.email:
                return queryset.none()
            return queryset.filter(**{f'{self.campo_correo}__iexact': user.email})
        return queryset


class ClienteViewSet(BaseViewSet):
    queryset = Cliente.objects.all()
    serializer_class = ClienteSerializer
    recurso = 'clientes'
    campo_correo = 'correo'


class CategoriaServicioViewSet(BaseViewSet):
    queryset = CategoriaServicio.objects.all()
    serializer_class = CategoriaServicioSerializer
    recurso = 'categorias'

    def get_queryset(self):
        queryset = super().get_queryset()
        activa = self.request.query_params.get('activa')
        if activa is not None and self.action == 'list':
            if activa.lower() not in ('true', 'false'):
                raise ValidationError({'activa': 'Use true o false.'})
            queryset = queryset.filter(activa=activa.lower() == 'true')
        return queryset


class VehiculoViewSet(BaseViewSet):
    queryset = Vehiculo.objects.select_related('propietario')
    serializer_class = VehiculoSerializer
    recurso = 'vehiculos'
    campo_correo = 'propietario__correo'


class OrdenTrabajoViewSet(BaseViewSet):
    queryset = OrdenTrabajo.objects.select_related('vehiculo', 'categoria')
    serializer_class = OrdenTrabajoSerializer
    recurso = 'ordenes'
    campo_correo = 'vehiculo__propietario__correo'
