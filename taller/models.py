from django.db import models


class Cliente(models.Model):
    rut = models.CharField(max_length=12, unique=True)
    nombre = models.CharField(max_length=100)
    correo = models.EmailField(max_length=100, unique=True)
    telefono = models.CharField(max_length=20)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.nombre} ({self.rut})'


class CategoriaServicio(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.TextField(max_length=2000, blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.nombre


class Vehiculo(models.Model):
    patente = models.CharField(max_length=10, unique=True)
    marca = models.CharField(max_length=50)
    modelo = models.CharField(max_length=50)
    anio = models.IntegerField()
    # Si se borra el cliente se borran sus vehículos
    propietario = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name='vehiculos')

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.patente} - {self.marca} {self.modelo}'


class OrdenTrabajo(models.Model):
    INGRESADA = 'INGRESADA'
    EN_REPARACION = 'EN_REPARACION'
    FINALIZADA = 'FINALIZADA'
    ESTADOS = [
        (INGRESADA, 'Ingresada'),
        (EN_REPARACION, 'En reparación'),
        (FINALIZADA, 'Finalizada'),
    ]

    folio = models.CharField(max_length=20, unique=True)
    # PROTECT: no se puede borrar un vehículo ni una categoría que tenga órdenes
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.PROTECT, related_name='ordenes')
    categoria = models.ForeignKey(CategoriaServicio, on_delete=models.PROTECT, related_name='ordenes')
    diagnostico = models.TextField(max_length=2000, blank=True)
    costo_total = models.DecimalField(max_digits=10, decimal_places=2)
    estado = models.CharField(max_length=15, choices=ESTADOS, default=INGRESADA)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.folio} - {self.estado}'
