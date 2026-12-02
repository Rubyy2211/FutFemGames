import { updateRacha, obtenerUltimaRespuesta } from "/static/usuarios/js/rachas.js";
import { handleAutocompletePlayer, cargarJugadoraDatos } from "/static/futfem/js/jugadora.js";
import { Ganaste, crearPopupInicialJuego } from "/static/js/games/funciones-comunes.js";
import { victory } from "/static/js/sounds.js";
import { cargarEstadoJuego, ejecutarFlujoContador } from "/static/js/games/ciclo-juego.js";

const texto = gettext(
  'Elige una jugadora y usa las 6 pistas para afinar: descubre qué coincide y si es mayor o más alta que tu intento. ¡Tienes 10 intentos para adivinarla y mantener tu racha!'
);
const imagen = '/static/img/ComingSoon.webp';
const btn = document.getElementById('botonVerificar');
const div = document.getElementById('game-results');
const vidasContainer = document.getElementById('vidas');
const input = document.getElementById('jugadoraInput');

if (input && !input.dataset.boundAutocomplete) {
    input.addEventListener('input', handleAutocompletePlayer);
    input.dataset.boundAutocomplete = '1';
}

let jugadora;
let answer;
let vidas = 10;
let jugadoraId;
let jugadorasProhibidas = [];
let ultimaRespuesta = null;
let estadoPartida;
const jugadorasUsadas = new Set();
const CAMPOS = ['equipo', 'edad', 'pie', 'altura', 'pais', 'posicion'];
const RANGOS = { edad: { min: null, max: null }, altura: { min: null, max: null } };
const UNIDAD = { edad: '', altura: ' cm' };
const IMG_DEFAULT = '/static/img/predeterm.jpg';

async function iniciar(dificultad = '') {
    if (btn && !btn.dataset.boundVerify) {
        btn.addEventListener('click', verificar);
        btn.dataset.boundVerify = '1';
    }

    const popup = document.getElementById('popup-ex');
    if (popup) {
        popup.style.display = 'none';
    }

    const datosObjetivo = await fetchData(3);
    jugadoraId = String(datosObjetivo.idJugadora);
    localStorage.setItem('res3', jugadoraId);

    if (vidasContainer) {
        vidasContainer.textContent = gettext('Vidas restantes: ') + vidas;
    }

    await ejecutarFlujoContador({
        juegoId: 'Guess Player',
        dificultad,
        tiempos: [0, 0, 0],
        estado: estadoPartida,
        iniciarContadorEnCurso: false,
        onVictoria: async () => {
            jugadora = await cargarJugadoraDatos(jugadoraId, false);
            await colocarAciertos();
            console.log('ganaste');
        },
        onDerrota: adivinaJugadoraPerder,
        onPrepararEnCurso: async () => {
            jugadora = await cargarJugadoraDatos(jugadoraId, false);
            await colocarAciertos();
        },
    });
}

async function play() {
    const datosObjetivo = await fetchData(3);
    jugadoraId = String(datosObjetivo.idJugadora);

    estadoPartida = await cargarEstadoJuego({
        juegoId: 3,
        idObjetivo: jugadoraId,
        formatoRespuesta: 'json-object',
        valorResetRacha: '',
        onNuevoReto: () => {
            jugadorasProhibidas.pop();
        },
    });

    ultimaRespuesta = estadoPartida.ultimaRespuesta;

    if (estadoPartida.ganoPorRespuesta || !estadoPartida.esRetoNuevo) {
        await iniciar('');
        return;
    }

    crearPopupInicialJuego('Guess Player', texto, imagen, '', iniciar);
}

play().then(r => r);

function initDrawer() {
    const drawer = document.getElementById('lo-que-sabes-drawer');
    const toggleBtn = document.getElementById('toggle-lo-que-sabes');
    const closeBtn = document.getElementById('close-lo-que-sabes');
    console.log('initDrawer ejecutado', drawer, toggleBtn);
    if (!drawer || !toggleBtn) {
        console.warn('Drawer "lo que sabes" no encontrado');
        return;
    }

    const setOpen = (open) => {
        drawer.classList.toggle('is-open', open);
        toggleBtn.setAttribute('aria-expanded', String(open));
    };

    toggleBtn.addEventListener('click', (e) => {
        console.log('click toggle');
        e.stopPropagation();
        setOpen(!drawer.classList.contains('is-open'));
    });

    closeBtn?.addEventListener('click', (e) => {
        e.stopPropagation();
        setOpen(false);
    });

    document.addEventListener('click', (e) => {
        if (drawer.classList.contains('is-open') && !drawer.contains(e.target)) {
            setOpen(false);
        }
    });
}

