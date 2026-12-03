import { fetchJugadoraCompanyerasById, handleAutocompletePlayer, fetchJugadoraById } from "/static/futfem/js/jugadora.js";
import { updateRacha, obtenerUltimaRespuesta } from "/static/usuarios/js/rachas.js";
import { inicializarCounter, startCounter, stopCounter } from '/static/js/utils/counter.js';
import { Ganaste, crearPopupInicialJuego, resolverUrlMedia } from "/static/js/games/funciones-comunes.js";
import { cambiarImagenConFlip } from "/static/js/animations/generales.js";
import { cargarEstadoJuego, ejecutarFlujoContador } from "/static/js/games/ciclo-juego.js";

let jugadoraId, jugadoraObj, ultimaRespuesta;
let estadoPartida;
let currentRonda = 1;

let textoInput;
const imgJugadora = document.querySelector("#foto-jug .back img");

const STARTED_KEY = 'futfem_started_5';
const datosCartas = new WeakMap();

async function iniciar(dificultad = '') {
    const popup = document.getElementById('popup-ex');
    if (popup) {
        popup.style.display = 'none';
    }

    const btn = document.getElementById('botonVerificar');
    if (btn && !btn.dataset.boundVerify) {
        btn.addEventListener('click', checkJugadora);
        btn.dataset.boundVerify = '1';
    }

    const jugadora = await fetchData(5);
    jugadoraId = String(jugadora.idJugadora);
    jugadoraObj = await fetchJugadoraById(jugadoraId);

    const esMismoReto = localStorage.getItem(STARTED_KEY) === jugadoraId;
    if (!esMismoReto) {
        localStorage.removeItem('Attr8');
        currentRonda = 1;
    }

    localStorage.setItem('res8', jugadoraId);
    localStorage.setItem(STARTED_KEY, jugadoraId);

    // Recuperar ronda guardada si existe en Attr8
    try {
        const attrGuardado = JSON.parse(localStorage.getItem('Attr8') || 'null');
        if (attrGuardado && typeof attrGuardado === 'object' && !Array.isArray(attrGuardado)) {
            currentRonda = attrGuardado.ronda || 1;
        }
    } catch {
        currentRonda = 1;
    }

    const div = document.getElementById('compañeras');
    if (div) {
        div.classList.add(`id-${jugadoraId}`);
        div.setAttribute('Attr8', jugadoraId);
    }

    await ejecutarFlujoContador({
        juegoId: 'Futfem Relations',
        dificultad,
        tiempos: [1000000000000000000000, 60, 30],
        estado: {
            ...estadoPartida,
            resKey: 'res8',
            attrKey: 'Attr8',
        },
        onVictoria: async () => {
            await loadCompanyerasJugadoraById(jugadoraId);
            currentRonda = 5;
            revelarMisteriosa({ revelarTodas: true });
            stopCounter("Futfem Relations");
            Ganaste('compañeras');
        },
        onDerrota: companyerasPerder,
        onPrepararEnCurso: async () => {
            await loadCompanyerasJugadoraById(jugadoraId);
            gestionarRespuesta();
        },
        onEnCurso: async (segundos, startCounterFn) => {
            startCounterFn(segundos, "Futfem Relations", async () => {
                console.log("El contador llegó a 0. Ejecutando acción...");
                await companyerasPerder();
            });
        },
    });
}

const texto = gettext(
  'Adivina la futbolista misteriosa a partir de las compañeras con las que compartió vestuario. ¡Resuélvelo lo más rápido posible y mantén tu racha!'
);
const imagen = '/static/img/ComingSoon.webp';

