/**
 * ============================================================================
 *  FUTFEM BINGO
 * ----------------------------------------------------------------------------
 *  Se muestra una jugadora al azar y hay que colocarla en una casilla del
 *  tablero (país, club, liga o edad) que encaje con su perfil. El juego se gana
 *  al completar las 12 casillas.
 *
 *  Estructura del archivo:
 *    1. Imports y constantes
 *    2. Estado del módulo
 *    3. Ciclo de vida del juego (play / iniciar)
 *    4. Pool de jugadoras y skip
 *    5. Mostrar la jugadora actual
 *    6. Tablero: clics y validación
 *    7. Tablero: aspecto de las celdas
 *    8. Persistencia (localStorage)
 *    9. Fin de la partida
 *
 *  Globales externas que se asumen disponibles: fetchData, gettext, gsap,
 *  iniciarHoverFondos.
 * ============================================================================
 */

// ============================================================================
// 1. IMPORTS Y CONSTANTES
// ============================================================================

import { victory, wrong, correct } from "/static/js/sounds.js";
import { Ganaste, calcularEdad } from "/static/js/games/funciones-comunes.js";
import { cargarEstadoJuego, ejecutarFlujoContador } from "/static/js/games/ciclo-juego.js";

/** Claves de localStorage usadas por el juego. */
const KEY_ULTIMA_JUGADORA = 'last-player-bingo'; // última jugadora mostrada
const KEY_PARTIDA = 'Attr6';                      // celdas ya rellenadas
const KEY_RESPUESTA = 'res6';                     // id del reto de hoy

/** Tiempo límite "infinito" para la dificultad normal (sin cuenta atrás). */
const TIEMPO_SIN_LIMITE = 180000000000000000000000000000000000000000000000000000000000;

/** Tiempos (en segundos) por dificultad: [normal, difícil, extremo]. */
const TIEMPOS_BINGO = [TIEMPO_SIN_LIMITE, 120, 60];

/** Número de celdas del tablero. */
const TOTAL_CELDAS = 12;

const skipButton = document.querySelector('.skip-button');

// ============================================================================
// 2. ESTADO DEL MÓDULO
// ============================================================================

// --- Reto del día ---
let idres;                 // id del reto (países + clubes + ligas concatenados)
let paises, clubes, ligas; // criterios del tablero de hoy
let estadoPartida;         // estado devuelto por cargarEstadoJuego
let ultimaRespuesta;

// --- Jugadora en pantalla ---
let currentPlayerData;     // datos de la jugadora actual (para validar clics)
let jugadoraAnterior = null; // id de la jugadora mostrada, para no repetirla

// --- Pool de jugadoras ---
let jugadorasCache = [];   // jugadoras que aún se pueden mostrar
let indexJugadora = 0;     // puntero circular dentro del pool
let poolCargado = false;   // true cuando ya se ha pedido el pool al servidor
const jugadorasColocadas = new Set(); // ids de jugadoras ya puestas en el tablero

// --- Control de skip (evita llamadas solapadas) ---
let skipEnCurso = false;
let skipPendiente = false;

// ============================================================================
// 3. CICLO DE VIDA DEL JUEGO
// ============================================================================

/**
 * Prepara el reto del día y decide si mostrar el popup inicial o entrar
 * directamente a la partida (si ya estaba empezada o terminada).
 */