function initSlider() {
    const track = document.getElementById('game-results');
    const prev = document.getElementById('slider-prev');
    const next = document.getElementById('slider-next');
    const dots = document.getElementById('game-dots');
    if (!track || !prev || !next || !dots) return;

    const items = () => [...track.querySelectorAll(':scope > .jugadora-item')];
    const index = () => {
        const centro = track.scrollLeft + track.clientWidth / 2;
        let mejor = 0, dist = Infinity;
        items().forEach((it, i) => {
            const d = Math.abs(it.offsetLeft + it.offsetWidth / 2 - centro);
            if (d < dist) { dist = d; mejor = i; }
        });
        return mejor;
    };

    const goTo = (i) => {
        const it = items()[i];
        if (!it) return;
        track.scrollTo({
            left: it.offsetLeft - (track.clientWidth - it.offsetWidth) / 2,
            behavior: 'smooth',
        });
    };

    const sync = () => {
        const i = index();
        items().forEach((it, k) => it.classList.toggle('is-active', k === i));
        [...dots.children].forEach((d, k) => d.classList.toggle('is-active', k === i));
        prev.disabled = i <= 0;
        next.disabled = i >= items().length - 1;
    };

    // Pulsar una tarjeta lateral la centra
    track.addEventListener('click', (e) => {
        const it = e.target.closest('.jugadora-item');
        if (it && !it.classList.contains('is-active')) goTo(items().indexOf(it));
    });

    const renderDots = () => {
        const lista = items();
        dots.replaceChildren(...lista.map((_, i) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'slider-dot';
            b.setAttribute('aria-label', String(i + 1));
            b.addEventListener('click', () => goTo(i));
            return b;
        }));
        dots.hidden = lista.length < 2;
        sync();
    };

    prev.addEventListener('click', () => goTo(index() - 1));
    next.addEventListener('click', () => goTo(index() + 1));
    track.addEventListener('scroll', sync, { passive: true });
    window.addEventListener('resize', sync);

    // Cada intento nuevo (o la recarga de la partida) añade items al principio:
    // se regeneran los puntos y se vuelve al más reciente
    new MutationObserver(() => {
        renderDots();
        goTo(0);
        track.scrollLeft = items()[0]?.offsetLeft - (track.clientWidth - items()[0].offsetWidth) / 2 || 0;
        requestAnimationFrame(sync);
    }).observe(track, { childList: true });

    renderDots();
}

initSlider();

initDrawer();

// Compara un intento con la jugadora objetivo y guarda el resultado en el propio intento
function evaluarIntento(intento) {
    return Object.assign(intento, {
        edad: compararMayorMenorIgual(jugadora.edad, intento.edad, 'edad'),
        altura: compararMayorMenorIgual(jugadora.altura, intento.altura, 'altura'),
        equipo: compararIgualONo(jugadora.equipo, intento.equipo, 'equipo'),
        pais: compararIgualONo(jugadora.pais, intento.pais, 'pais'),
        pie: compararIgualONo(jugadora.pie, intento.pie, 'pie'),
        posicion: compararIgualONo(jugadora.Posiciones[0].id, intento.Posiciones[0].id, 'posicion'),
    });
}

function textoCampo(j, campo) {
    if (campo === 'altura') return `${j.altura.altura} cm`;
    if (campo === 'posicion') return j.Posiciones[0].abreviatura;
    return j[campo][campo];
}

function rellenarEscudo(root, j) {
    const escudo = root.querySelector('.equipo-escudo');
    escudo.src = j.equipo?.equipo.escudo || IMG_DEFAULT;
    escudo.style.display = '';
}

function rellenarBandera(root, j) {
    const iso = j.nacionalidad?.iso || j.pais_iso;
    if (iso) root.querySelector('.fi')?.classList.add(`fi-${iso.toLowerCase()}`);
}

