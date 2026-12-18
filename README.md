# rutaSurAPI

API RESTful para "RutaSur Fleet & Service", un centro de servicios automotrices. Está hecha con
Django y Django REST Framework, conectada a MySQL, y se protege con JSON Web Tokens según el rol
de cada usuario. Es mi trabajo de la Evaluación Sumativa 4 de Programación Back End.

Autor: Benjamín Contesso.

Maneja cuatro recursos: clientes, categorías de servicio, vehículos y órdenes de trabajo. Todo se
recibe y se responde en JSON, con códigos HTTP 200, 201, 204, 400, 401, 403, 404 y 409.

## Requisitos

- Windows con PowerShell
- Python 3.10 o superior (se probó con 3.13)
- XAMPP con MySQL (en el equipo donde se desarrolló es MariaDB 10.4.32, en el puerto 3306, usuario
  root sin clave)
- Git

Como el MySQL de XAMPP es MariaDB 10.4, el proyecto usa Django 5.0.14. Las versiones 5.1 o
superiores no aceptan esa versión de MariaDB. Las versiones exactas están en requirements.txt.

## Instalación paso a paso

Todos los comandos se escriben en PowerShell.

1. Descargar o clonar el repositorio, y abrir PowerShell dentro de la carpeta del proyecto (donde
   está manage.py).

2. Crear el entorno virtual e instalar las dependencias:

        python -m venv venv
        .\venv\Scripts\Activate.ps1
        pip install -r requirements.txt

   Si PowerShell no deja activar el entorno por la política de ejecución, se puede saltar la
   activación y usar `.\venv\Scripts\python.exe` en lugar de `python` en los pasos siguientes.

3. Crear el archivo .env a partir del ejemplo:

        Copy-Item .env.example .env

   El archivo .env no se sube a Git. Hay que abrirlo y cambiar SECRET_KEY por una clave propia.
   Para generar una:

        python -c "import secrets; print(secrets.token_urlsafe(50))"

   Se copia el resultado y se deja en la línea `SECRET_KEY=` del .env. Si el MySQL tiene otra
   clave o puerto, se ajustan DB_PASSWORD y DB_PORT. Si SECRET_KEY queda vacía, el proyecto no
   arranca y avisa con un error. Las variables son SECRET_KEY, DEBUG, ALLOWED_HOSTS, DB_NAME,
   DB_USER, DB_PASSWORD, DB_HOST y DB_PORT.

4. Encender MySQL desde el panel de XAMPP (botón Start de MySQL) y comprobar que responde. La
   carpeta de binarios es la del XAMPP de cada equipo, por ejemplo C:\xampp\mysql\bin:

        $env:Path += ";C:\xampp\mysql\bin"
        mysqladmin -u root ping

   Debe responder `mysqld is alive`. Esa línea de Path vale solo para la ventana actual.

5. Crear la base de datos vacía con utf8mb4:

        mysql -u root -e "CREATE DATABASE IF NOT EXISTS rutasur_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"

6. Cargar los datos. Hay dos opciones, se elige una.

   Opción A, cargar el respaldo rutasur_backup.sql, que trae las tablas y los datos de prueba. En
   PowerShell el símbolo `<` no funciona, por eso se usa cmd:

        cmd /c "mysql -u root rutasur_db < rutasur_backup.sql"

   Opción B, crear las tablas con las migraciones y cargar los datos con el comando del proyecto
   (se puede repetir sin duplicar nada):

        python manage.py migrate
        python manage.py cargar_datos

7. Levantar el servidor:

        python manage.py runserver

   La API queda en http://127.0.0.1:8000/api/

8. Probar que responde. Este comando pide un token con el usuario admin:

        curl.exe -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" -d '{\"username\":\"admin\",\"password\":\"Admin12345!\"}'

   Si devuelve un JSON con "access" y "refresh", todo está funcionando.

## Usuarios de prueba

Los crea el comando cargar_datos y también vienen en el respaldo .sql.

- admin, clave Admin12345!, rol Administrador
- tecnico1, clave Tecnico12345!, rol Tecnico
- cliente1, clave Cliente12345!, rol Cliente, es el cliente Juan Pérez Soto
- cliente2, clave Cliente12345!, rol Cliente, es la cliente María González Rojas

Los datos precargados son 3 clientes, 3 categorías de servicio (Mantención Preventiva y Frenos
activas, Lavado Premium inactiva), 4 vehículos de distintos clientes y 6 órdenes de trabajo en los
tres estados: INGRESADA, EN_REPARACION y FINALIZADA.

## Roles

Los roles son grupos de Django, sin tablas extra.

- Administrador (o superusuario): puede hacer todo en los cuatro recursos.
- Tecnico: puede leer los cuatro recursos y crear o actualizar órdenes de trabajo. No puede eliminar
  nada ni modificar clientes, categorías o vehículos.
