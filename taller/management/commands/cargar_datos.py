"""Carga los datos de prueba. Se puede ejecutar varias veces sin duplicar."""
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from taller.models import CategoriaServicio, Cliente, OrdenTrabajo, Vehiculo

# Usuarios de prueba: (usuario, clave, grupo, correo)
USUARIOS = [
    ('admin', 'Admin12345!', 'Administrador', 'admin@rutasur.cl'),
    ('tecnico1', 'Tecnico12345!', 'Tecnico', 'tecnico1@rutasur.cl'),
    ('cliente1', 'Cliente12345!', 'Cliente', 'juan.perez@correo.cl'),
    ('cliente2', 'Cliente12345!', 'Cliente', 'maria.gonzalez@correo.cl'),
]

CLIENTES = [
    ('12345678-5', 'Juan Pérez Soto', 'juan.perez@correo.cl', '+56912345678'),
    ('9876543-3', 'María González Rojas', 'maria.gonzalez@correo.cl', '+56987654321'),
    ('15234567-4', 'Pedro Muñoz Araya', 'pedro.munoz@correo.cl', '+56955512345'),
]

CATEGORIAS = [
    ('Mantención Preventiva', 'Cambio de aceite, filtros y revisión general.', True),
    ('Frenos', 'Revisión y cambio de pastillas, discos y líquido de frenos.', True),
    ('Lavado Premium', 'Servicio descontinuado, ya no se ofrece.', False),
]

# (patente, marca, modelo, año, rut del propietario)
VEHICULOS = [
    ('BCDF12', 'Toyota', 'Yaris', 2018, '12345678-5'),
    ('GHJK34', 'Chevrolet', 'Sail', 2015, '12345678-5'),
    ('AB1234', 'Hyundai', 'Accent', 2012, '9876543-3'),
    ('PQRS56', 'Kia', 'Morning', 2020, '15234567-4'),
]

# (folio, patente, categoría, diagnóstico, costo, estado)
ORDENES = [
    ('OT-0001', 'BCDF12', 'Mantención Preventiva', 'Ingreso para mantención de los 40.000 km.', 85000, 'INGRESADA'),
    ('OT-0002', 'GHJK34', 'Frenos', 'Ruido al frenar, se revisan pastillas.', 62000, 'INGRESADA'),
    ('OT-0003', 'AB1234', 'Frenos', 'Pastillas gastadas, se cambian y se rectifican discos.', 120000, 'EN_REPARACION'),
    ('OT-0004', 'PQRS56', 'Mantención Preventiva', 'Cambio de aceite y filtro de aire en proceso.', 70000, 'EN_REPARACION'),
    ('OT-0005', 'BCDF12', 'Frenos', 'Cambio de líquido de frenos y purga completa del sistema.', 45000, 'FINALIZADA'),
    ('OT-0006', 'AB1234', 'Lavado Premium', 'Lavado y encerado completo realizado sin observaciones.', 30000, 'FINALIZADA'),
]


class Command(BaseCommand):
    help = 'Carga grupos, usuarios y datos de prueba (se puede repetir sin duplicar).'

    def handle(self, *args, **options):
        for nombre in ('Administrador', 'Tecnico', 'Cliente'):
            Group.objects.get_or_create(name=nombre)

        for usuario, clave, grupo, correo in USUARIOS:
            user, _ = User.objects.get_or_create(username=usuario)
            user.email = correo
            user.is_staff = grupo == 'Administrador'
            user.is_superuser = grupo == 'Administrador'
            user.set_password(clave)
            user.save()
            user.groups.set([Group.objects.get(name=grupo)])

        for rut, nombre, correo, telefono in CLIENTES:
            # Si alguien cambió el RUT o el correo de un cliente de prueba, se busca por el otro
            cliente = (Cliente.objects.filter(rut=rut).first()
                       or Cliente.objects.filter(correo=correo).first() or Cliente())
            cliente.rut, cliente.nombre, cliente.correo, cliente.telefono = rut, nombre, correo, telefono
            cliente.save()

        for nombre, descripcion, activa in CATEGORIAS:
            CategoriaServicio.objects.update_or_create(
                nombre=nombre, defaults={'descripcion': descripcion, 'activa': activa})

        for patente, marca, modelo, anio, rut in VEHICULOS:
            Vehiculo.objects.update_or_create(
                patente=patente,
                defaults={'marca': marca, 'modelo': modelo, 'anio': anio,
                          'propietario': Cliente.objects.get(rut=rut)})

        for folio, patente, categoria, diagnostico, costo, estado in ORDENES:
            OrdenTrabajo.objects.update_or_create(
                folio=folio,
                defaults={'vehiculo': Vehiculo.objects.get(patente=patente),
                          'categoria': CategoriaServicio.objects.get(nombre=categoria),
                          'diagnostico': diagnostico, 'costo_total': costo, 'estado': estado})

        self.stdout.write(self.style.SUCCESS(
            f'Datos cargados: {Cliente.objects.count()} clientes, '
            f'{CategoriaServicio.objects.count()} categorías, '
            f'{Vehiculo.objects.count()} vehículos, {OrdenTrabajo.objects.count()} órdenes.'))
