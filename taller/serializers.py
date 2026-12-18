import re

from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import CategoriaServicio, Cliente, OrdenTrabajo, Vehiculo


def verificar_unico(modelo, campo, valor, instancia, mensaje):
    """Busca duplicados con el valor ya normalizado (sin importar mayúsculas)."""
    existentes = modelo.objects.filter(**{f'{campo}__iexact': valor})
    if instancia is not None:
        existentes = existentes.exclude(pk=instancia.pk)
    if existentes.exists():
        raise serializers.ValidationError(mensaje)


class SerializerEstricto(serializers.ModelSerializer):
    """Los campos de texto solo aceptan texto (no números, listas ni objetos)."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            for nombre, campo in self.fields.items():
                valor = data.get(nombre)
                if isinstance(valor, str):
                    try:
                        valor.encode('utf-8')
                    except UnicodeEncodeError:
                        raise serializers.ValidationError({nombre: ['Texto no válido.']})
                if (isinstance(campo, serializers.CharField) and not campo.read_only
                        and valor is not None and not isinstance(valor, str)):
                    raise serializers.ValidationError({nombre: ['Debe ser un texto.']})
        return super().to_internal_value(data)


class ClienteSerializer(SerializerEstricto):
    # trim_whitespace=False: así un espacio al inicio o al final se rechaza
    rut = serializers.CharField(trim_whitespace=False)

    class Meta:
        model = Cliente
        fields = ['id', 'rut', 'nombre', 'correo', 'telefono']
        extra_kwargs = {'correo': {'validators': []}}

    def validate_rut(self, value):
        if value != ''.join(value.split()):
            raise serializers.ValidationError('El RUT no puede contener espacios.')
        rut = value.replace('.', '').upper()
        if not re.fullmatch(r'[0-9]{7,8}-[0-9K]', rut):
            raise serializers.ValidationError('RUT inválido. Formato esperado: 12345678-5.')
        verificar_unico(Cliente, 'rut', rut, self.instance, 'Ya existe un cliente con este RUT.')
        return rut

    def validate_correo(self, value):
        correo = value.lower()
        verificar_unico(Cliente, 'correo', correo, self.instance, 'Ya existe un cliente con este correo.')
        return correo


class CategoriaServicioSerializer(SerializerEstricto):
    class Meta:
        model = CategoriaServicio
        fields = ['id', 'nombre', 'descripcion', 'activa']
        extra_kwargs = {'nombre': {'validators': []}}

    def validate_nombre(self, value):
        verificar_unico(CategoriaServicio, 'nombre', value, self.instance,
                        'Ya existe una categoría con este nombre.')
        return value


class VehiculoSerializer(SerializerEstricto):
    # Campos de solo lectura con datos legibles del propietario
    propietario_nombre = serializers.CharField(source='propietario.nombre', read_only=True)
    propietario_rut = serializers.CharField(source='propietario.rut', read_only=True)

    class Meta:
        model = Vehiculo
        fields = ['id', 'patente', 'marca', 'modelo', 'anio', 'propietario',
                  'propietario_nombre', 'propietario_rut']
        extra_kwargs = {'patente': {'validators': [], 'max_length': None}}

    def validate_patente(self, value):
        patente = value.replace(' ', '').replace('-', '')
        if not re.fullmatch(r'[A-Za-z0-9]+', patente):
            raise serializers.ValidationError('La patente solo puede tener letras y números.')
        patente = patente.upper()
        if len(patente) < 6:
            raise serializers.ValidationError('La patente debe tener al menos 6 caracteres alfanuméricos.')
        if len(patente) > 10:
            raise serializers.ValidationError('La patente no puede tener más de 10 caracteres.')
        verificar_unico(Vehiculo, 'patente', patente, self.instance, 'Ya existe un vehículo con esta patente.')
        return patente

    def validate_anio(self, value):
        if value < 1960 or value > 2027:
            raise serializers.ValidationError('El año debe estar entre 1960 y 2027.')
        return value


class OrdenTrabajoSerializer(SerializerEstricto):
    vehiculo_patente = serializers.CharField(source='vehiculo.patente', read_only=True)
    vehiculo_marca = serializers.CharField(source='vehiculo.marca', read_only=True)
    categoria_nombre = serializers.CharField(source='categoria.nombre', read_only=True)

    class Meta:
        model = OrdenTrabajo
        fields = ['id', 'folio', 'vehiculo', 'vehiculo_patente', 'vehiculo_marca',
                  'categoria', 'categoria_nombre', 'diagnostico', 'costo_total',
                  'estado', 'fecha_creacion']
        read_only_fields = ['fecha_creacion']
        # El folio es opcional: si no viene se genera (OT-0001, OT-0002...)
        extra_kwargs = {'folio': {'validators': [], 'required': False}}

    def validate_folio(self, value):
        verificar_unico(OrdenTrabajo, 'folio', value, self.instance, 'Ya existe una orden con este folio.')
        return value

    def validate_costo_total(self, value):
        if value <= 0:
            raise serializers.ValidationError('El costo total debe ser mayor a 0.')
        return value

    def validate(self, data):
        # En PATCH algunos campos no vienen: se toman de la orden existente
        orden = self.instance
        categoria = data.get('categoria', orden.categoria if orden else None)
        estado = data.get('estado', orden.estado if orden else OrdenTrabajo.INGRESADA)
        diagnostico = data.get('diagnostico', orden.diagnostico if orden else '')

        if categoria is not None and not categoria.activa:
            raise serializers.ValidationError(
                {'categoria': 'La categoría de servicio está inactiva y no admite órdenes.'})
        if estado == OrdenTrabajo.FINALIZADA and len(diagnostico.strip()) < 15:
            raise serializers.ValidationError(
                {'diagnostico': 'Para finalizar la orden el diagnóstico debe tener al menos 15 caracteres.'})
        return data

    def create(self, validated_data):
        if validated_data.get('folio'):
            return super().create(validated_data)
        # Folio automático: si dos peticiones eligen el mismo a la vez, se reintenta con el siguiente
        for intento in range(30):
            n = OrdenTrabajo.objects.count() + 1 + intento
            while OrdenTrabajo.objects.filter(folio__iexact=f'OT-{n:04d}').exists():
                n += 1
            validated_data['folio'] = f'OT-{n:04d}'
            try:
                with transaction.atomic():
                    return super().create(validated_data)
            except IntegrityError:
                continue
        raise IntegrityError('No se pudo generar un folio libre.')