async function play() {
    const datosReto = await fetchData(6);
    paises = datosReto.paises.slice(0, 3);
    clubes = datosReto.equipos.slice(0, 3);
    ligas = datosReto.ligas.slice(0, 3);
    idres = [...paises, ...clubes, ...ligas].map(String).join('');

    estadoPartida = await cargarEstadoJuego({
        juegoId: 6,
        idObjetivo: idres,
        formatoRespuesta: 'json-array',
        valorResetRacha: '',
        // Reto nuevo: la última jugadora guardada es de otro día
        onNuevoReto: () => localStorage.removeItem(KEY_ULTIMA_JUGADORA),
    });

    ultimaRespuesta = estadoPartida.ultimaRespuesta;

    // Partida ya ganada: se muestra el tablero sin botón de skip
    if (estadoPartida.ganoPorRespuesta) {
        if (skipButton) skipButton.style.display = 'none';
        await iniciar('');
        return;
    }

    // Partida de hoy ya empezada: se retoma sin popup
    if (!estadoPartida.esRetoNuevo) {
        await iniciar('');
        return;
    }

    // Reto nuevo: popup de bienvenida y, al aceptarlo, se inicia
    const { crearPopupInicialJuego } = await import('/static/js/games/funciones-comunes.js');
    const texto = gettext('Recibe futbolistas al azar y colócalas en las casillas de equipo, país o liga que encajen con su trayectoria. ¡Llena el tablero y canta bingo!');
    const imagen = '/static/img/Bingo.webp';

    crearPopupInicialJuego(gettext('Futfem Bingo'), texto, imagen, '', iniciar);
}

/**
 * Arranca la partida: pinta el tablero, muestra la primera jugadora,
 * restaura las celdas guardadas y lanza el contador.
 * @param {string} dificultad - Dificultad elegida en el popup.
 */
async function iniciar(dificultad = '') {
    const popup = document.getElementById('popup-ex');
    const btn = document.getElementsByClassName('skip-button')[0];
    const { ponerBanderas, ponerLigas, ponerClubes, ponerEdades } =
        await import('/static/js/games/funciones-comunes.js');
    const { updateRacha } = await import('/static/usuarios/js/rachas.js');
    const { stopCounter } = await import('/static/js/utils/counter.js');

    // Se exponen en window para usarlas desde los manejadores de clic
    window.updateRacha = updateRacha;
    window.stopCounter = stopCounter;

    // Jugadoras ya colocadas en partidas anteriores del mismo día
    cargarColocadas();

    // Botón de skip (se enlaza una sola vez)
    if (btn && !btn.dataset.boundSkip) {
        btn.addEventListener('click', () => skipPlayer(paises, clubes, ligas));
        btn.dataset.boundSkip = '1';
    }
    if (popup) popup.style.display = 'none';

    // Jugadora inicial: se retoma la última si no está ya colocada
    const guardada = localStorage.getItem(KEY_ULTIMA_JUGADORA);
    const ultima = guardada ? JSON.parse(guardada) : null;

    if (ultima && !jugadorasColocadas.has(Number(ultima.id))) {
        // Se marca como anterior para que el primer skip no la repita
        jugadoraAnterior = ultima.id;
        mostrarJugadora(ultima);
    } else {
        skipPlayer(paises, clubes, ligas);
    }

    // Cabeceras del tablero: banderas, ligas, clubes y edades
    await Promise.all([
        ponerBanderas(paises, ["c21", "c32", "c33"]),
        ponerLigas(ligas, ["c13", "c34", "c23"]),
        ponerClubes(clubes, ["c12", "c14", "c31"]),
    ]);
    ponerEdades(
        ["c24", "c22", "c11"],
        ['/static/img/edades/mayor30.png', '/static/img/edades/igual25.png', '/static/img/edades/menor20.png']
    );

    localStorage.setItem(KEY_RESPUESTA, idres);

    // Pequeño retardo para que el tablero esté pintado antes de restaurarlo
    setTimeout(async () => {
        await Promise.all([
            colocarAciertos(),
            iniciarHoverFondos(),
        ]);

        const tableroCompleto = comprobarFotosEnCeldas();

        await ejecutarFlujoContador({
            juegoId: 'bingo',
            dificultad,
            tiempos: TIEMPOS_BINGO,
            estado: {
                ...estadoPartida,
                // En Bingo la victoria depende de tener todas las celdas completas
                ganoPorRespuesta: Boolean(tableroCompleto),
            },
            victoriaExtra: true,
            onDerrota: bingoPerder,
            onPrepararEnCurso: async () => initBingoEvents(paises, clubes, ligas),
            onEnCurso: async (segundos, startCounter) => {
                startCounter(segundos, "bingo", bingoPerder);
            },
        });
    }, 500);
}