async function play() {
    const jugadora = await fetchData(5);
    jugadoraId = String(jugadora.idJugadora);

    textoInput = document.getElementById('jugadoraInput');
    if (textoInput && !textoInput.dataset.boundAutocomplete) {
        textoInput.addEventListener('input', debounce(handleAutocompletePlayer, 300));
        textoInput.dataset.boundAutocomplete = '1';
    }

    estadoPartida = await cargarEstadoJuego({
        juegoId: 5,
        idObjetivo: jugadoraId,
        formatoRespuesta: 'json-object',
        valorResetRacha: '',
    });

    ultimaRespuesta = estadoPartida.ultimaRespuesta;

    const attrKey = estadoPartida.attrKey || 'Attr8';
    const resKey = estadoPartida.resKey || 'res8';

    const yaIniciadoEnObjetivo =
        localStorage.getItem(STARTED_KEY) === jugadoraId ||
        localStorage.getItem('res8') === jugadoraId ||
        localStorage.getItem(resKey) === jugadoraId;

    const tieneAttrGuardado = Boolean(localStorage.getItem(attrKey) || localStorage.getItem('Attr8'));

    if (estadoPartida.ganoPorRespuesta || !estadoPartida.esRetoNuevo || yaIniciadoEnObjetivo) {
        await iniciar('');
        return;
    }

    crearPopupInicialJuego('Futfem Relations', texto, imagen, '', iniciar);
}

play().then(r => r);

async function loadCompanyerasJugadoraById(id) {
    const candidatas = await fetchJugadoraCompanyerasById(id, 30);   // más candidatas
    const companyeras = priorizarEquiposDistintos(candidatas).slice(0, 5);
    console.log(companyeras);
    if (companyeras.length > 0) {
        displayCompanyeras(priorizarEquiposDistintos(companyeras));
    } else {
        console.warn('No se encontraron datos de compañeras para la jugadora con ID:', id);
    }
}

function displayCompanyeras(data) {
    const compisDiv = document.getElementById('compañeras');
    if (!compisDiv) return;
    compisDiv.innerHTML = '';

    data.forEach((item) => {
        const nombre = item.Nombre_Completo
            || [item.Nombre, item.Apellidos].filter(Boolean).join(' ')
            || gettext('Jugadora');
        const hayFoto = item.imagen && item.imagen !== '/img/predeterm.jpg';

        const flipContainer = document.createElement('div');
        flipContainer.classList.add('flip-container');
        if (item.color) flipContainer.style.setProperty('--compi-color', item.color);

        const flipper = document.createElement('div');
        flipper.classList.add('flipper');

        const front = document.createElement('div');
        front.classList.add('front');
        const mystery = document.createElement('img');
        mystery.src = '/static/img/predeterm.png';
        mystery.alt = gettext('Compañera misteriosa');
        front.appendChild(mystery);

        // Dorso sin src ni alt: se rellenan al revelar
        const back = document.createElement('div');
        back.classList.add('back');
        const foto = document.createElement('img');
        foto.classList.add('compi-foto');
        foto.alt = '';
        back.appendChild(foto);

        flipper.append(front, back);
        flipContainer.appendChild(flipper);

        const escudoUrl = resolverUrlMedia(item.escudo);
        if (escudoUrl) {
            const badge = document.createElement('div');
            badge.classList.add('compi-badge');
            const escudo = document.createElement('img');
            escudo.classList.add('compi-escudo');
            escudo.alt = '';
            escudo.onerror = () => badge.remove();
            badge.appendChild(escudo);
            flipContainer.appendChild(badge);
        }

        const fotoUrl = hayFoto ? item.imagen : '/static/img/predeterm.png';
        datosCartas.set(flipContainer, {
            nombre,
            equipo: item.nombre_equipo || '',
            foto: fotoUrl,
            escudo: escudoUrl || '',
        });

        // Precarga en memoria (no en el DOM) para que no haya parpadeo al voltear
        new Image().src = fotoUrl;
        if (escudoUrl) new Image().src = escudoUrl;

        compisDiv.appendChild(flipContainer);
    });
}

// Vuelca los datos al DOM y voltea la carta
function revelarCarta(container) {
    const d = datosCartas.get(container);
    if (!d) return;

    const foto = container.querySelector('.compi-foto');
    foto.src = d.foto;
    foto.alt = d.nombre;

    const escudo = container.querySelector('.compi-escudo');
    if (escudo) {
        escudo.src = d.escudo;
        escudo.alt = d.equipo;
    }

    container.dataset.tooltip = d.equipo ? `${d.nombre} · ${d.equipo}` : d.nombre;
    container.classList.add('revelada');
    container.querySelector('.flipper').classList.add('flipping');
}