- Cliente: solo lectura de las categorías, de su propia ficha, de sus vehículos y de sus órdenes. Se
  reconoce porque el correo de su usuario es igual al correo del cliente. Si pide algo que es de
  otra persona recibe 404, como si no existiera. Un usuario Cliente sin correo no ve nada.
- Usuario autenticado sin grupo: recibe 403.
- Sin token: recibe 401.

## Cómo autenticarse

Primero se pide un token con usuario y clave:

    POST /api/token/

    {
      "username": "admin",
      "password": "Admin12345!"
    }

La respuesta es 200 y trae dos tokens (los largos van recortados acá):

    {
      "refresh": "eyJhbGciOiJIUzI1NiIsInR5c...",
      "access": "eyJhbGciOiJIUzI1NiIsInR5c..."
    }

El token access dura 60 minutos y se manda en cada petición en el encabezado:

    Authorization: Bearer <access>

El token refresh dura 1 día. Sirve para pedir otro access sin volver a poner la clave:

    POST /api/token/refresh/

    {
      "refresh": "eyJhbGciOiJIUzI1NiIsInR5c..."
    }

Responde 200 con un nuevo "access". Con una clave incorrecta el login responde 401 con
`{"detail": "No active account found with the given credentials"}`.

## Endpoints

Todos usan el formato JSON y aceptan GET, POST, PUT, PATCH y DELETE. Las rutas llevan barra al
final (sin ella la ruta no existe y responde 404 en JSON). La lista no tiene paginación.

- /api/clientes/ y /api/clientes/{id}/
- /api/categorias/ y /api/categorias/{id}/
- /api/vehiculos/ y /api/vehiculos/{id}/
- /api/ordenes/ y /api/ordenes/{id}/
- /api/token/ y /api/token/refresh/ (públicos)

Los ejemplos de abajo son respuestas reales de la API con los datos de prueba.

### Clientes

GET /api/clientes/1/ responde 200:

    {
      "id": 1,
      "rut": "12345678-5",
      "nombre": "Juan Pérez Soto",
      "correo": "juan.perez@correo.cl",
      "telefono": "+56912345678"
    }

POST /api/clientes/ con este cuerpo:

    {
      "rut": "11.111.111-1",
      "nombre": "Cliente Temporal",
      "correo": "Temporal@Correo.cl",
      "telefono": "+56911112222"
    }

Responde 201. El RUT se guarda sin puntos y el correo en minúsculas:

    {
      "id": 4,
      "rut": "11111111-1",
      "nombre": "Cliente Temporal",
      "correo": "temporal@correo.cl",
      "telefono": "+56911112222"
    }

PUT /api/clientes/4/ reemplaza el cliente completo (hay que mandar los campos obligatorios, por
ejemplo cambiando el nombre a "Cliente Temporal Editado") y responde 200. PATCH /api/clientes/4/ cambia solo lo que se manda, por ejemplo:

    {
      "telefono": "+56955556666"
    }

Responde 200 con el cliente completo. DELETE /api/clientes/4/ responde 204 sin cuerpo.

### Categorías de servicio

GET /api/categorias/ responde 200 con la lista (acá van las dos primeras):

    [
      {
        "id": 1,
        "nombre": "Mantención Preventiva",
        "descripcion": "Cambio de aceite, filtros y revisión general.",
        "activa": true
      },
      {
        "id": 2,
        "nombre": "Frenos",
        "descripcion": "Revisión y cambio de pastillas, discos y líquido de frenos.",
        "activa": true
      }
    ]

El filtro opcional es ?activa=true o ?activa=false. GET /api/categorias/?activa=false responde:

    [
      {
        "id": 3,
        "nombre": "Lavado Premium",
        "descripcion": "Servicio descontinuado, ya no se ofrece.",
        "activa": false
      }
    ]

Con otro valor, por ejemplo ?activa=quizas, responde 400:

    {
      "activa": "Use true o false."
    }

POST /api/categorias/ con este cuerpo (activa queda en true si no se manda):

    {
      "nombre": "Alineación Temporal",
      "descripcion": "Alineación y balanceo"
    }

Responde 201:

    {
      "id": 4,
      "nombre": "Alineación Temporal",
      "descripcion": "Alineación y balanceo",
      "activa": true
    }

PATCH /api/categorias/4/ con `{"activa": false}` la desactiva y responde 200.

### Vehículos

GET /api/vehiculos/1/ responde 200. Además del ID del propietario trae su nombre y su RUT:

    {
      "id": 1,
      "patente": "BCDF12",
      "marca": "Toyota",
      "modelo": "Yaris",
      "anio": 2018,
      "propietario": 1,
      "propietario_nombre": "Juan Pérez Soto",
      "propietario_rut": "12345678-5"
    }