// ============================================================================
// 4. POOL DE JUGADORAS Y SKIP
// ============================================================================

/**
 * Pide al servidor el pool cerrado de jugadoras para los criterios de hoy y lo
 * guarda en `jugadorasCache`, descartando las que ya están colocadas.
 * @returns {Promise<boolean>} true si el pool quedó cargado.
 */
async function cargarPool(paises, clubes, ligas) {
    const url = new URL('../api/jugadoras_poll', window.location.origin);
    paises.forEach(p => url.searchParams.append('nacionalidades[]', p));
    clubes.forEach(c => url.searchParams.append('equipos[]', c));
    ligas.forEach(l => url.searchParams.append('ligas[]', l));

    try {
        const response = await fetch(url);
        if (!response.ok) throw new Error('Error en la respuesta del servidor');

        const data = await response.json();
        if (!Array.isArray(data) || data.length === 0) {
            console.warn('No se encontraron jugadoras para el Bingo.');
            return false;
        }

        jugadorasCache = data.filter(j => !jugadorasColocadas.has(Number(j.id)));
        indexJugadora = 0;
        poolCargado = true;

        console.log(`Pool del Bingo creado: ${jugadorasCache.length} jugadoras`);
        return true;
    } catch (error) {
        console.error('Error obteniendo el pool del Bingo:', error);
        return false;
    }
}

/**
 * Pasa a la siguiente jugadora del pool.
 *
 * Las llamadas se serializan: si se invoca mientras otra está en curso (por
 * ejemplo, skip justo después de acertar), no se pierde, sino que se ejecuta
 * una vez cuando termine la actual.
 */
export async function skipPlayer(paises, clubes, ligas) {
    if (skipEnCurso) {
        skipPendiente = true;
        return;
    }

    skipEnCurso = true;
    try {
        do {
            skipPendiente = false;
            await mostrarSiguienteJugadora(paises, clubes, ligas);
        } while (skipPendiente);
    } finally {
        skipEnCurso = false;
    }
}

/**
 * Busca la siguiente jugadora válida y la muestra.
 * Recorre el pool de forma circular desde `indexJugadora` y salta:
 *   - las jugadoras ya colocadas,
 *   - la que está en pantalla,
 *   - las que no se pueden mostrar (sin trayectoria, error de red...).
 */
async function mostrarSiguienteJugadora(paises, clubes, ligas) {
    requestAnimationFrame(() => iniciarHoverFondos());

    // Primera vez: se pide el pool al servidor
    if (!poolCargado && !(await cargarPool(paises, clubes, ligas))) return;

    if (jugadorasCache.length === 0) {
        console.log('Todas las jugadoras del pool están colocadas.');
        return;
    }

    // Copia del pool en orden circular, empezando por el puntero. Se trabaja
    // sobre una copia porque el pool puede cambiar mientras se espera a la red.
    const orden = [
        ...jugadorasCache.slice(indexJugadora),
        ...jugadorasCache.slice(0, indexJugadora),
    ];
    const hayVarias = orden.length > 1;

    for (const candidata of orden) {
        if (jugadorasColocadas.has(Number(candidata.id))) continue;
        if (hayVarias && candidata.id === jugadoraAnterior) continue;

        // Si no se puede mostrar (p. ej. sin trayectoria), se prueba la siguiente
        const mostrada = await mostrarJugadora(candidata);
        if (!mostrada) continue;

        jugadoraAnterior = candidata.id;

        // El puntero apunta a la jugadora siguiente a la mostrada
        const pos = jugadorasCache.findIndex(j => j.id === candidata.id);
        if (pos !== -1) indexJugadora = (pos + 1) % jugadorasCache.length;
        return;
    }

    console.log('No hay ninguna jugadora disponible para mostrar.');
}

