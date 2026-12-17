import random
from django.db.models import Q
from django.utils import timezone
from futfem.models import Jugadora
from futfem.utils import construir_url_imagen, formatear_nombre_corto, restar_anios


def _serializar_candidata(jugadora):
    relaciones = list(jugadora.jugadorapais_set.all())
    pais_primario = next(
        (rel.pais_id for rel in relaciones if rel.es_primaria),
        relaciones[0].pais_id if relaciones else None,
    )
    return {
        "id": jugadora.id_jugadora,
        "nombre": formatear_nombre_corto(jugadora.Nombre, jugadora.Apellidos),
        "imagen": (
            construir_url_imagen(jugadora.imagen)
            if jugadora.imagen
            else None
        ),
        "pais": pais_primario,
        "Nacimiento": (
            jugadora.Nacimiento.strftime("%Y-%m-%d")
            if jugadora.Nacimiento
            else None
        ),
    }


def _obtener_ids(filtro):
    return list(
        Jugadora.objects.filter(filtro)
        .order_by()
        .values_list("id_jugadora", flat=True)
        .distinct()
    )


def generar_pool_bingo(nacionalidades, equipos, ligas, tamano_pool=30):
    ids_candidatos = set()
    ids_seleccionados = set()

    for pais_id in nacionalidades:
        ids_pais = _obtener_ids(
            Q(jugadorapais__pais_id=pais_id, jugadorapais__es_primaria=True)
        )
        ids_candidatos.update(ids_pais)
        ids_seleccionados.update(random.sample(ids_pais, min(2, len(ids_pais))))

    for equipo_id in equipos:
        ids_equipo = _obtener_ids(Q(trayectoria__equipo_id=equipo_id))
        ids_candidatos.update(ids_equipo)
        ids_seleccionados.update(
            random.sample(ids_equipo, min(2, len(ids_equipo)))
        )

    for liga_id in ligas:
        ids_liga = _obtener_ids(
            Q(trayectoria__equipo__equipocompeticion__competicion_id=liga_id)
        )
        ids_candidatos.update(ids_liga)
        ids_seleccionados.update(random.sample(ids_liga, min(2, len(ids_liga))))

    if not (nacionalidades or equipos or ligas):
        ids_candidatos = set(
            Jugadora.objects.order_by().values_list("id_jugadora", flat=True)
        )

    hoy = timezone.localdate()
    filtros_edad = [
        Q(Nacimiento__gt=restar_anios(hoy, 20)),
        Q(
            Nacimiento__gt=restar_anios(hoy, 26),
            Nacimiento__lte=restar_anios(hoy, 25),
        ),
    ]

    for filtro_edad in filtros_edad:
        ids_edad = set(_obtener_ids(filtro_edad))
        if ids_seleccionados & ids_edad:
            continue
        preferidas = list(ids_edad & ids_candidatos) or list(ids_edad)
        if preferidas:
            ids_seleccionados.add(random.choice(preferidas))

    ids_restantes = list(ids_candidatos - ids_seleccionados)
    random.shuffle(ids_restantes)
    plazas_restantes = max(0, tamano_pool - len(ids_seleccionados))

    ids_pool = list(ids_seleccionados)
    ids_pool.extend(ids_restantes[:plazas_restantes])
    random.shuffle(ids_pool)

    jugadoras = (
        Jugadora.objects.filter(id_jugadora__in=ids_pool)
        .prefetch_related("jugadorapais_set")
    )
    jugadoras_por_id = {j.id_jugadora: j for j in jugadoras}

    return [
        _serializar_candidata(jugadoras_por_id[jid])
        for jid in ids_pool
        if jid in jugadoras_por_id
    ]