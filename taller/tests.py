from io import StringIO
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from .models import CategoriaServicio, Cliente, OrdenTrabajo, Vehiculo

DIAG_OK = 'Diagnóstico completo del vehículo.'


class BaseTest(APITestCase):
    """Carga los datos de prueba una vez y deja helpers para autenticar."""

    @classmethod
    def setUpTestData(cls):
        call_command('cargar_datos', verbosity=0)
        cls.admin = User.objects.get(username='admin')
        cls.tecnico = User.objects.get(username='tecnico1')
        cls.cliente1 = User.objects.get(username='cliente1')
        cls.cliente2 = User.objects.get(username='cliente2')
        cls.sin_grupo = User.objects.create_user('singrupo', 'x@correo.cl', 'Clave12345!')
        cls.cat_activa = CategoriaServicio.objects.get(nombre='Frenos')
        cls.cat_inactiva = CategoriaServicio.objects.get(nombre='Lavado Premium')

    def entrar(self, user):
        self.client.force_authenticate(user=user)

    def verificar_json(self, resp):
        self.assertTrue(resp['Content-Type'].startswith('application/json'), resp['Content-Type'])

    def orden_datos(self, **extra):
        datos = {
            'vehiculo': Vehiculo.objects.get(patente='BCDF12').id,
            'categoria': self.cat_activa.id,
            'diagnostico': DIAG_OK,
            'costo_total': '50000.00',
            'estado': 'INGRESADA',
        }
        datos.update(extra)
        return datos

    def vehiculo_datos(self, **extra):
        datos = {'patente': 'ZZZZ99', 'marca': 'Ford', 'modelo': 'Fiesta', 'anio': 2019,
                 'propietario': Cliente.objects.get(rut='12345678-5').id}
        datos.update(extra)
        return datos

    def cliente_datos(self, **extra):
        datos = {'rut': '11111111-1', 'nombre': 'Ana Torres', 'correo': 'ana@correo.cl',
                 'telefono': '+56911112222'}
        datos.update(extra)
        return datos


class DatosPruebaTest(BaseTest):
    def test_cantidades(self):
        self.assertEqual(Cliente.objects.count(), 3)
        self.assertEqual(CategoriaServicio.objects.count(), 3)
        self.assertEqual(CategoriaServicio.objects.filter(activa=False).count(), 1)
        self.assertEqual(Vehiculo.objects.count(), 4)
        self.assertEqual(OrdenTrabajo.objects.count(), 6)
        estados = set(OrdenTrabajo.objects.values_list('estado', flat=True))
        self.assertEqual(estados, {'INGRESADA', 'EN_REPARACION', 'FINALIZADA'})

    def test_cargar_datos_no_duplica(self):
        call_command('cargar_datos', verbosity=0)
        call_command('cargar_datos', verbosity=0)
        self.assertEqual(Cliente.objects.count(), 3)
        self.assertEqual(Vehiculo.objects.count(), 4)
        self.assertEqual(OrdenTrabajo.objects.count(), 6)
        self.assertEqual(User.objects.count(), 5)