function formatearRango({ min, max }, unidad) {
    if (min !== null && max !== null) return `${min} – ${max}${unidad}`;
    if (min !== null) return `≥ ${min}${unidad}`;
    if (max !== null) return `≤ ${max}${unidad}`;
    return '?';
}

// Estrecha el intervalo conocido de edad/altura con el resultado de un intento
function actualizarRango(el, j, campo) {
    const r = RANGOS[campo];
    const valor = j[campo][campo];

    if (j[campo].res === 'mayor') r.min = Math.max(r.min ?? -Infinity, valor + 1);
    if (j[campo].res === 'menor') r.max = Math.min(r.max ?? Infinity, valor - 1);

    // Si el intervalo se cierra en un solo valor, ya se conoce
    const exacto = r.min !== null && r.min === r.max;
    el.classList.toggle('sabes-conocido', exacto);
    el.querySelector(`.${campo}-texto`).textContent =
        exacto ? `${r.min}${UNIDAD[campo]}` : formatearRango(r, UNIDAD[campo]);
}

// Panel "Lo que sabes": marca solo los campos acertados
function actualizarLoQueSabes(j) {
    const panel = document.getElementById('game-info');
    if (!panel) return;

    CAMPOS.forEach(campo => {
        const el = panel.querySelector(`.${campo}`);
        const res = j[campo].res;

        // Edad y altura sin acertar: mostrar el intervalo conocido
        if (campo in RANGOS && res !== 'igual') {
            actualizarRango(el, j, campo);
            return;
        }
        if (res !== 'igual') return;

        el.classList.add('sabes-conocido');

        const txt = el.querySelector(`.${campo}-texto`);
        if (txt) txt.textContent = textoCampo(j, campo);

        if (campo === 'equipo') {
            rellenarEscudo(el, j);
            el.querySelector('.equipo-nombre').textContent = j.equipo.equipo.nombre;
        }
        if (campo === 'pais') {
            rellenarBandera(el, j);
            el.querySelector('.nacionalidad').textContent = j.nacionalidad?.nombre ?? '';
        }
    });

    if (String(j.id) === jugadoraId) {
        panel.querySelector('.player-img').src = j.imagen || IMG_DEFAULT;
        panel.querySelector('.nombre').textContent = j.nombre_completo;
    }
}

