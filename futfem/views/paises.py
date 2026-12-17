import pycountry
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from futfem.models import Competicion, Pais


def pais_to_dict(pais):
    if not pais:
        return None
    return {
        "id": pais.id_pais,
        "nombre": pais.nombre,
        "iso": pais.iso.lower() if pais.iso else None,
    }


@require_GET
def paisesxid(request):
    ids_raw = request.GET.getlist("id[]")
    if not ids_raw:
        return JsonResponse(
            {"error": "Faltan parámetros o no se encontraron resultados."},
            status=400,
        )

    try:
        ids = [int(i) for i in ids_raw]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    paises = Pais.objects.filter(id_pais__in=ids)
    salida = [
        {
            "pais": p.id_pais,
            "nombre": p.nombre,
            "iso": p.iso,
        }
        for p in paises
    ]
    return JsonResponse({"success": salida})


@require_GET
def paisesall(request):
    paises = Pais.objects.order_by("nombre")
    salida = [
        {
            "nombre": p.nombre,
            "id": p.id_pais,
            "iso": p.iso,
        }
        for p in paises
    ]
    return JsonResponse({"success": salida})


@require_GET
def paisxnombre(request):
    nombre_query = (request.GET.get("nombre") or "").strip().lower()
    if not nombre_query:
        return JsonResponse({"error": "Falta el nombre"}, status=400)

    paises_db = list(
        Pais.objects.filter(
            Q(nombre__icontains=nombre_query) | Q(iso__iexact=nombre_query)
        ).distinct()[:10]
    )
    ids_encontrados = {p.id_pais for p in paises_db}

    if len(paises_db) < 10:
        try:
            search_results = pycountry.countries.search_fuzzy(nombre_query)
            isos_candidatos = [
                country.alpha_2.lower()
                for country in search_results
                if getattr(country, "alpha_2", None)
            ]
            if isos_candidatos:
                q_iso = Q()
                for iso_code in isos_candidatos:
                    q_iso |= Q(iso__iexact=iso_code)

                extras = Pais.objects.filter(q_iso)
                for p_extra in extras:
                    if p_extra.id_pais not in ids_encontrados:
                        paises_db.append(p_extra)
                        ids_encontrados.add(p_extra.id_pais)
                        if len(paises_db) >= 10:
                            break
        except LookupError:
            pass

    salida = [
        {
            "pais": p.id_pais,
            "nombre": p.nombre,
            "iso": (p.iso or "").lower(),
        }
        for p in paises_db[:10]
    ]
    return JsonResponse(salida, safe=False)


@require_GET
def obtener_paises_con_ligas(request):
    ids_paises = (
        Competicion.objects.filter(pais__isnull=False)
        .values_list("pais", flat=True)
        .distinct()
    )
    paises = Pais.objects.filter(id_pais__in=ids_paises).values(
        "id_pais",
        "nombre",
        "iso",
    )
    return JsonResponse(list(paises), safe=False)