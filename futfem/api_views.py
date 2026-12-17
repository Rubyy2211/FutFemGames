from django.http import JsonResponse
from django.db.models import Sum, Avg, Max
from .services.soccerdonna_service import actualizar_market_values
import json, random, pycountry
from django.utils import timezone
from .utils import construir_url_imagen, formatear_valor_mercado, formatear_nombre_corto, restar_anios, parse_temporada
from .views.equipos import equipo_to_dict
from django.db import connection, IntegrityError
from django.db.models import Q, CharField, F, Value, CharField
from django.db.models.functions import Concat
from django.db.models.functions import Concat
from datetime import date
from .models import EquipoTrofeo, Jugadora, JugadoraPosicion, Posicion, Trayectoria, Pais, Competicion, Trofeo, JugadoraPais
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
import requests, re
# Create your views here.
#################################################################################################
#########################################LIGAS###################################################
#################################################################################################

def ligasxid(request):
    ids = request.GET.getlist('id[]')  # Recupera id[]=1&id[]=2&id[]=3

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    # Convertir a enteros
    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    # Consulta
    ligas = Competicion.objects.filter(id_liga__in=ids)

    salida = []
    for l in ligas:
        escudo_base64 = None
        if l.logo: 
            try:
                escudo_base64 = l.logo
            except Exception:
                escudo_base64 = None

        salida.append({
            "liga": l.id_liga,
            "nombre": l.nombre,
            "logo": construir_url_imagen(escudo_base64)
        })

    return JsonResponse({"success": salida})

def ligasxpais(request):
    pais_id = request.GET.get('pais')

    if not pais_id:
        return JsonResponse(
            {"error": "Falta el parámetro 'pais'."},
            status=400
        )

    try:
        pais_id = int(pais_id)
    except ValueError:
        return JsonResponse(
            {"error": "ID de país inválido."},
            status=400
        )


    # Consulta
    ligas = Competicion.objects.filter(pais=pais_id)

    salida = []
    for l in ligas:

        salida.append({
            "liga": l.id_liga,
            "nombre": l.nombre,
            "logo": construir_url_imagen(l.logo),
            "tipo": l.tipo_id
        })

    return JsonResponse({"success": salida})
#################################################################################################
#######################################POSICIONES################################################
#################################################################################################

def posicionesall(request): 
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT idPosicion AS id, nombre, abreviatura, idPosicionPadre 
            FROM posiciones 
            ORDER BY nombre
        """)
        filas = cursor.fetchall()

    posiciones = []
    for idPosicion, nombre, abreviatura, idPosicionPadre in filas:
        posiciones.append({
            "nombre": nombre,
            "id": idPosicion,
            "abreviatura": abreviatura,
            "idPosicionPadre": idPosicionPadre
        })
    
    return JsonResponse({"success": posiciones})

def posicion_por_jugadora(request):
    jugadora_id = request.GET.get("id")

    if not jugadora_id:
        return JsonResponse({"error": "ID de jugadora no proporcionado"}, status=400)

    try:
        jugadora_id = int(jugadora_id)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)

    query = """
        SELECT posiciones.idPosicion, posiciones.nombre, posiciones.abreviatura, posiciones.idPosicionPadre
        FROM posiciones
        LEFT JOIN jugadora_posicion j
            ON posiciones.idPosicion = j.posicion
        WHERE j.jugadora = %s;
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [jugadora_id])
        filas = cursor.fetchall()

    if not filas:
        return JsonResponse({"error": "No se encontró ninguna jugadora con ese ID"}, safe=False)

    resultado = [{"Posicion": fila[0]} for fila in filas]

    return JsonResponse({"success": resultado})

def posicionxnombre(request):
    query_input = request.GET.get('nombre', '').strip()
    if not query_input:
        return JsonResponse({'error': 'Falta nombre'}, status=400)

    # 1. Normalizamos espacios
    query_input = re.sub(' +', ' ', query_input)
    # 2. Dividimos por palabras: "Emma H" -> ["Emma", "H"]
    palabras = query_input.split(' ')

    # 3. Creamos el campo anotado
    queryset = Posicion.objects.annotate(
        nombre_completo=Concat('nombre', Value(' '), 'abreviatura', output_field=CharField())
    )

    # 4. Filtramos: CADA palabra debe estar en el nombre_completo
    # Esto permite buscar "H Emma" o "Emma Holmgren" o "Emma H"
    for palabra in palabras:
        queryset = queryset.filter(
            Q(nombre__icontains=palabra) | Q(abreviatura__icontains=palabra)
        )

    # 5. Limitamos resultados para que el autocompletado sea rápido
    posiciones = queryset.only('idPosicion')[:10]

    if not posiciones.exists():
        return JsonResponse([], safe=False) # Mandar lista vacía es mejor que un 404 para el JS

    data = [{
        'id_posicion': j.idPosicion,
        'abreviatura': j.abreviatura,
        'nombre': j.nombre,
    } for j in posiciones]

    return JsonResponse(data, safe=False)

def posicion_to_dict(posicion):
    if not posicion:
        return None

    return {
        "id": posicion.idPosicion,
        "nombre": posicion.nombre,
        "abreviatura": posicion.abreviatura,
        "PosicionPadre": {
            "id": posicion_to_dict(posicion.idPosicionPadre),
        } if posicion.idPosicionPadre else None
    }
