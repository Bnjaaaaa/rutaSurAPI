from rest_framework.permissions import SAFE_METHODS, BasePermission


def rol_de(user):
    """Devuelve el rol más alto del usuario: Administrador, Tecnico, Cliente o None."""
    if user.is_superuser:
        return 'Administrador'
    grupos = set(user.groups.values_list('name', flat=True))
    for rol in ('Administrador', 'Tecnico', 'Cliente'):
        if rol in grupos:
            return rol
    return None


class PermisoPorRol(BasePermission):
    """Administrador: todo. Tecnico: lee todo y crea/edita órdenes. Cliente: solo lectura."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        rol = rol_de(request.user)
        if rol == 'Administrador':
            return True
        if request.method in SAFE_METHODS:
            return rol in ('Tecnico', 'Cliente')
        if rol == 'Tecnico':
            return getattr(view, 'recurso', '') == 'ordenes' and request.method in ('POST', 'PUT', 'PATCH')
        return False