/**
 * Quita una jugadora del pool y la marca como colocada para que no vuelva a
 * salir, ni siquiera tras recargar la página.
 * @param {number|string} idJugadora
 */
function eliminarJugadoraDelPool(idJugadora) {
    const pos = jugadorasCache.findIndex(j => String(j.id) === String(idJugadora));

    if (pos !== -1) {
        jugadorasCache.splice(pos, 1);
        // Si la eliminada estaba antes del puntero, todo se desplaza una posición
        if (pos < indexJugadora) indexJugadora--;
    }
    if (indexJugadora >= jugadorasCache.length) indexJugadora = 0;

    jugadorasColocadas.add(Number(idJugadora));
}

// ============================================================================
// 5. MOSTRAR LA JUGADORA ACTUAL
// ============================================================================

/**
 * Carga los datos de una jugadora y la muestra en pantalla.
 * Rellena `currentPlayerData`, que es lo que se usa para validar los clics.
 *
 * @param {Object} jugadora - Elemento del pool (id, nombre, imagen, Nacimiento).
 * @returns {Promise<boolean>} true si se mostró; false si faltan datos o hubo error.
 */
async function mostrarJugadora(jugadora) {
    try {
        const edad = calcularEdad(jugadora.Nacimiento);
        const { fetchJugadoraNacionalidadById, fetchJugadoraTrayectoriaById } =
            await import("/static/futfem/js/jugadora.js");

        const [pais, equipos] = await Promise.all([
            fetchJugadoraNacionalidadById(jugadora.id),
            fetchJugadoraTrayectoriaById(jugadora.id),
        ]);

        if (!equipos || equipos.length === 0) {
            console.error('No se encontraron equipos para la jugadora:', jugadora.nombre);
            return false;
        }

        currentPlayerData = {
            id: jugadora.id,
            nombre: jugadora.nombre,
            pais,
            edad,
            trayectoria: equipos.map(e => e.equipo),
            liga: equipos.map(e => e.liga),
            foto: jugadora.imagen,
        };

        const tieneImagenValida =
            jugadora.imagen && jugadora.imagen !== 'null' && jugadora.imagen !== '';

        document.getElementById("player-name").textContent = jugadora.nombre;
        const img = document.getElementById("player-image");
        img.src = tieneImagenValida ? jugadora.imagen : "/static/img/predeterm.jpg";
        img.className = jugadora.id;

        localStorage.setItem(KEY_ULTIMA_JUGADORA, JSON.stringify(jugadora));
        return true;
    } catch (error) {
        console.error('Error mostrando la jugadora:', jugadora?.nombre, error);
        return false;
    }
}

// ============================================================================
// 6. TABLERO: CLICS Y VALIDACIÓN
// ============================================================================

/**
 * Registra el manejador de clics del tablero. Se llama una sola vez.
 */
function initBingoEvents(paises, clubes, ligas) {
    const table = document.querySelector('table');

    table.addEventListener('click', (event) => {
        // Celda más cercana al clic (por si se pulsa un elemento interior)
        const cell = event.target.closest('td');

        // Se ignora si no es una celda, no hay jugadora o la celda ya está rellena
        if (!cell || !currentPlayerData || cell.classList.contains('correcto')) return;

        if (handleCellClick(cell, currentPlayerData)) {
            cell.classList.add('correcto');
            skipPlayer(paises, clubes, ligas); // siguiente jugadora
        } else {
            cell.classList.add('tremble');
            wrong.currentTime = 0;
            wrong.play();
            setTimeout(() => cell.classList.remove('tremble'), 500);
        }
    });
}