async function verificar(){
    if(vidas<=0){
        updateRacha(3, 0, localStorage.getItem('Attr3'))
        return;
    }
    // 1. Validar entrada
    const nombreJugadora = validarEntrada();
    if (!nombreJugadora) return;

    const jugadoraAnswer = evaluarIntento(await obtenerJugadora(nombreJugadora));
    displayRespuesta(jugadoraAnswer);

    if(nombreJugadora === jugadoraId){
        victory.play()
        gestionarAciertos(nombreJugadora);
        updateRacha(3, 1, localStorage.getItem('Attr3'))
        Ganaste('Guess Player');
    }else{
        vidas--;
        gestionarAciertos(nombreJugadora)
        vidasContainer.textContent = gettext('Vidas restantes: ') + vidas;
        if(vidas===0){
            //ponerBanderas()
            console.log('perdiste')
        }
    }


}

    function validarEntrada() {
        input.value = "";
        const nombreJugadora = input.getAttribute('data-id');
        input.removeAttribute('data-id'); // Limpia el ID seleccionado para no reutilizarlo sin elegir de nuevo

        if (!nombreJugadora) {
            alert(gettext("Por favor, introduce el nombre de la jugadora."));
            return null;
        }

        const idNormalizado = String(nombreJugadora).trim();

        if (jugadorasProhibidas.includes(idNormalizado)) {
            console.log(`La jugadora "${idNormalizado}" está prohibida.`);
            return null;
        }

        if (jugadorasUsadas.has(idNormalizado)) {
            alert(gettext("Ya has probado esa jugadora."));
            return null;
        }

        jugadorasUsadas.add(idNormalizado);
        return idNormalizado;
    }

    async function obtenerJugadora(id){
        const jugadora = await cargarJugadoraDatos(id, false)
        return jugadora;
    }

    function displayRespuesta(jugadora, insertarDirecto = true) {
        const clone = document.getElementById('jugadora-template').content.cloneNode(true);

        if (!jugadorasProhibidas.includes(jugadora.id)) {
            jugadorasProhibidas.push(jugadora.id);
        }

        clone.querySelector('.player-img').src = jugadora.imagen || IMG_DEFAULT;
        clone.querySelector('.nombre').textContent = jugadora.nombre_completo;
        rellenarEscudo(clone, jugadora);
        rellenarBandera(clone, jugadora);

        CAMPOS.forEach(campo => {
            clone.querySelector(`.${campo}`)?.classList.add(jugadora[campo].res);
            const txt = clone.querySelector(`.${campo}-texto`);
            if (txt) txt.textContent = textoCampo(jugadora, campo);
        });

        actualizarLoQueSabes(jugadora);

        if (insertarDirecto) {
            document.getElementById('game-results').prepend(clone);
        }
        return clone;
    }

    function compararMayorMenorIgual(item1, item2, tipo){
        let res = { [tipo]:item2, "res": null }

        if(item1>item2){
            res.res = "mayor"
        }else if(item1<item2){
            res.res = "menor"
        }else{
            res.res = "igual"
        }
        return res;
    }

    function compararIgualONo(item1, item2, tipo){
        let res = { [tipo]:item2, "res": null }

        let e1 = item1;
        let e2 = item2;

        if (typeof item1 === "object" && item1) {
            e1 = item1.id
            e2 = item2.id
        }
        if(e1===e2){
            res.res = "igual"
        }else{
            res.res = "incorrecto"
        }
        return res;
    }

    async function colocarAciertos() {
        const storage = localStorage.getItem('Attr3');
        let gameState = storage ? JSON.parse(storage) : {
            jugadoras: [],
            vidas: vidas,
            answer: null
        };

        vidas = gameState.vidas;

        let jugadoras = gameState.jugadoras;
        vidasContainer.textContent = gettext("Vidas restantes: ") + gameState.vidas;

        try{

            // 1. LANZAMOS TODAS LAS PETICIONES AL MISMO TIEMPO
            // Map crea un array de promesas, y Promise.all las resuelve todas juntas
            const jugadorasData = await Promise.all(
                jugadoras.map(nombre => obtenerJugadora(nombre))
            );

            // 2. DOCUMENT FRAGMENT: Para no "machacar" el DOM en cada iteración
            const fragmento = document.createDocumentFragment();

            // 3. PROCESAMIENTO SÍNCRONO: 
            // Como ya tenemos todos los datos en respuestasJugadoras, 
            // el forEach aquí es instantáneo y seguro.
            jugadorasData.forEach(intento => {
                fragmento.prepend(displayRespuesta(evaluarIntento(intento), false));
            });

            // 4. UN SOLO PINTADO: El navegador solo trabaja una vez
            const contenedor = document.getElementById('game-results');
            contenedor.prepend(fragmento);
        }
        catch (error) {
            console.error("Error al cargar las jugadoras anteriores:", error);
        }
    }


    function gestionarAciertos(idJugadora) {

        // Obtener objeto actual o crear estructura inicial
        let data = localStorage.getItem('Attr3');
        let gameState = data ? JSON.parse(data) : {
            jugadoras: [],
            vidas: vidas,
            answer: null
        };

        // Asegurar estructura correcta (por si había datos antiguos)
        if (!gameState.jugadoras) gameState.jugadoras = [];

        // Agregar jugadora al array
        gameState.jugadoras.push(idJugadora);

        // Actualizar vidas
        gameState.vidas = vidas;

        // Guardar respuesta
        if (idJugadora === jugadoraId) {
            gameState.answer = idJugadora;
        } else if(vidas === 0){
            gameState.answer = `loss+${idJugadora}`;
        }

        // Guardar en localStorage
        localStorage.setItem('Attr3', JSON.stringify(gameState));
    }

    async function adivinaJugadoraPerder() {
        // Bloquear el botón y el input
        const jugadora = await obtenerJugadora(jugadoraId);
    
        btn.disabled = true;
        input.disabled = true;
    
        //resultText.textContent = 'Has perdido, era: '+jugadora[0].Nombre_Completo;
        const jugadora_id = 'loss';
        localStorage.setItem('Attr3', jugadora_id);
        await loadJugadoraById(jugadoraId, true);
        // Agregar un delay de 2 segundos (2000 ms)
        if(localStorage.length>0){
            await updateRacha(3, 0, localStorage.getItem('Attr3'));
        }
        setTimeout(() => {
            cambiarImagenConFlip();
        }, 1000);
    }
