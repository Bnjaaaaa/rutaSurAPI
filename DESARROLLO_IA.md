# Registro de Desarrollo y Uso de IA — rutaSurAPI

**Asignatura:** Programación Back End — Evaluación Sumativa 4  
**Autor y desarrollador:** Benjamín Contesso

---

## 1. Autoría y desarrollo principal

El diseño, la arquitectura y la implementación principal de **rutaSurAPI** fueron realizados por mí aplicando los contenidos vistos en clases con **Django 5.0**, **Django REST Framework**, **SimpleJWT** y **MySQL (XAMPP / MariaDB 10.4 con PyMySQL)**.

Mi trabajo directo abarcó:

- **Diseño del modelo de datos y relaciones (`taller/models.py`):** definición de las entidades `Cliente`, `CategoriaServicio`, `Vehiculo` y `OrdenTrabajo`, configurando eliminación en cascada (`CASCADE`) para vehículos de un cliente y protección referencial (`PROTECT`) con respuesta `409 Conflict` cuando existen órdenes de trabajo asociadas.
- **Lógica de negocio y validaciones (`taller/serializers.py`):** implementación con `ModelSerializer` de la normalización y unicidad de RUT, correo y patente; validación de rangos de año (1960–2027) y costo mayor a cero; bloqueo de órdenes sobre categorías inactivas; exigencia de diagnóstico mínimo de 15 caracteres al finalizar una orden (tanto en `POST`/`PUT` como en `PATCH`); y generación automática de folios correlativos (`OT-XXXX`).
- **Endpoints, filtros y control de acceso por roles (`taller/views.py`, `taller/permissions.py`, `taller/urls.py`):** construcción de los `ModelViewSet` conectados mediante `DefaultRouter`, filtro `?activa=true|false` en categorías y sistema de permisos basado en grupos de Django (`Administrador`, `Tecnico` y `Cliente`), aislando el `queryset` del rol `Cliente` para que solo consulte sus propios registros y reciba `404` ante recursos ajenos.
- **Configuración de base de datos, entorno y respaldo (`settings.py`, `cargar_datos.py`, `rutasur_backup.sql`):** conexión a MySQL en XAMPP cuidando la compatibilidad con MariaDB 10.4 (`Django 5.0.14`) y codificación `utf8mb4`, externalización de variables sensibles en `.env`, creación del comando idempotente de carga inicial y generación del respaldo SQL.
- **Pruebas funcionales y ajuste de entorno:** levantamiento local del servicio, validación manual de flujos de autenticación JWT y permisos por rol en **Thunder Client**, y detección/corrección del formato de importación en el archivo de variables de entorno (`rutaSurAPI.thunder_environment.json`).

---

## 2. Rol de la IA como herramienta de apoyo

Durante el cierre del proyecto utilicé **Claude Code** únicamente como asistente de apoyo técnico y productividad, bajo mi supervisión y validación en cada cambio. Su uso se acotó a:

- **Revisión de casos borde y endurecimiento de errores (`taller/errores.py`):** apoyo para verificar que cualquier excepción o entrada malformada (rutas inexistentes con `PUT`/`DELETE`, errores de integridad o valores extremos) respondiera siempre en formato JSON y nunca con páginas HTML de Django.
- **Ampliación de pruebas automatizadas y colecciones (`taller/tests.py`, `postman/`):** asistencia para acelerar la escritura de casos repetitivos en la batería de pruebas unitarias y estructurar las peticiones exportables para Postman y Thunder Client a partir de los endpoints y datos de prueba definidos por mí.
- **Redacción de documentación y flujo con Git:** apoyo para ordenar y dar formato al `README.md` y agilizar los commits al subir el repositorio.
- **Apoyo en la grabación del video demostrativo:** asistencia para organizar el guion de presentación y apoyar la captura de pantalla durante la demostración de los endpoints, siendo la locución y explicación técnica realizadas por mí.

Toda decisión de diseño, regla de negocio y fragmento incorporado fue revisado, probado localmente y aprobado por mí antes de integrarse al proyecto.

---

## 3. Medidas de seguridad aplicadas

- **Protección de credenciales:** `SECRET_KEY` y parámetros de conexión a MySQL se leen desde `.env` (excluido en `.gitignore`). El repositorio solo incluye `.env.example` como plantilla y el proyecto exige que `SECRET_KEY` esté definida para iniciar.
- **Autenticación obligatoria con JWT:** todos los endpoints de negocio exigen un token Bearer válido (`IsAuthenticated` por defecto), dejando públicos únicamente `/api/token/` y `/api/token/refresh/`.
- **Autorización por rol y aislamiento de datos:** separación estricta de privilegios entre `Administrador`, `Tecnico` y `Cliente`, evitando exposición de datos de otros clientes (prevención de IDOR devolviendo `404`).
- **Normalización y validación estricta de entradas:** limpieza y estandarización previa de RUT, correo y patente antes de comprobar duplicados, rechazo de tipos de datos inválidos en campos de texto y respuestas controladas en JSON sin filtrar trazas internas del servidor.

---

## 4. Verificación de funcionamiento

- **Suite automatizada (`python manage.py test`):** 116 pruebas ejecutadas directamente contra MySQL (`utf8mb4`), verificando CRUD completo, permisos de los tres roles, códigos HTTP (`200`, `201`, `204`, `400`, `401`, `403`, `404`, `409`) y respuestas estrictamente en JSON.
- **Colecciones en Thunder Client y Postman:** ejecución completa y repetible de los flujos de login JWT, operaciones por rol y validaciones de negocio sin errores, limpiando los registros temporales creados durante las pruebas.