/**
 * Comprueba si la jugadora encaja en la celda y, si es así, la coloca.
 *
 * @param {HTMLTableCellElement} cell
 * @param {Object} jugador - `currentPlayerData`.
 * @returns {boolean} true si la jugadora encaja.
 */
function handleCellClick(cell, jugador) {
    const img = cell.querySelector('img');
    if (!img) {
        console.log("No hay imagen en esta celda.");
        return false;
    }

    if (!jugadoraEncajaEnCelda(img, jugador)) {
        if (typeof wrong !== 'undefined') wrong.play();
        return false;
    }

    // Acierto: se pinta, se guarda y se retira del pool
    bloquearCeldaEstilo(cell, jugador.foto);
    gestionarAciertos(cell.id, jugador.foto, jugador.id);
    eliminarJugadoraDelPool(jugador.id);
    if (typeof correct !== 'undefined') correct.play();

    // ¿Tablero completo? -> victoria
    if (comprobarFotosEnCeldas()) {
        window.stopCounter('bingo');
        if (typeof victory !== 'undefined') victory.play();
        window.updateRacha(6, 1, localStorage.getItem(KEY_PARTIDA));
        Ganaste('bingo');
    }

    return true;
}

/**
 * Regla de validación de una celda. El tipo de criterio se deduce de la clase
 * de la imagen de cabecera de la celda:
 *   - "pais<id>"            -> nacionalidad primaria de la jugadora
 *   - "liga<id>"            -> alguna liga de su trayectoria
 *   - "club<id>"            -> algún club de su trayectoria
 *   - "EdadMenor/Mayor/Igual<N>" -> comparación con su edad
 *
 * @param {HTMLImageElement} img
 * @param {Object} jugador
 * @returns {boolean}
 */
function jugadoraEncajaEnCelda(img, jugador) {
    const clase = img.className;
    const claseMin = clase.toLowerCase();

    if (claseMin.includes('pais')) {
        return Boolean(jugador.pais) && clase === `pais${jugador.pais.Pais}`;
    }

    if (claseMin.includes('liga')) {
        return Array.isArray(jugador.liga)
            && jugador.liga.some(liga => `liga${liga}` === clase);
    }

    if (claseMin.includes('club')) {
        return Array.isArray(jugador.trayectoria)
            && jugador.trayectoria.some(club => `club${club}` === clase);
    }

    if (claseMin.includes('edad')) {
        const claseRegla = Array.from(img.classList).find(cls =>
            cls.startsWith('EdadMenor') || cls.startsWith('EdadMayor') || cls.startsWith('EdadIgual')
        );
        if (!claseRegla) return false;

        const valor = parseInt(claseRegla.replace(/\D/g, ''), 10); // solo los números
        if (claseRegla.startsWith('EdadMenor')) return jugador.edad < valor;
        if (claseRegla.startsWith('EdadMayor')) return jugador.edad > valor;
        return jugador.edad === valor; // EdadIgual
    }

    return false;
}

// ============================================================================
// 7. TABLERO: ASPECTO DE LAS CELDAS
// ============================================================================

/**
 * Marca una celda como rellena: atenúa su fondo y superpone la foto de la
 * jugadora con una pequeña animación.
 *
 * @param {HTMLTableCellElement} celda
 * @param {string} jugadoraImagen - URL de la foto de la jugadora.
 */
function bloquearCeldaEstilo(celda, jugadoraImagen) {
    if (!celda) {
        console.error("Celda no válida.");
        return;
    }

    celda.classList.add('blocked');
    celda.style.position = 'relative';

    // Imagen de cabecera de la celda (escudo, bandera...): se atenúa
    const imgFondo = celda.querySelector('img:not(.player-imagen)');
    if (imgFondo) imgFondo.classList.add('background-img');

    // Texto de la celda (si lo hay): también se atenúa
    const span = celda.querySelector('span');
    if (span) span.classList.add('background-img');

    // Evita duplicar la foto si la celda ya se había rellenado
    if (celda.querySelector('img.player-imagen')) return;

    const playerImg = document.createElement('img');
    playerImg.src = jugadoraImagen || '/static/img/predeterm.png';
    playerImg.alt = 'Jugador';
    playerImg.classList.add('player-imagen');
    playerImg.style.zIndex = 3;
    playerImg.style.position = 'absolute';
    playerImg.style.opacity = 1;
    celda.appendChild(playerImg);

    gsap.to(playerImg, {
        opacity: 1,
        scale: 1,
        duration: 0.4,
        ease: "back.out(1.7)",
    });
}

