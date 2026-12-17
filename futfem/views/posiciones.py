import re
from django.db.models import CharField, Q, Value
from django.db.models.functions import Concat
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from futfem.models import JugadoraPosicion, Posicion


def posicion_to_dict(posicion):
    if not posicion:
        return None

    padre = posicion.idPosicionPadre
    return {
        "id": posicion.idPosicion,
        "nombre": posicion.nombre,
        "abreviatura": posicion.abreviatura,
        "PosicionPadre": (
            {
                "id": padre.idPosicion,
                "nombre": padre.nombre,
                "abreviatura": padre.abreviatura,
            }
            if padre
            else None
        ),
    }


@require_GET
def posicionesall(request):
    posiciones = Posicion.objects.order_by("nombre")
    salida = [
        {
            "nombre": pos.nombre,
            "id": pos.idPosicion,
            "abreviatura": pos.abreviatura,
            "idPosicionPadre": pos.idPosicionPadre_id,
        }
        for pos in posiciones
    ]
    return JsonResponse({"success": salida})


@require_GET
def posicion_por_jugadora(request):
    jugadora_raw = request.GET.get("id")
    if not jugadora_raw:
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado"},
            status=400,
        )

    try:
        jugadora_id = int(jugadora_raw)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)

    posiciones_ids = list(
        JugadoraPosicion.objects.filter(jugadora_id=jugadora_id).values_list(
            "posicion_id",
            flat=True,
        )
    )
    if not posiciones_ids:
        return JsonResponse(
            {"error": "No se encontró ninguna jugadora con ese ID"},
            status=404,
        )

    resultado = [{"Posicion": pos_id} for pos_id in posiciones_ids]
    return JsonResponse({"success": resultado})


@require_GET
def posicionxnombre(request):
    query_input = (request.GET.get("nombre") or "").strip()
    if not query_input:
        return JsonResponse({"error": "Falta nombre"}, status=400)

    palabras = re.sub(" +", " ", query_input).split(" ")

    queryset = Posicion.objects.annotate(
        nombre_completo=Concat(
            "nombre",
            Value(" "),
            "abreviatura",
            output_field=CharField(),
        )
    )

    for palabra in palabras:
        queryset = queryset.filter(
            Q(nombre__icontains=palabra) | Q(abreviatura__icontains=palabra)
        )

    posiciones = list(queryset[:10])
    if not posiciones:
        return JsonResponse([], safe=False)

    data = [
        {
            "id_posicion": pos.idPosicion,
            "abreviatura": pos.abreviatura,
            "nombre": pos.nombre,
        }
        for pos in posiciones
    ]
    return JsonResponse(data, safe=False)