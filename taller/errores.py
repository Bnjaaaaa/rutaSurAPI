"""Manejo de errores: todo se responde en JSON, nunca HTML."""
import logging

from django.db import DataError, IntegrityError
from django.db.models import ProtectedError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger('django.request')


def manejador_excepciones(exc, context):
    # Borrar algo con relaciones PROTECT -> 409 Conflict
    if isinstance(exc, ProtectedError):
        return Response(
            {'detail': 'No se puede eliminar: el registro está siendo usado por otros datos (órdenes asociadas).'},
            status=status.HTTP_409_CONFLICT,
        )
    # Red de seguridad: un dato que la BD rechaza es un error del cliente, no un 500
    if isinstance(exc, (IntegrityError, DataError)):
        return Response(
            {'detail': 'Los datos enviados no son válidos o ya existen.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return exception_handler(exc, context)


# csrf_exempt: sin esto, un PUT/DELETE a una ruta inexistente daría 403 en HTML
@csrf_exempt
def no_encontrado(request, *args, **kwargs):
    return JsonResponse({'detail': 'Ruta no encontrada.'}, status=404)


def error_servidor(request, *args, **kwargs):
    return JsonResponse({'detail': 'Error interno del servidor.'}, status=500)


class ErroresJsonMiddleware:
    """Si una vista falla sin control, responde JSON también con DEBUG=True."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        logger.exception('Error no controlado en %s', request.path)
        return error_servidor(request)


def fallo_csrf(request, reason=''):
    return JsonResponse({'detail': 'Verificación CSRF fallida.'}, status=403)
