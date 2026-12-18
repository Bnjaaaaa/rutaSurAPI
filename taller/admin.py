from django.contrib import admin

from .models import CategoriaServicio, Cliente, OrdenTrabajo, Vehiculo


class ClienteAdmin(admin.ModelAdmin):
    list_display = ('id', 'rut', 'nombre', 'correo', 'telefono')


class CategoriaServicioAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'activa')


class VehiculoAdmin(admin.ModelAdmin):
    list_display = ('id', 'patente', 'marca', 'modelo', 'anio', 'propietario')


class OrdenTrabajoAdmin(admin.ModelAdmin):
    list_display = ('id', 'folio', 'vehiculo', 'categoria', 'estado', 'costo_total', 'fecha_creacion')


admin.site.register(Cliente, ClienteAdmin)
admin.site.register(CategoriaServicio, CategoriaServicioAdmin)
admin.site.register(Vehiculo, VehiculoAdmin)
admin.site.register(OrdenTrabajo, OrdenTrabajoAdmin)