#################################################################################################
#########################################TROFEOS#################################################
#################################################################################################

def trofeos_individuales(request):
    jugadora = request.GET.get("jugadora")

    if not jugadora:
        return JsonResponse({"error": "ID de jugadora no proporcionado"}, status=400)
    try:
        jugadora = int(jugadora)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)
    query = """
        SELECT t.id, t.nombre, t.tipo, t.icono
        FROM trofeos t
        INNER JOIN `jugadora-trofeo` ti ON t.id = ti.trofeo WHERE ti.jugadora = %s;
    """
    with connection.cursor() as cursor:
        cursor.execute(query, [jugadora])
        filas = cursor.fetchall()
    if not filas:
        return JsonResponse({"error": "No se encontraron trofeos para esa jugadora"}, safe=False)
    resultado = []
    for fila in filas:
        resultado.append({
            "id": fila[0],
            "nombre": fila[1],
            "tipo": fila[2],
            "icono": construir_url_imagen(fila[3]),
        })
    return JsonResponse({"success": resultado})

def equipo_palmares(request):
    equipos_raw = request.GET.get("equipos") or request.GET.get("equipo")
    temporadas_raw = request.GET.get("temporadas", "1950-act")

    if not equipos_raw:
        return JsonResponse({"error": "IDs de equipos no proporcionados"}, status=400)

    try:
        lista_equipos = [int(x.strip()) for x in equipos_raw.split(",") if x.strip()]
        lista_temporadas = [x.strip() for x in temporadas_raw.split(",") if x.strip()]
    except ValueError:
        return JsonResponse({"error": "Datos inválidos en la petición"}, status=400)

    if len(lista_temporadas) == 1 and len(lista_equipos) > 1:
        lista_temporadas = lista_temporadas * len(lista_equipos)

    # 1. ORM optimizado
    registros_trofeos = (
        EquipoTrofeo.objects.filter(equipo_id__in=lista_equipos)
        .select_related(
            'trofeo', 
            'trofeo__competicion', 
            'trofeo__competicion__tipo', 
            'trofeo__competicion__pais'
        )
    )

    if not registros_trofeos.exists():
        return JsonResponse({"success": [[] for _ in lista_equipos]})

    # 2. Procesamos el palmarés
    resultado_final = []

    for idx, id_buscado in enumerate(lista_equipos):
        try:
            temp_filtro = lista_temporadas[idx] if idx < len(lista_temporadas) else "1950-act"
            filtro_inicio, filtro_fin = parse_temporada(temp_filtro)
        except (ValueError, IndexError):
            filtro_inicio, filtro_fin = 1950, 2099

        resultado_etapa = []

        for eq_trofeo in registros_trofeos:
            if eq_trofeo.equipo_id == id_buscado:
                try:
                    trofeo_inicio, trofeo_fin = parse_temporada(eq_trofeo.temporada)
                except ValueError:
                    continue

                if trofeo_inicio < filtro_fin and trofeo_fin > filtro_inicio:
                    trofeo = eq_trofeo.trofeo
                    competicion = trofeo.competicion if trofeo else None

                    # Objeto País completo
                    datos_pais = None
                    if competicion and competicion.pais:
                        datos_pais = {
                            "id": getattr(competicion.pais, 'id_pais', getattr(competicion.pais, 'pk', None)),
                            "nombre": competicion.pais.nombre,
                            "iso": competicion.pais.iso.lower() if getattr(competicion.pais, 'iso', None) else None
                        }

                    # Objeto Tipo de Competición completo
                    datos_tipo = None
                    if competicion and competicion.tipo:
                        datos_tipo = {
                            "id": getattr(competicion.tipo, 'id', getattr(competicion.tipo, 'pk', None)),
                            "nombre": competicion.tipo.nombre
                        }

                    # Objeto Competición Completo
                    datos_competicion = None
                    if competicion:
                        datos_competicion = {
                            "id": getattr(competicion, 'id_liga', competicion.pk),
                            "nombre": competicion.nombre,
                            "slug": getattr(competicion, 'slug', None),
                            "logo": construir_url_imagen(getattr(competicion, 'logo', getattr(competicion, 'imagen', None))),
                            "tipo": datos_tipo,
                            "pais": datos_pais
                        }

                    resultado_etapa.append({
                        "id": trofeo.id,
                        "nombre": trofeo.nombre,
                        "icono": construir_url_imagen(trofeo.icono),
                        "temporada": eq_trofeo.temporada,
                        "competicion": datos_competicion  # 👈 Objeto competición completo
                    })

        resultado_final.append(resultado_etapa)

    return JsonResponse({"success": resultado_final})

def trofeosxid (request):
    ids = request.GET.getlist('id[]')  # Recupera id[]=1&id[]=2&id[]=3

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    # Convertir a enteros
    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    # Consulta
    trofeos = Trofeo.objects.filter(id__in=ids)

    salida = []
    for t in trofeos:

        salida.append({
            "id": t.id,
            "nombre": t.nombre,
            "tipo": t.tipo,
            "icono": construir_url_imagen(t.icono)
        })

    return JsonResponse({"success": salida})