/**
 * Indica si el tablero está completo: todas las celdas "cXX" tienen
 * exactamente 2 imágenes (la de cabecera y la de la jugadora colocada).
 * @returns {boolean}
 */
function comprobarFotosEnCeldas() {
    const celdas = document.querySelectorAll('td[id^="c"]');
    return Array.from(celdas).every(celda => celda.querySelectorAll('img').length === 2);
}

// ============================================================================
// 8. PERSISTENCIA (localStorage)
// ============================================================================

/**
 * Lee la partida guardada. Siempre devuelve un array, aunque el contenido
 * esté ausente o corrupto.
 * @returns {Array<{celda: string, foto: string, jugadoraId?: number, answer?: string}>}
 */
function leerPartida() {
    try {
        const grid = JSON.parse(localStorage.getItem(KEY_PARTIDA) || '[]');
        return Array.isArray(grid) ? grid : [];
    } catch {
        return [];
    }
}

/**
 * Guarda un acierto: celda, foto y jugadora colocada. En la última celda añade
 * `answer` para dejar constancia de la victoria.
 */
function gestionarAciertos(celda, foto, jugadoraId) {
    const grid = leerPartida();

    const item = { celda, foto, jugadoraId };
    if (grid.length === TOTAL_CELDAS - 1) item.answer = idres;

    grid.push(item);
    localStorage.setItem(KEY_PARTIDA, JSON.stringify(grid));
}

/**
 * Recupera las jugadoras ya colocadas para no volver a mostrarlas tras recargar.
 * (Las entradas antiguas sin `jugadoraId` se ignoran.)
 */
function cargarColocadas() {
    leerPartida().forEach(item => {
        if (item.jugadoraId != null) jugadorasColocadas.add(Number(item.jugadoraId));
    });
}

/**
 * Restaura en el tablero las celdas guardadas y detecta si la partida ya
 * estaba completa.
 */
async function colocarAciertos() {
    const { stopCounter } = await import('/static/js/utils/counter.js');

    if (comprobarFotosEnCeldas()) {
        stopCounter('bingo');
        Ganaste('bingo');
    }

    leerPartida().forEach(({ celda, foto }) => {
        bloquearCeldaEstilo(document.getElementById(celda), foto);
    });
}

// ============================================================================
// 9. FIN DE LA PARTIDA
// ============================================================================

/**
 * Derrota (se acabó el tiempo): bloquea el tablero y el skip, y registra la
 * racha perdida.
 */
async function bingoPerder() {
    const boton = document.querySelector('.skip-button');
    const resultDiv = document.getElementById('resultado');

    // Las celdas dejan de responder a clics
    document.querySelectorAll('td').forEach(celda => {
        celda.style.pointerEvents = 'none';
    });
    if (boton) boton.disabled = true;
    resultDiv.textContent = gettext('Has perdido');

    // Se marca la derrota en la última entrada guardada (si hay alguna)
    const grid = leerPartida();
    if (grid.length > 0) {
        grid[grid.length - 1].answer = 'loss' + idres;
        localStorage.setItem(KEY_PARTIDA, JSON.stringify(grid));
    }

    if (localStorage.length > 0) {
        await window.updateRacha(6, 0, localStorage.getItem(KEY_PARTIDA));
    }
}

// ============================================================================
// ARRANQUE
// ============================================================================

play();