POST /api/vehiculos/ para el cliente 4 (el que se creó y editó en los ejemplos de clientes) con este
cuerpo; la patente se normaliza:

    {
      "patente": "zz-99 88",
      "marca": "Kia",
      "modelo": "Rio",
      "anio": 2020,
      "propietario": 4
    }

Responde 201:

    {
      "id": 5,
      "patente": "ZZ9988",
      "marca": "Kia",
      "modelo": "Rio",
      "anio": 2020,
      "propietario": 4,
      "propietario_nombre": "Cliente Temporal Editado",
      "propietario_rut": "11111111-1"
    }

PUT /api/vehiculos/5/ reemplaza el vehículo y PATCH /api/vehiculos/5/ con `{"anio": 2022}` cambia
solo el año. Los dos responden 200.

### Órdenes de trabajo

GET /api/ordenes/1/ responde 200 con la patente del vehículo y el nombre de la categoría:

    {
      "id": 1,
      "folio": "OT-0001",
      "vehiculo": 1,
      "vehiculo_patente": "BCDF12",
      "vehiculo_marca": "Toyota",
      "categoria": 1,
      "categoria_nombre": "Mantención Preventiva",
      "diagnostico": "Ingreso para mantención de los 40.000 km.",
      "costo_total": "85000.00",
      "estado": "INGRESADA",
      "fecha_creacion": "2026-12-18T16:07:31.153916-03:00"
    }

POST /api/ordenes/ sin folio, el folio se genera solo:

    {
      "vehiculo": 5,
      "categoria": 1,
      "diagnostico": "Revisión general de rutina",
      "costo_total": "50000.00",
      "estado": "INGRESADA"
    }

Responde 201:

    {
      "id": 7,
      "folio": "OT-0007",
      "vehiculo": 5,
      "vehiculo_patente": "ZZ9988",
      "vehiculo_marca": "Kia",
      "categoria": 1,
      "categoria_nombre": "Mantención Preventiva",
      "diagnostico": "Revisión general de rutina",
      "costo_total": "50000.00",
      "estado": "INGRESADA",
      "fecha_creacion": "2026-12-18T16:14:47.402717-03:00"
    }

PATCH /api/ordenes/7/ para finalizarla:

    {
      "estado": "FINALIZADA",
      "diagnostico": "Se reemplazan pastillas y se purga el circuito."
    }

Responde 200 con la orden en estado FINALIZADA. PUT y DELETE funcionan igual que en los otros
recursos.

## Reglas de negocio y códigos de respuesta

Todos los errores de validación responden 400 con un JSON que dice qué campo falló.

- RUT: no puede tener espacios (tampoco al inicio ni al final), se le quitan los puntos, la K queda
  en mayúscula y debe tener 7 u 8 dígitos, un guion y un dígito o K. No se calcula el dígito
  verificador. Con `12.345 678-5` responde `{"rut": ["El RUT no puede contener espacios."]}` y con
  `123456785` responde `{"rut": ["RUT inválido. Formato esperado: 12345678-5."]}`.
- Correo: se guarda en minúsculas y es único.
- Unicidad después de normalizar: `12.345.678-5` cuando ya existe `12345678-5`, o
  `JUAN.PEREZ@CORREO.CL` cuando ya existe en minúsculas, o `bc-df12` cuando ya existe `BCDF12`, se
  rechazan con 400 (por ejemplo `{"rut": ["Ya existe un cliente con este RUT."]}`).
- Patente: se quitan espacios y guiones, se pasa a mayúsculas, solo puede tener letras y números y
  debe tener al menos 6 caracteres. Con `AB12` responde `{"patente": ["La patente debe tener al
  menos 6 caracteres alfanuméricos."]}`. Nota: la escala de evaluación dice mínimo 5 y el
  enunciado dice 6. Se implementó 6, que cumple las dos cosas para una patente chilena válida.
- Año del vehículo: entre 1960 y 2027, ambos incluidos. Fuera de eso responde `{"anio": ["El año
  debe estar entre 1960 y 2027."]}`.
- Costo total de la orden: mayor que 0. Con 0 o un número negativo responde `{"costo_total": ["El
  costo total debe ser mayor a 0."]}`.
- Categoría inactiva: no se puede crear ni actualizar una orden asociada a una categoría con
  activa=false, ni siquiera para cambiar solo el estado. Responde `{"categoria": ["La categoría de
  servicio está inactiva y no admite órdenes."]}`. En los datos de prueba la orden OT-0006 usa la
  categoría inactiva, así que un PATCH de su estado da 400.
