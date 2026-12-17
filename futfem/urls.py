from django.urls import path
from futfem import api_views
from futfem.views import api, equipos, jugadoras, paises, ligas, trofeos, posiciones

urlpatterns = [   
    # API endpoints for Jugadoras 
    path('jugadoras', jugadoras.jugadoras_All, name='jugadoras'),
    path('jugadoraxnombre', jugadoras.jugadoraxnombre, name='jugadoraxnombre'),
    path('jugadora_trayectoria', jugadoras.jugadora_trayectoria, name='jugadora_trayectoria'),
    path('jugadora_apodo', jugadoras.jugadora_apodo, name='jugadora_apodo'),
    path('jugadora_companyeras', jugadoras.jugadora_companeras, name='jugadora_companyeras'),
    path('jugadoraxid', jugadoras.jugadoraxid, name='jugadoraxid'),
    path('jugadora_datos', jugadoras.jugadora_datos, name='jugadora_datos'),
    path('jugadora_pais', jugadoras.jugadora_pais, name='jugadora_pais'),
    path('jugadora_aleatoria', jugadoras.jugadora_aleatoria, name='jugadora_aleatoria'),
    path('jugadoras_pool', jugadoras.jugadoras_pool, name='jugadoras_pool'),
    path("random-player/", jugadoras.api_random_player, name="random_player"),
    path('jugadorasxequipo_temporada', jugadoras.jugadoras_por_equipo_y_temporada, name='jugadorasxequipo_temporada'),
    path("jugadora-valor-mercado/", api.obtener_valor_mercado, name="valor_mercado"),
    path('reporte-valores/', jugadoras.reporte_valores_mercado, name='reporte_valores'),

    # API endpoints for Equipos
    path('equiposall', equipos.equiposAll, name='equiposall'),
    path('equipoxid', equipos.equipoxid, name='equipoxid'),
    path('equiposxid', equipos.equiposxid, name='equiposxid'),
    path('equiposxliga', equipos.equiposxliga, name='equiposxliga'),
    path('equipoxnombre', equipos.equipoxnombre, name='equipoxnombre'),

    # API endpoints for Paises
    path('paisesall', paises.paisesall, name='paisesall'),
    path('paisesxid', paises.paisesxid, name='paisesxid'),
    path('paisxnombre', paises.paisxnombre, name='paisxnombre'),
    path('paisesconligas', paises.obtener_paises_con_ligas, name='paisesconligas'),
    path('ligasxid', ligas.ligasxid, name='ligasxid'),
    path('ligasxpais', ligas.ligasxpais, name='ligasxpais'),

    # API endpoints for Posiciones
    path('posicionesall', posiciones.posicionesall, name='posicionesall'),
    path('posicionxjugadora', posiciones.posicion_por_jugadora, name='posicionxjugadora'),
    path('posicionxnombre', posiciones.posicionxnombre, name='posicionxnombre'),

    # API endpoints for Trofeos
    path('jugadora_trofeos_individuales', trofeos.trofeos_individuales, name='jugadora_trofeos_individuales'),
    path('equipo_palmares', trofeos.equipo_palmares, name='equipo_palmares'),
    path('trofeosxid', trofeos.trofeosxid, name='trofeosxid'),

    path("club_players/", api.api_club_players, name="club_players"),
    path("update_mkvalue/", api.actualizar_valores_jugadoras, name="update_mkvalue"),
    path("actualizar_soccerdonna_url/", api.actualizar_soccerdonna_url, name="actualizar_soccerdonna_url"),
]