class AutenticacionTest(BaseTest):
    def test_login_y_uso_del_token(self):
        resp = self.client.post('/api/token/', {'username': 'admin', 'password': 'Admin12345!'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.json())
        self.assertIn('refresh', resp.json())
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + resp.json()['access'])
        self.assertEqual(self.client.get('/api/clientes/').status_code, 200)

    def test_refresh(self):
        resp = self.client.post('/api/token/', {'username': 'admin', 'password': 'Admin12345!'}, format='json')
        resp2 = self.client.post('/api/token/refresh/', {'refresh': resp.json()['refresh']}, format='json')
        self.assertEqual(resp2.status_code, 200)
        self.assertIn('access', resp2.json())

    def test_login_incorrecto(self):
        resp = self.client.post('/api/token/', {'username': 'admin', 'password': 'mala'}, format='json')
        self.assertEqual(resp.status_code, 401)
        self.verificar_json(resp)

    def test_sin_token_401(self):
        for ruta in ('clientes', 'categorias', 'vehiculos', 'ordenes'):
            resp = self.client.get(f'/api/{ruta}/')
            self.assertEqual(resp.status_code, 401, ruta)
            self.verificar_json(resp)

    def test_token_invalido_401(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer esto.no.es.un.token')
        resp = self.client.get('/api/clientes/')
        self.assertEqual(resp.status_code, 401)
        self.verificar_json(resp)

    def test_header_authorization_roto_401(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer')
        self.assertEqual(self.client.get('/api/clientes/').status_code, 401)


class ClienteCrudTest(BaseTest):
    def setUp(self):
        self.entrar(self.admin)

    def test_listar_y_detalle(self):
        resp = self.client.get('/api/clientes/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 3)
        self.verificar_json(resp)
        pk = Cliente.objects.get(rut='12345678-5').id
        self.assertEqual(self.client.get(f'/api/clientes/{pk}/').json()['nombre'], 'Juan Pérez Soto')

    def test_crear_normaliza_rut_y_correo(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(rut='11.111.111-1', correo='ANA@Correo.CL'),
                                format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['rut'], '11111111-1')
        self.assertEqual(resp.json()['correo'], 'ana@correo.cl')

    def test_rut_k_en_mayuscula(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(rut='7.654.321-k'), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['rut'], '7654321-K')

    def test_put_y_patch(self):
        pk = Cliente.objects.get(rut='15234567-4').id
        resp = self.client.put(f'/api/clientes/{pk}/',
                               self.cliente_datos(rut='15234567-4', correo='pedro.munoz@correo.cl'), format='json')
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.patch(f'/api/clientes/{pk}/', {'telefono': '+56900000000'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['telefono'], '+56900000000')

    def test_put_mismo_rut_y_correo_no_choca_consigo_mismo(self):
        c = Cliente.objects.get(rut='12345678-5')
        resp = self.client.put(f'/api/clientes/{c.id}/', {'rut': '12.345.678-5', 'nombre': 'Juan',
                                                         'correo': 'JUAN.PEREZ@correo.cl', 'telefono': '1'},
                               format='json')
        self.assertEqual(resp.status_code, 200, resp.content)

    def test_eliminar_sin_ordenes(self):
        pk = self.client.post('/api/clientes/', self.cliente_datos(), format='json').json()['id']
        self.assertEqual(self.client.delete(f'/api/clientes/{pk}/').status_code, 204)
        self.assertEqual(self.client.get(f'/api/clientes/{pk}/').status_code, 404)

    def test_eliminar_con_ordenes_409(self):
        pk = Cliente.objects.get(rut='12345678-5').id
        resp = self.client.delete(f'/api/clientes/{pk}/')
        self.assertEqual(resp.status_code, 409)
        self.verificar_json(resp)
        self.assertTrue(Cliente.objects.filter(pk=pk).exists())

    def test_eliminar_cliente_borra_sus_vehiculos(self):
        # cliente3 tiene un vehículo con órdenes; uno nuevo sin órdenes se borra en cascada
        pk = self.client.post('/api/clientes/', self.cliente_datos(), format='json').json()['id']
        self.client.post('/api/vehiculos/', self.vehiculo_datos(propietario=pk), format='json')
        self.assertEqual(self.client.delete(f'/api/clientes/{pk}/').status_code, 204)
        self.assertFalse(Vehiculo.objects.filter(patente='ZZZZ99').exists())

    def test_rut_invalidos(self):
        malos = ['', '12345678', '1234567-', '12 345 678-5', ' 12345678-5', '12345678-5 ', '12345678 -5',
                 '123456-5', '123456789-5', 'ABCDEFGH-5', '12345678-X', '12345678--5', '12345678-55',
                 '1234\t5678-5']
        for rut in malos:
            resp = self.client.post('/api/clientes/', self.cliente_datos(rut=rut), format='json')
            self.assertEqual(resp.status_code, 400, repr(rut))
            self.assertIn('rut', resp.json(), repr(rut))
        self.assertEqual(Cliente.objects.count(), 3)

    def test_rut_duplicado_otros_formatos_crear(self):
        for rut in ('12.345.678-5', '12345678-5', '12.345.678-5'):
            resp = self.client.post('/api/clientes/', self.cliente_datos(rut=rut), format='json')
            self.assertEqual(resp.status_code, 400, rut)
        self.client.post('/api/clientes/', self.cliente_datos(rut='7654321-K'), format='json')
        resp = self.client.post('/api/clientes/', self.cliente_datos(rut='7.654.321-k', correo='otro@correo.cl'),
                                format='json')
        self.assertEqual(resp.status_code, 400)

    def test_rut_duplicado_al_editar(self):
        pk = Cliente.objects.get(rut='9876543-3').id
        resp = self.client.patch(f'/api/clientes/{pk}/', {'rut': '12.345.678-5'}, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.put(f'/api/clientes/{pk}/', self.cliente_datos(rut='12.345.678-5'), format='json')
        self.assertEqual(resp.status_code, 400)

    def test_correo_duplicado_mayusculas_crear_y_editar(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(correo='JUAN.PEREZ@CORREO.CL'), format='json')
        self.assertEqual(resp.status_code, 400)
        pk = Cliente.objects.get(rut='9876543-3').id
        resp = self.client.patch(f'/api/clientes/{pk}/', {'correo': 'Juan.Perez@Correo.cl'}, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.put(f'/api/clientes/{pk}/', self.cliente_datos(correo='JUAN.PEREZ@CORREO.CL'),
                               format='json')
        self.assertEqual(resp.status_code, 400)

    def test_correo_invalido(self):
        for correo in ('sinarroba', 'a@', '@b.cl', 'a b@c.cl', ''):
            resp = self.client.post('/api/clientes/', self.cliente_datos(correo=correo), format='json')
            self.assertEqual(resp.status_code, 400, correo)

    def test_tipos_incorrectos_en_texto(self):
        for campo in ('rut', 'nombre', 'correo', 'telefono'):
            for valor in (None, 123, 1.5, True, ['a'], {'a': 1}):
                resp = self.client.post('/api/clientes/', self.cliente_datos(**{campo: valor}), format='json')
                self.assertEqual(resp.status_code, 400, (campo, valor))
                self.assertIn(campo, resp.json())

    def test_textos_muy_largos(self):
        for campo, largo in (('nombre', 101), ('telefono', 21), ('correo', 101), ('rut', 13)):
            valor = 'a' * largo
            if campo == 'correo':
                valor = 'a' * (largo - 5) + '@b.cl'
            resp = self.client.post('/api/clientes/', self.cliente_datos(**{campo: valor}), format='json')
            self.assertEqual(resp.status_code, 400, campo)

    def test_campos_faltantes(self):
        resp = self.client.post('/api/clientes/', {}, format='json')
        self.assertEqual(resp.status_code, 400)
        for campo in ('rut', 'nombre', 'correo', 'telefono'):
            self.assertIn(campo, resp.json())

    def test_caracter_nulo(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(nombre='Ana\u0000'), format='json')
        self.assertEqual(resp.status_code, 400)

    def test_id_inexistente_404(self):
        for metodo in ('get', 'put', 'patch', 'delete'):
            if metodo in ('get', 'delete'):
                resp = getattr(self.client, metodo)('/api/clientes/99999/')
            else:
                resp = getattr(self.client, metodo)('/api/clientes/99999/', {}, format='json')
            self.assertEqual(resp.status_code, 404, metodo)
            self.verificar_json(resp)

    def test_id_no_numerico_o_gigante_404(self):
        for pk in ('abc', '0', '-1', '99999999999999999999999999999', '1e5', '%20'):
            resp = self.client.get(f'/api/clientes/{pk}/')
            self.assertEqual(resp.status_code, 404, pk)
            self.verificar_json(resp)
            resp = self.client.delete(f'/api/clientes/{pk}/')
            self.assertEqual(resp.status_code, 404, pk)


class CategoriaTest(BaseTest):
    def setUp(self):
        self.entrar(self.admin)

    def test_crud(self):
        resp = self.client.post('/api/categorias/', {'nombre': 'Neumáticos', 'descripcion': 'Cambio'}, format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.json()['activa'])
        pk = resp.json()['id']
        self.assertEqual(self.client.get(f'/api/categorias/{pk}/').status_code, 200)
        resp = self.client.put(f'/api/categorias/{pk}/', {'nombre': 'Neumáticos 2', 'descripcion': 'x', 'activa': False},
                               format='json')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(f'/api/categorias/{pk}/', {'activa': True}, format='json')
        self.assertEqual(resp.json()['activa'], True)
        self.assertEqual(self.client.delete(f'/api/categorias/{pk}/').status_code, 204)

    def test_filtro_activa(self):
        self.assertEqual(len(self.client.get('/api/categorias/').json()), 3)
        self.assertEqual(len(self.client.get('/api/categorias/?activa=true').json()), 2)
        self.assertEqual(len(self.client.get('/api/categorias/?activa=false').json()), 1)
        self.assertEqual(len(self.client.get('/api/categorias/?activa=TRUE').json()), 2)

    def test_filtro_invalido_400(self):
        for valor in ('si', '1', '', 'talvez'):
            resp = self.client.get(f'/api/categorias/?activa={valor}')
            self.assertEqual(resp.status_code, 400, valor)
            self.verificar_json(resp)

    def test_nombre_duplicado_cambiando_mayusculas(self):
        for nombre in ('Frenos', 'FRENOS', 'frenos', ' Frenos '):
            resp = self.client.post('/api/categorias/', {'nombre': nombre}, format='json')
            self.assertEqual(resp.status_code, 400, nombre)

    def test_nombre_duplicado_al_editar(self):
        pk = CategoriaServicio.objects.get(nombre='Frenos').id
        resp = self.client.patch(f'/api/categorias/{pk}/', {'nombre': 'MANTENCIÓN PREVENTIVA'}, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.put(f'/api/categorias/{pk}/', {'nombre': 'mantención preventiva'}, format='json')
        self.assertEqual(resp.status_code, 400)
        # cambiar solo las mayúsculas de su propio nombre es válido
        resp = self.client.patch(f'/api/categorias/{pk}/', {'nombre': 'FRENOS'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_tipos_y_largos(self):
        for valor in (None, 5, ['a'], {'a': 1}, '', 'x' * 61):
            resp = self.client.post('/api/categorias/', {'nombre': valor}, format='json')
            self.assertEqual(resp.status_code, 400, repr(valor))
        for valor in (None, 5, ['a'], 'x' * 2001):
            resp = self.client.post('/api/categorias/', {'nombre': 'Nueva', 'descripcion': valor}, format='json')
            self.assertEqual(resp.status_code, 400, repr(valor))
        resp = self.client.post('/api/categorias/', {'nombre': 'Nueva', 'activa': 'quizas'}, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post('/api/categorias/', {'nombre': 'Nueva', 'activa': None}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_eliminar_con_ordenes_409(self):
        resp = self.client.delete(f'/api/categorias/{self.cat_activa.id}/')
        self.assertEqual(resp.status_code, 409)
        self.verificar_json(resp)

    def test_404(self):
        self.assertEqual(self.client.get('/api/categorias/9999/').status_code, 404)


class VehiculoTest(BaseTest):
    def setUp(self):
        self.entrar(self.admin)

    def test_listar_incluye_datos_del_propietario(self):
        resp = self.client.get('/api/vehiculos/')
        self.assertEqual(resp.status_code, 200)
        v = resp.json()[0]
        self.assertEqual(v['propietario_nombre'], 'Juan Pérez Soto')
        self.assertEqual(v['propietario_rut'], '12345678-5')
        self.assertIsInstance(v['propietario'], int)

    def test_crud(self):
        resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(patente='zz-zz 99'), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['patente'], 'ZZZZ99')
        pk = resp.json()['id']
        resp = self.client.put(f'/api/vehiculos/{pk}/', self.vehiculo_datos(marca='Mazda'), format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.patch(f'/api/vehiculos/{pk}/', {'anio': 2021}, format='json').json()['anio'], 2021)
        self.assertEqual(self.client.delete(f'/api/vehiculos/{pk}/').status_code, 204)

    def test_anio_limites(self):
        for anio, esperado in ((1959, 400), (1960, 201), (2027, 201), (2028, 400), (-5, 400), (0, 400)):
            resp = self.client.post('/api/vehiculos/',
                                    self.vehiculo_datos(patente=f'AAA{abs(anio):03d}', anio=anio), format='json')
            self.assertEqual(resp.status_code, esperado, anio)

    def test_anio_tipos_invalidos(self):
        for anio in (None, 'abc', [2020], {'a': 1}, 2020.5, '', 10**30):
            resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(anio=anio), format='json')
            self.assertEqual(resp.status_code, 400, repr(anio))

    def test_patente_invalida(self):
        for patente in ('ABC12', 'AB-12', '  ab c1 ', 'ABC$12', 'ÑANDÚ1', '', 'A' * 11, 'ABC 123 456 78'):
            resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(patente=patente), format='json')
            self.assertEqual(resp.status_code, 400, repr(patente))

    def test_patente_duplicada_otros_formatos(self):
        for patente in ('bcdf12', 'BC-DF-12', 'bc df 12', 'Bcdf12'):
            resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(patente=patente), format='json')
            self.assertEqual(resp.status_code, 400, patente)

    def test_patente_duplicada_al_editar(self):
        pk = Vehiculo.objects.get(patente='GHJK34').id
        self.assertEqual(self.client.patch(f'/api/vehiculos/{pk}/', {'patente': 'bc-df-12'}, format='json').status_code, 400)
        resp = self.client.put(f'/api/vehiculos/{pk}/', self.vehiculo_datos(patente='BCDF-12'), format='json')
        self.assertEqual(resp.status_code, 400)
        # su propia patente en otro formato sí vale
        self.assertEqual(self.client.patch(f'/api/vehiculos/{pk}/', {'patente': 'ghjk-34'}, format='json').status_code, 200)

    def test_propietario_invalido(self):
        for prop in (None, 99999, 'abc', [1], {'a': 1}, 10**30, -1, 1.5, ''):
            resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(propietario=prop), format='json')
            self.assertEqual(resp.status_code, 400, repr(prop))

    def test_tipos_incorrectos_texto(self):
        for campo in ('patente', 'marca', 'modelo'):
            for valor in (None, 123, ['a'], {'a': 1}, 'x' * 60):
                resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(**{campo: valor}), format='json')
                self.assertEqual(resp.status_code, 400, (campo, valor))

    def test_eliminar_con_ordenes_409(self):
        pk = Vehiculo.objects.get(patente='BCDF12').id
        self.assertEqual(self.client.delete(f'/api/vehiculos/{pk}/').status_code, 409)

    def test_404(self):
        self.assertEqual(self.client.get('/api/vehiculos/9999/').status_code, 404)


class OrdenTest(BaseTest):
    def setUp(self):
        self.entrar(self.admin)

    def test_listar_incluye_datos_legibles(self):
        resp = self.client.get('/api/ordenes/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 6)
        o = resp.json()[0]
        for campo in ('vehiculo', 'categoria', 'vehiculo_patente', 'vehiculo_marca', 'categoria_nombre',
                      'fecha_creacion'):
            self.assertIn(campo, o)
        self.assertEqual(o['vehiculo_patente'], 'BCDF12')

    def test_crud(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        pk = resp.json()['id']
        self.assertEqual(self.client.get(f'/api/ordenes/{pk}/').status_code, 200)
        resp = self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(costo_total='1.50'), format='json')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'EN_REPARACION'}, format='json')
        self.assertEqual(resp.json()['estado'], 'EN_REPARACION')
        self.assertEqual(self.client.delete(f'/api/ordenes/{pk}/').status_code, 204)

    def test_folio_automatico(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.json()['folio'], 'OT-0007')
        resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.json()['folio'], 'OT-0008')

    def test_folio_automatico_no_choca_con_uno_manual(self):
        # Con 7 órdenes el siguiente automático sería OT-0008: se ocupa justo ese
        self.client.post('/api/ordenes/', self.orden_datos(folio='OT-0008'), format='json')
        resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()['folio'], 'OT-0009')

    def test_folio_automatico_reintenta_si_choca_al_guardar(self):
        # Simula la carrera: OT-0007 ya existe en la base pero la búsqueda no lo ve
        # (como si otra petición lo hubiera guardado un instante antes)
        self.client.post('/api/ordenes/', self.orden_datos(folio='OT-0007'), format='json')
        with mock.patch.object(OrdenTrabajo.objects, 'count', return_value=6), \
                mock.patch.object(OrdenTrabajo.objects, 'filter', return_value=OrdenTrabajo.objects.none()):
            resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['folio'], 'OT-0008')

    def test_folio_manual_duplicado_no_se_reintenta(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(folio='OT-0001'), format='json')
        self.assertEqual(resp.status_code, 400)

    def test_folio_manual_y_duplicado(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(folio='ABC-1'), format='json')
        self.assertEqual(resp.status_code, 201)
        for folio in ('ABC-1', 'abc-1', 'OT-0001', 'ot-0001', ' OT-0001 '):
            resp = self.client.post('/api/ordenes/', self.orden_datos(folio=folio), format='json')
            self.assertEqual(resp.status_code, 400, folio)

    def test_folio_duplicado_al_editar(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0002').id
        self.assertEqual(self.client.patch(f'/api/ordenes/{pk}/', {'folio': 'ot-0001'}, format='json').status_code, 400)
        resp = self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(folio='OT-0001'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.client.patch(f'/api/ordenes/{pk}/', {'folio': 'OT-0002'}, format='json').status_code, 200)

    def test_put_sin_folio_conserva_el_folio(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0002').id
        resp = self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(), format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['folio'], 'OT-0002')

    def test_folio_tipos_invalidos(self):
        for folio in (None, 5, ['a'], {'a': 1}, '', 'x' * 21):
            resp = self.client.post('/api/ordenes/', self.orden_datos(folio=folio), format='json')
            self.assertEqual(resp.status_code, 400, repr(folio))

    def test_costo_total_invalido(self):
        for costo in (0, '0', '0.00', -1, '-5.00', None, 'abc', '', [1], {'a': 1}, '12.345', 12.345,
                      '100000000.00', 10**20, '1e50', 'NaN', 'Infinity', '-Infinity', 'inf'):
            resp = self.client.post('/api/ordenes/', self.orden_datos(costo_total=costo), format='json')
            self.assertEqual(resp.status_code, 400, repr(costo))

    def test_costo_total_valido(self):
        for costo, esperado in ((1, '1.00'), ('0.01', '0.01'), ('99999999.99', '99999999.99'), (1500.5, '1500.50')):
            resp = self.client.post('/api/ordenes/', self.orden_datos(costo_total=costo), format='json')
            self.assertEqual(resp.status_code, 201, repr(costo))
            self.assertEqual(resp.json()['costo_total'], esperado)

    def test_costo_total_nan_en_json_crudo(self):
        resp = self.client.post('/api/ordenes/', '{"vehiculo": 1, "categoria": 1, "costo_total": NaN}',
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.verificar_json(resp)
        resp = self.client.post('/api/ordenes/', '{"vehiculo": 1, "categoria": 1, "costo_total": 1e999}',
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_costo_total_patch(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0001').id
        self.assertEqual(self.client.patch(f'/api/ordenes/{pk}/', {'costo_total': 0}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/ordenes/{pk}/', {'costo_total': '-1'}, format='json').status_code, 400)

    def test_categoria_inactiva_crear(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(categoria=self.cat_inactiva.id), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('categoria', resp.json())

    def test_categoria_inactiva_actualizar(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0001').id
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'categoria': self.cat_inactiva.id}, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(categoria=self.cat_inactiva.id), format='json')
        self.assertEqual(resp.status_code, 400)

    def test_patch_solo_estado_en_orden_con_categoria_inactiva(self):
        # OT-0006 quedó con la categoría inactiva; incluso cambiar solo el estado se rechaza
        orden = OrdenTrabajo.objects.get(folio='OT-0006')
        resp = self.client.patch(f'/api/ordenes/{orden.id}/', {'estado': 'EN_REPARACION'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('categoria', resp.json())
        orden.refresh_from_db()
        self.assertEqual(orden.estado, 'FINALIZADA')

    def test_categoria_que_se_desactiva_despues(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0003').id
        CategoriaServicio.objects.filter(pk=self.cat_activa.id).update(activa=False)
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'FINALIZADA'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_finalizada_con_diagnostico_corto_crear(self):
        for diag in ('', 'corto', 'a' * 14, ' ' * 20, '   corto   ', 'a' * 7 + ' ' * 3 + 'b' * 2):
            resp = self.client.post('/api/ordenes/', self.orden_datos(estado='FINALIZADA', diagnostico=diag),
                                    format='json')
            self.assertEqual(resp.status_code, 400, repr(diag))
            self.assertIn('diagnostico', resp.json())

    def test_finalizada_diagnostico_justo_15(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(estado='FINALIZADA', diagnostico='a' * 15),
                                format='json')
        self.assertEqual(resp.status_code, 201)
        resp = self.client.post('/api/ordenes/',
                                self.orden_datos(estado='FINALIZADA', diagnostico='  ' + 'b' * 15 + '  '),
                                format='json')
        self.assertEqual(resp.status_code, 201)

    def test_finalizada_sin_diagnostico_en_el_cuerpo(self):
        datos = self.orden_datos(estado='FINALIZADA')
        del datos['diagnostico']
        self.assertEqual(self.client.post('/api/ordenes/', datos, format='json').status_code, 400)

    def test_ingresada_con_diagnostico_corto_es_valida(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(diagnostico='corto'), format='json')
        self.assertEqual(resp.status_code, 201)
        datos = self.orden_datos()
        del datos['diagnostico']
        self.assertEqual(self.client.post('/api/ordenes/', datos, format='json').status_code, 201)

    def test_patch_solo_estado_finalizada_con_diagnostico_corto(self):
        pk = self.client.post('/api/ordenes/', self.orden_datos(diagnostico='corto'), format='json').json()['id']
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'FINALIZADA'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('diagnostico', resp.json())
        self.assertEqual(OrdenTrabajo.objects.get(pk=pk).estado, 'INGRESADA')

    def test_patch_estado_finalizada_con_diagnostico_largo_guardado(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0003').id
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'FINALIZADA'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_patch_solo_acortar_diagnostico_de_orden_finalizada(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0005').id
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'diagnostico': 'corto'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('diagnostico', resp.json())
        self.assertNotEqual(OrdenTrabajo.objects.get(pk=pk).diagnostico, 'corto')

    def test_patch_diagnostico_largo_en_finalizada_ok(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0005').id
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'diagnostico': 'Nuevo diagnóstico más largo'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_put_finalizada_diagnostico_corto(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0005').id
        resp = self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(estado='FINALIZADA', diagnostico='corto'),
                               format='json')
        self.assertEqual(resp.status_code, 400)

    def test_reabrir_finalizada_con_diagnostico_corto(self):
        pk = OrdenTrabajo.objects.get(folio='OT-0005').id
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'INGRESADA', 'diagnostico': 'corto'}, format='json')
        self.assertEqual(resp.status_code, 200)

    def test_estado_invalido(self):
        for estado in ('FINALIZADO', 'finalizada', '', None, 3, ['INGRESADA'], {'a': 1}):
            resp = self.client.post('/api/ordenes/', self.orden_datos(estado=estado), format='json')
            self.assertEqual(resp.status_code, 400, repr(estado))

    def test_fecha_creacion_no_editable(self):
        resp = self.client.post('/api/ordenes/', self.orden_datos(fecha_creacion='2000-01-01T00:00:00Z'),
                                format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertFalse(resp.json()['fecha_creacion'].startswith('2000'))

    def test_vehiculo_y_categoria_invalidos(self):
        for campo in ('vehiculo', 'categoria'):
            for valor in (None, 99999, 'abc', [1], {'a': 1}, 10**30, -1, ''):
                resp = self.client.post('/api/ordenes/', self.orden_datos(**{campo: valor}), format='json')
                self.assertEqual(resp.status_code, 400, (campo, valor))

    def test_diagnostico_tipos_y_largo(self):
        for valor in (None, 123, ['a'], {'a': 1}, 'x' * 2001):
            resp = self.client.post('/api/ordenes/', self.orden_datos(diagnostico=valor), format='json')
            self.assertEqual(resp.status_code, 400, repr(valor))

    def test_404(self):
        self.assertEqual(self.client.delete('/api/ordenes/99999/').status_code, 404)
        self.assertEqual(self.client.get('/api/ordenes/abc/').status_code, 404)


class FormatoJsonTest(BaseTest):
    def setUp(self):
        self.entrar(self.admin)

    def test_json_mal_formado_400(self):
        for cuerpo in ('{"rut": ', '{rut: 1}', 'hola', '{"a": 1,}', '['):
            resp = self.client.post('/api/clientes/', cuerpo, content_type='application/json')
            self.assertEqual(resp.status_code, 400, cuerpo)
            self.verificar_json(resp)

    def test_cuerpo_que_no_es_objeto_400(self):
        for cuerpo in ('[]', '[{"rut": "1"}]', '"texto"', '5', 'null', 'true'):
            resp = self.client.post('/api/clientes/', cuerpo, content_type='application/json')
            self.assertEqual(resp.status_code, 400, cuerpo)
            self.verificar_json(resp)
        pk = Cliente.objects.first().id
        for cuerpo in ('[]', '5', '"x"'):
            for metodo in (self.client.put, self.client.patch):
                resp = metodo(f'/api/clientes/{pk}/', cuerpo, content_type='application/json')
                self.assertEqual(resp.status_code, 400, cuerpo)

    def test_content_type_distinto_415(self):
        for tipo in ('text/plain', 'application/x-www-form-urlencoded', 'multipart/form-data; boundary=x',
                     'application/xml'):
            resp = self.client.post('/api/clientes/', 'rut=1', content_type=tipo)
            self.assertEqual(resp.status_code, 415, tipo)
            self.verificar_json(resp)

    def test_put_sin_barra_final_es_json(self):
        pk = Cliente.objects.first().id
        for metodo in ('put', 'patch', 'delete', 'get'):
            resp = getattr(self.client, metodo)(f'/api/clientes/{pk}', {}, format='json')
            self.assertEqual(resp.status_code, 404, metodo)
            self.verificar_json(resp)
        self.assertEqual(self.client.get('/api/clientes').status_code, 404)

    def test_ruta_inexistente_con_csrf_activo_es_json(self):
        # El cliente de pruebas normal no revisa CSRF; este sí, como un servidor real
        from rest_framework.test import APIClient
        real = APIClient(enforce_csrf_checks=True)
        real.force_authenticate(user=self.admin)
        for metodo in ('put', 'patch', 'delete', 'post'):
            resp = getattr(real, metodo)('/api/clientes/1', {}, format='json')
            self.assertEqual(resp.status_code, 404, metodo)
            self.verificar_json(resp)

    def test_ruta_inexistente_json(self):
        for ruta in ('/', '/api/nada/', '/otra/cosa', '/api/clientes/1/2/3/', '/api/token', '/static/x'):
            resp = self.client.get(ruta)
            self.assertEqual(resp.status_code, 404, ruta)
            self.verificar_json(resp)

    def test_metodo_no_permitido_405_json(self):
        resp = self.client.put('/api/clientes/', {}, format='json')
        self.assertEqual(resp.status_code, 405)
        self.verificar_json(resp)
        resp = self.client.get('/api/token/')
        self.assertEqual(resp.status_code, 405)
        self.verificar_json(resp)

    def test_login_con_cuerpo_invalido(self):
        self.client.force_authenticate(user=None)
        for cuerpo in ('[]', '{"username": 5, "password": []}', '{}', 'xx'):
            resp = self.client.post('/api/token/', cuerpo, content_type='application/json')
            self.assertIn(resp.status_code, (400, 401), cuerpo)
            self.verificar_json(resp)

    def test_json_con_campos_extra_se_ignoran(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(id=500, otro='x'), format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertNotEqual(resp.json()['id'], 500)

    def test_unicode_y_emoji(self):
        resp = self.client.post('/api/clientes/', self.cliente_datos(nombre='José Ñandú 🚗'), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['nombre'], 'José Ñandú 🚗')

    def test_error_inesperado_tambien_sale_en_json(self):
        self.client.raise_request_exception = False
        with mock.patch('taller.views.ClienteViewSet.list', side_effect=RuntimeError('boom')):
            resp = self.client.get('/api/clientes/')
        self.assertEqual(resp.status_code, 500)
        self.verificar_json(resp)


class PermisosTest(BaseTest):
    def test_sin_grupo_403(self):
        self.entrar(self.sin_grupo)
        for ruta in ('clientes', 'categorias', 'vehiculos', 'ordenes'):
            resp = self.client.get(f'/api/{ruta}/')
            self.assertEqual(resp.status_code, 403, ruta)
            self.verificar_json(resp)
        self.assertEqual(self.client.post('/api/ordenes/', self.orden_datos(), format='json').status_code, 403)

    def test_administrador_en_grupo_sin_ser_superusuario(self):
        user = User.objects.create_user('adm2', 'adm2@correo.cl', 'Clave12345!')
        user.groups.add(Group.objects.get(name='Administrador'))
        self.entrar(user)
        self.assertEqual(self.client.post('/api/clientes/', self.cliente_datos(), format='json').status_code, 201)

    def test_tecnico_lee_todo(self):
        self.entrar(self.tecnico)
        for ruta, n in (('clientes', 3), ('categorias', 3), ('vehiculos', 4), ('ordenes', 6)):
            resp = self.client.get(f'/api/{ruta}/')
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(len(resp.json()), n)

    def test_tecnico_crea_y_edita_ordenes(self):
        self.entrar(self.tecnico)
        resp = self.client.post('/api/ordenes/', self.orden_datos(), format='json')
        self.assertEqual(resp.status_code, 201)
        pk = resp.json()['id']
        resp = self.client.patch(f'/api/ordenes/{pk}/', {'estado': 'EN_REPARACION'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.put(f'/api/ordenes/{pk}/', self.orden_datos(), format='json').status_code, 200)

    def test_tecnico_no_elimina_ni_modifica_lo_demas(self):
        self.entrar(self.tecnico)
        pk_orden = OrdenTrabajo.objects.first().id
        self.assertEqual(self.client.delete(f'/api/ordenes/{pk_orden}/').status_code, 403)
        self.assertEqual(self.client.post('/api/clientes/', self.cliente_datos(), format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/categorias/', {'nombre': 'X'}, format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/vehiculos/', self.vehiculo_datos(), format='json').status_code, 403)
        pk = Cliente.objects.first().id
        self.assertEqual(self.client.patch(f'/api/clientes/{pk}/', {'nombre': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/clientes/{pk}/').status_code, 403)
        pkv = Vehiculo.objects.first().id
        self.assertEqual(self.client.put(f'/api/vehiculos/{pkv}/', self.vehiculo_datos(), format='json').status_code, 403)
        resp = self.client.patch(f'/api/categorias/{self.cat_activa.id}/', {'activa': False}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(OrdenTrabajo.objects.filter(pk=pk_orden).exists())

    def test_cliente_solo_lectura(self):
        self.entrar(self.cliente1)
        self.assertEqual(self.client.post('/api/ordenes/', self.orden_datos(), format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/clientes/', self.cliente_datos(), format='json').status_code, 403)
        pk = Cliente.objects.get(correo='juan.perez@correo.cl').id
        self.assertEqual(self.client.patch(f'/api/clientes/{pk}/', {'nombre': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/clientes/{pk}/').status_code, 403)
        opk = OrdenTrabajo.objects.get(folio='OT-0001').id
        resp = self.client.patch(f'/api/ordenes/{opk}/', {'estado': 'FINALIZADA'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self.client.delete(f'/api/ordenes/{opk}/').status_code, 403)

    def test_cliente_ve_solo_lo_suyo(self):
        self.entrar(self.cliente1)
        self.assertEqual([c['rut'] for c in self.client.get('/api/clientes/').json()], ['12345678-5'])
        self.assertEqual(len(self.client.get('/api/vehiculos/').json()), 2)
        self.assertEqual(len(self.client.get('/api/ordenes/').json()), 3)
        self.assertEqual(len(self.client.get('/api/categorias/').json()), 3)
        self.assertEqual(len(self.client.get('/api/categorias/?activa=true').json()), 2)
        self.entrar(self.cliente2)
        self.assertEqual(len(self.client.get('/api/vehiculos/').json()), 1)
        self.assertEqual(len(self.client.get('/api/ordenes/').json()), 2)

    def test_cliente_lo_ajeno_404(self):
        self.entrar(self.cliente1)
        ajeno = Cliente.objects.get(correo='maria.gonzalez@correo.cl')
        veh = Vehiculo.objects.get(patente='AB1234')
        orden = OrdenTrabajo.objects.get(folio='OT-0003')
        self.assertEqual(self.client.get(f'/api/clientes/{ajeno.id}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/vehiculos/{veh.id}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/ordenes/{orden.id}/').status_code, 404)
        propio = Vehiculo.objects.get(patente='BCDF12')
        self.assertEqual(self.client.get(f'/api/vehiculos/{propio.id}/').status_code, 200)

    def test_cliente_correo_distinto_en_mayusculas(self):
        self.cliente1.email = 'JUAN.PEREZ@CORREO.CL'
        self.cliente1.save()
        self.entrar(self.cliente1)
        self.assertEqual(len(self.client.get('/api/vehiculos/').json()), 2)

    def test_cliente_sin_correo_no_ve_nada(self):
        user = User.objects.create_user('cli3', '', 'Clave12345!')
        user.groups.add(Group.objects.get(name='Cliente'))
        self.entrar(user)
        for ruta in ('clientes', 'vehiculos', 'ordenes'):
            self.assertEqual(self.client.get(f'/api/{ruta}/').json(), [])
        self.assertEqual(len(self.client.get('/api/categorias/').json()), 3)

    def test_cliente_con_correo_sin_ficha_no_ve_nada(self):
        self.cliente1.email = 'nadie@correo.cl'
        self.cliente1.save()
        self.entrar(self.cliente1)
        self.assertEqual(self.client.get('/api/ordenes/').json(), [])

    def test_usuario_en_dos_grupos_toma_el_mayor(self):
        self.cliente1.groups.add(Group.objects.get(name='Tecnico'))
        self.entrar(self.cliente1)
        self.assertEqual(len(self.client.get('/api/ordenes/').json()), 6)

    def test_usuario_inactivo_no_entra(self):
        self.cliente1.is_active = False
        self.cliente1.save()
        resp = self.client.post('/api/token/', {'username': 'cliente1', 'password': 'Cliente12345!'}, format='json')
        self.assertEqual(resp.status_code, 401)

    def test_login_real_de_cada_rol(self):
        for usuario, clave in (('admin', 'Admin12345!'), ('tecnico1', 'Tecnico12345!'),
                               ('cliente1', 'Cliente12345!'), ('cliente2', 'Cliente12345!')):
            resp = self.client.post('/api/token/', {'username': usuario, 'password': clave}, format='json')
            self.assertEqual(resp.status_code, 200, usuario)
            self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + resp.json()['access'])
            self.assertEqual(self.client.get('/api/ordenes/').status_code, 200, usuario)
            self.client.credentials()


class NadaDa500Test(BaseTest):
    """Ningún valor raro enviado por el cliente puede terminar en 500."""

    def test_ninguna_peticion_rara_da_500(self):
        self.entrar(self.admin)
        rarezas = [None, 0, -1, 1.5, True, '', 'x' * 5000, [], {}, [None], {'a': {'b': [1]}}, '\u0000', '🚗' * 100]
        recursos = {'clientes': (Cliente, ['rut', 'nombre', 'correo', 'telefono']),
                    'categorias': (CategoriaServicio, ['nombre', 'descripcion', 'activa']),
                    'vehiculos': (Vehiculo, ['patente', 'marca', 'modelo', 'anio', 'propietario']),
                    'ordenes': (OrdenTrabajo, ['folio', 'vehiculo', 'categoria', 'diagnostico', 'costo_total',
                                               'estado'])}
        self.client.raise_request_exception = False
        for recurso, (modelo, campos) in recursos.items():
            pk = modelo.objects.first().id
            for campo in campos:
                for valor in rarezas:
                    respuestas = (self.client.post(f'/api/{recurso}/', {campo: valor}, format='json'),
                                  self.client.patch(f'/api/{recurso}/{pk}/', {campo: valor}, format='json'),
                                  self.client.put(f'/api/{recurso}/{pk}/', {campo: valor}, format='json'))
                    for resp in respuestas:
                        self.assertLess(resp.status_code, 500, (recurso, campo, repr(valor)[:30]))
                        self.verificar_json(resp)


class ValoresExtremosTest(BaseTest):
    """Valores que antes terminaban en 500."""

    def setUp(self):
        self.entrar(self.admin)
        self.client.raise_request_exception = False

    def test_clave_foranea_desbordada(self):
        for valor in ('1e400', '-1e400', '1e999999'):
            for ruta, campo, base in (
                    ('ordenes', 'vehiculo', {'categoria': 1, 'costo_total': 1}),
                    ('ordenes', 'categoria', {'vehiculo': 1, 'costo_total': 1}),
                    ('vehiculos', 'propietario', {'patente': 'QWERTY1', 'marca': 'a', 'modelo': 'b', 'anio': 2000})):
                cuerpo = '{' + ', '.join(f'"{k}": {v}' for k, v in base.items()) + f', "{campo}": {valor}' + '}'
                resp = self.client.post(f'/api/{ruta}/', cuerpo, content_type='application/json')
                self.assertEqual(resp.status_code, 400, (ruta, campo, valor))
                self.verificar_json(resp)
                pk = Vehiculo.objects.first().id if ruta == 'vehiculos' else OrdenTrabajo.objects.first().id
                resp = self.client.patch(f'/api/{ruta}/{pk}/', f'{{"{campo}": {valor}}}', content_type='application/json')
                self.assertEqual(resp.status_code, 400, (ruta, campo, valor, 'patch'))
                self.verificar_json(resp)

    def test_estado_con_caracter_suelto_de_surrogado(self):
        cuerpo = '{"vehiculo": 1, "categoria": 1, "costo_total": 1, "estado": "\\ud800"}'
        resp = self.client.post('/api/ordenes/', cuerpo, content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        cuerpo = '{"rut": "11111111-1", "nombre": "a\\ud800", "correo": "a@b.cl", "telefono": "1"}'
        resp = self.client.post('/api/clientes/', cuerpo, content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.verificar_json(resp)

    def test_json_demasiado_anidado(self):
        for ruta in ('/api/clientes/', '/api/token/'):
            resp = self.client.post(ruta, '[' * 50000, content_type='application/json')
            self.assertEqual(resp.status_code, 400, ruta)
            self.verificar_json(resp)

    def test_muchos_parametros_en_la_url_json(self):
        resp = self.client.get('/api/categorias/?' + '&'.join(f'a{i}=1' for i in range(1500)))
        self.assertEqual(resp.status_code, 400)
        self.verificar_json(resp)

    def test_host_no_permitido_json(self):
        resp = self.client.get('/api/clientes/', HTTP_HOST='otro-sitio.com')
        self.assertEqual(resp.status_code, 400)
        self.verificar_json(resp)

    def test_rut_solo_digitos_latinos(self):
        for rut in ('２０１１１２２２-４', '٢٠١١١٢٢٣-٤', '1234567٣-5'):
            resp = self.client.post('/api/clientes/', self.cliente_datos(rut=rut), format='json')
            self.assertEqual(resp.status_code, 400, rut)

    def test_rut_con_espacios_siempre_habla_de_espacios(self):
        for rut in ('12 345 678 - 5', ' 12.345.678-5 ', '12345678-5 ' + 'x' * 30):
            resp = self.client.post('/api/clientes/', self.cliente_datos(rut=rut), format='json')
            self.assertEqual(resp.status_code, 400)
            self.assertIn('espacios', resp.json()['rut'][0], rut)

    def test_largo_de_patente_se_mide_normalizada(self):
        resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(patente='ABC-DEF-8901'), format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()['patente'], 'ABCDEF8901')
        for patente in ('ABC-DEF-89012', 'A' * 11, 'ßßßßßß', 'ABCDE١٢'):
            resp = self.client.post('/api/vehiculos/', self.vehiculo_datos(patente=patente), format='json')
            self.assertEqual(resp.status_code, 400, patente)

    def test_filtro_activa_solo_en_el_listado(self):
        resp = self.client.get(f'/api/categorias/{self.cat_inactiva.id}/?activa=true')
        self.assertEqual(resp.status_code, 200)

    def test_integrity_error_se_convierte_en_400(self):
        from django.db import IntegrityError
        with mock.patch('taller.views.ClienteViewSet.perform_create', side_effect=IntegrityError('x')):
            resp = self.client.post('/api/clientes/', self.cliente_datos(), format='json')
        self.assertEqual(resp.status_code, 400)
        self.verificar_json(resp)

    def test_cargar_datos_con_rut_o_correo_cambiado(self):
        Cliente.objects.filter(rut='12345678-5').update(rut='5555555-5')
        call_command('cargar_datos', verbosity=0, stdout=StringIO())
        self.assertEqual(Cliente.objects.count(), 3)
        self.assertTrue(Cliente.objects.filter(rut='12345678-5').exists())
        Cliente.objects.filter(rut='9876543-3').update(correo='otro@correo.cl')
        call_command('cargar_datos', verbosity=0, stdout=StringIO())
        self.assertEqual(Cliente.objects.count(), 3)