- Cierre de orden: no se puede guardar una orden en estado FINALIZADA si el diagnóstico tiene menos
  de 15 caracteres (sin contar los espacios de los extremos). También vale para un PATCH que solo
  manda el estado: se revisa el diagnóstico que ya tenía guardado. Responde `{"diagnostico": ["Para
  finalizar la orden el diagnóstico debe tener al menos 15 caracteres."]}`.
- Folio: es opcional al crear. Si no viene se genera con el formato OT-0001, OT-0002 y así. Si
  viene, debe ser único.
- Los campos de texto solo aceptan texto: un número, una lista o un null se rechazan con 400.

Códigos que usa la API:

- 200 para consultas, PUT y PATCH correctos.
- 201 al crear.
- 204 al eliminar, sin cuerpo.
- 400 por datos inválidos o campos que faltan.
- 401 si no hay token o el token no sirve.
- 403 si el rol no tiene permiso para esa acción.
- 404 si el registro no existe, si es de otra persona (rol Cliente) o si la ruta no existe.
- 405 si el método no corresponde a la ruta (por ejemplo, POST sobre un registro puntual).
- 406 si se pide un formato que no sea JSON en el encabezado Accept.
- 415 si el cuerpo no se manda como application/json.
- 409 al eliminar algo que tiene órdenes asociadas (ForeignKey con PROTECT): un cliente cuyos
  vehículos tienen órdenes, un vehículo con órdenes o una categoría con órdenes. Responde
  `{"detail": "No se puede eliminar: el registro está siendo usado por otros datos (órdenes
  asociadas)."}`.

Ejemplos de errores reales: sin token, GET /api/clientes/ responde 401 con
`{"detail": "Las credenciales de autenticación no se proveyeron."}`. Con el usuario tecnico1,
DELETE /api/clientes/1/ responde 403 con `{"detail": "Usted no tiene permiso para realizar esta
acción."}`. Con cliente1, GET /api/vehiculos/4/ (de otro cliente) responde 404, y GET
/api/clientes/9999/ responde 404 con `{"detail": "No Cliente matches the given query."}`.

Las relaciones son: un Vehiculo pertenece a un Cliente (ForeignKey con CASCADE, related_name
"vehiculos") y una OrdenTrabajo pertenece a un Vehiculo y a una CategoriaServicio (ForeignKey con
PROTECT, related_name "ordenes").

## Pruebas automáticas

Están en taller/tests.py. Cubren el CRUD de las cuatro tablas, cada validación al crear y al
actualizar con PATCH, los 404 y 409, los permisos de los tres roles, el acceso sin token, el filtro
de categorías, el folio automático y que ninguna respuesta sea HTML. Corren contra MySQL, en una
base temporal llamada test_rutasur_db que Django crea y borra solo (el usuario de MySQL necesita
permiso para crear bases):

    python manage.py test

## Colección de pruebas de la API

En la carpeta postman/ hay dos archivos con las mismas peticiones:

- rutaSurAPI.postman_collection.json, para importar en Postman.
- rutaSurAPI.thunder_collection.json, para importar en la extensión Thunder Client de VS Code
  (pestaña Collections, menú Import). Junto a ella va rutaSurAPI.thunder_environment.json, que se
  importa en la pestaña Env y trae las variables (base_url y los tokens).

La colección de Postman trae las variables dentro. No hay que configurar nada más que tener el
servidor levantado y los datos de prueba cargados. La primera carpeta es el login, que guarda los
tokens solos. Incluyen los casos de CRUD exitoso en las cuatro tablas (200, 201 y 204), un 400 por
cada regla de validación, los 404 por ID inexistente, los 401 y 403 de los roles y el 409. Cada
petición tiene su prueba del código esperado. Lo que crean, lo borran, así que se pueden correr
varias veces seguidas.

Para correr la colección de Postman desde la terminal, con el servidor levantado:

    npx newman run postman/rutaSurAPI.postman_collection.json

## Estructura de carpetas

    rutaSurAPI/                  carpeta del repositorio
      manage.py
      requirements.txt           dependencias con versión fija
      .env.example               ejemplo de variables de entorno (el .env real no se sube)
      .gitignore
      rutasur_backup.sql         respaldo de MySQL con tablas y datos de prueba
      postman/                   colecciones de Postman y Thunder Client
      rutaSurAPI/                configuración del proyecto
        settings.py              MySQL, variables de entorno, DRF y JWT
        urls.py                  rutas principales y login
      taller/                    la app
        models.py                Cliente, CategoriaServicio, Vehiculo y OrdenTrabajo
        serializers.py           validaciones y campos de lectura
        views.py                 los cuatro ModelViewSet
        urls.py                  el router de /api/
        permissions.py           permisos por rol
        errores.py               respuestas de error en JSON
        admin.py                 modelos registrados en el admin
        tests.py                 pruebas automáticas
        migrations/              migraciones incluidas
        management/commands/
          cargar_datos.py        carga los datos y usuarios de prueba