// Pone la foto de la jugadora misteriosa y, opcionalmente, revela todas las compañeras
function revelarMisteriosa({ revelarTodas = false } = {}) {
    if (imgJugadora && jugadoraObj?.Imagen) {
        imgJugadora.src = jugadoraObj.Imagen;
    }
    if (revelarTodas) {
        document.querySelectorAll('#compañeras .flip-container:not(.revelada)')
            .forEach(revelarCarta);
    }
}

async function checkJugadora() {
    const textoInput = document.getElementById('jugadoraInput');
    const texto = textoInput.value.trim();
    const idJugadora = textoInput.getAttribute('data-id');
    const div = document.getElementById('compañeras');
    const idClass = `id-${idJugadora}`;
    const found = div.classList.contains(idClass);
    const resultDiv = document.getElementById('resultado');
    if (found) {
        gestionarAciertos(idJugadora);
        resultDiv.textContent = `${texto}`;
        revelarMisteriosa({ revelarTodas: true });
        await updateRacha(5, 1, localStorage.getItem('Attr8'));
        Ganaste('compañeras');
        stopCounter("Futfem Relations");
    }else {
        cambiarImagenFlipRonda(div);
        gestionarAciertos(idJugadora);
    }


}

function cambiarImagenFlipRonda(div) {
    if(currentRonda>4){
        cambiarImagenConFlip();
        return;
    }
    // Seleccionar todos los contenedores de flip dentro del div pasado como parámetro
    const flipContainers = div.querySelectorAll('.flip-container');
    console.log(flipContainers.length);
    if (flipContainers.length === 0) return;

    // Obtener el contenedor actual basado en el índice
    const container = flipContainers[currentRonda];

    const imagenTrasera = container.querySelector('.back img');
    const imagenFrontal = container.querySelector('.front img');

    // Añadir la clase para empezar el volteo
    revelarCarta(container);


    // Opcional: Si deseas cambiar la imagen frontal a la misma que la trasera después del volteo
    setTimeout(() => {


    }, 600); // Ajusta el tiempo según la duración de tu animación
    console.log(currentRonda)
    // Incrementar el índice para la próxima llamada
    currentRonda = currentRonda + 1;
}

function gestionarAciertos(idJugadora) {

    // Obtener objeto actual o crear estructura inicial
    let data = localStorage.getItem('Attr8');
    let gameState = data ? JSON.parse(data) : {
        ronda: currentRonda,
        answer: null
    };

    // Actualizar vidas
    gameState.ronda = currentRonda;

    // Guardar respuesta
    if (idJugadora === jugadoraId) {
        gameState.answer = idJugadora;
    } else if(currentRonda > 5){
        gameState.answer = `loss`+jugadoraId;
    }

    // Guardar en localStorage
    localStorage.setItem('Attr8', JSON.stringify(gameState));
}

function gestionarRespuesta() {
    const div = document.getElementById('compañeras');
    const flipContainers = div.querySelectorAll('.flip-container');
    
    // Recorremos desde la 0 hasta la ronda donde se quedó el usuario
    for (let i = 0; i < currentRonda; i++) {
        if (flipContainers[i]) revelarCarta(flipContainers[i]);
    }
}

async function companyerasPerder() {
    // Bloquear el botón y el input
    const boton = document.getElementById('botonVerificar');
    const resultDiv = document.getElementById('resultado');
    imgJugadora.src = jugadoraObj.Imagen;

    boton.disabled = true;
    textoInput.disabled = true;

    // Agregar un delay de 2 segundos (2000 ms)
    if(localStorage.length>0){
        await updateRacha(5, 0, localStorage.getItem('Attr8'));
    }
    setTimeout(() => {
        cambiarImagenConFlip();
    }, 1000);
}

// Ordena para que las primeras compañeras sean de equipos distintos.
// Reparte por equipo y las va sacando por turnos (una de cada equipo, luego otra de cada...).
function priorizarEquiposDistintos(data) {
    const porEquipo = new Map();

    data.forEach((item) => {
        const clave = item.equipo ?? item.nombre_equipo ?? 'sin-equipo';
        if (!porEquipo.has(clave)) porEquipo.set(clave, []);
        porEquipo.get(clave).push(item);
    });

    const colas = [...porEquipo.values()];
    const resultado = [];

    while (resultado.length < data.length) {
        colas.forEach((cola) => {
            if (cola.length) resultado.push(cola.shift());
        });
    }

    return resultado;
}