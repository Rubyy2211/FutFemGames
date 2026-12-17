import { obtenerFechaFormato } from "/static/js/utils/counter.js";

let sesionCache = null;

function getCookie(name) {
    const match = document.cookie.match(new RegExp(`(^|;\\s*)${name}=([^;]*)`));
    return match ? decodeURIComponent(match[2]) : null;
}

export async function getSesion(forzarRefresco = false) {
    if (sesionCache && !forzarRefresco) {
        return sesionCache;
    }

    try {
        const respuesta = await fetch("/accounts/sesion/");
        if (!respuesta.ok) {
            throw new Error(`No se pudo obtener la sesión (${respuesta.status})`);
        }
        const data = await respuesta.json();
        sesionCache = data ?? { autenticado: false, id: null };
        return sesionCache;
    } catch {
        return { autenticado: false, id: null };
    }
}

async function getUsuarioId() {
    const sesion = await getSesion();
    return sesion?.autenticado && sesion?.id ? sesion.id : null;
}

function leerRachasLocal() {
    try {
        const raw = localStorage.getItem("rachas");
        if (!raw) {
            const inicial = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0 };
            localStorage.setItem("rachas", JSON.stringify(inicial));
            return inicial;
        }
        const parsed = JSON.parse(raw);
        return typeof parsed === "object" && parsed !== null ? parsed : {};
    } catch {
        return {};
    }
}

function obtenerRachaCookies(juego) {
    const rachas = leerRachasLocal();
    return Number(rachas[juego] ?? 0);
}

function updateRachaCookies(juego, condicion) {
    const rachas = leerRachasLocal();
    if (condicion === 0) {
        rachas[juego] = 0;
    } else {
        const actual = Number(rachas[juego] ?? 0);
        rachas[juego] = actual + (condicion === 1 ? 1 : 0);
    }
    localStorage.setItem("rachas", JSON.stringify(rachas));
}

function updateRachaCookiesLineal(juego, racha) {
    const rachas = leerRachasLocal();
    rachas[juego] = Number(racha) || 0;
    localStorage.setItem("rachas", JSON.stringify(rachas));
}

async function obtenerRachaUser(user, juego) {
    try {
        let url = `/accounts/racha?usuario=${encodeURIComponent(user)}`;
        if (juego) {
            url += `&juego=${encodeURIComponent(juego)}`;
        }

        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`Error en la solicitud: ${response.statusText}`);
        }

        const data = await response.json();
        if (!data) return [];
        return Array.isArray(data) ? data : [data];
    } catch (error) {
        console.error("Error al obtener los datos:", error);
        return [];
    }
}

export async function obtenerRacha(juego) {
    const usuarioId = await getUsuarioId();

    if (!usuarioId) {
        const rachaJuego = obtenerRachaCookies(juego);
        displayRacha(rachaJuego, juego);
        return rachaJuego;
    }

    return obtenerRachaUser(usuarioId, juego);
}

export async function obtenerRachaPerfil(user) {
    if (!user) return [];
    return obtenerRachaUser(user, null);
}

async function enviarRachaBackend({ racha, juego, mejorRacha, ultimaRespuesta }) {
    const formData = new FormData();
    formData.append("racha", String(racha));
    formData.append("juego", String(juego));
    if (mejorRacha !== undefined && mejorRacha !== null) {
        formData.append("mejor_racha", String(mejorRacha));
    }
    if (ultimaRespuesta !== undefined && ultimaRespuesta !== null) {
        formData.append("last_answer", String(ultimaRespuesta));
    }

    const headers = {};
    const csrfToken = getCookie("csrftoken");
    if (csrfToken) {
        headers["X-CSRFToken"] = csrfToken;
    }

    const response = await fetch("/accounts/juego_racha/", {
        method: "POST",
        headers,
        body: formData,
    });

    if (!response.ok) {
        throw new Error(`Error al actualizar la racha: ${response.statusText}`);
    }

    return response.json();
}

async function updateRachaUser(juego, condicion, ultima_respuesta) {
    try {
        const data = await obtenerRachaUser(await getUsuarioId(), juego);
        const rachaPrevia = Number(data?.[0]?.racha_actual ?? 0);
        const mejorRachaPrevia = Number(data?.[0]?.mejor_racha ?? 0);

        const rachaActual =
            condicion === 0 ? 0 : rachaPrevia + (condicion === 1 ? 1 : 0);

        const payload = {
            racha: rachaActual,
            juego,
            ultimaRespuesta: ultima_respuesta,
        };
        if (rachaActual > mejorRachaPrevia) {
            payload.mejorRacha = rachaActual;
        }

        return await enviarRachaBackend(payload);
    } catch (error) {
        console.error("Error al actualizar racha:", error);
        return null;
    }
}

async function updateRachaUserLineal(juego, racha, ultima_respuesta = null) {
    try {
        const usuarioId = await getUsuarioId();
        const data = await obtenerRachaUser(usuarioId, juego);
        const mejorRachaPrevia = Number(data?.[0]?.mejor_racha ?? 0);
        const rachaNum = Number(racha) || 0;

        const payload = {
            racha: rachaNum,
            juego,
            ultimaRespuesta: ultima_respuesta,
        };
        if (rachaNum > mejorRachaPrevia) {
            payload.mejorRacha = rachaNum;
        }

        return await enviarRachaBackend(payload);
    } catch (error) {
        console.error("Error al actualizar racha:", error);
        return null;
    }
}

export async function updateRachaJuegoLineal(juego, racha, ultima_respuesta = null) {
    const usuarioId = await getUsuarioId();
    if (!usuarioId) {
        updateRachaCookiesLineal(juego, racha);
    } else {
        await updateRachaUserLineal(juego, racha, ultima_respuesta);
    }
}

export async function updateRacha(juego, condicion, ultima_respuesta) {
    const usuarioId = await getUsuarioId();
    if (!usuarioId) {
        updateRachaCookies(juego, condicion);
    } else {
        await updateRachaUser(juego, condicion, ultima_respuesta);
    }
}

export async function obtenerUltimaRespuesta(juego) {
    try {
        const usuarioId = await getUsuarioId();
        if (!usuarioId) return null;

        const res = await fetch(
            `/accounts/ultima_respuesta/?usuario=${encodeURIComponent(usuarioId)}&juego=${encodeURIComponent(juego)}`
        );
        if (!res.ok) {
            throw new Error(`Error al obtener última respuesta: ${res.statusText}`);
        }
        return await res.json();
    } catch (error) {
        console.error("Error en obtenerUltimaRespuesta:", error);
        return null;
    }
}

export function displayRacha(racha, juego, ultima_vez_jugado) {
    const displayJuego = document.getElementById(`racha-${juego}`);
    if (!displayJuego) return;

    const gameButton = displayJuego.closest(".game-button");
    if (gameButton && ultima_vez_jugado) {
        gameButton.dataset.ultimaVezJugado = obtenerFechaFormato(ultima_vez_jugado);
    }

    if (!racha || Number(racha) === 0) {
        displayJuego.classList.remove("fire");
        displayJuego.textContent = "0";
    } else {
        displayJuego.textContent = String(racha);
    }
}

export function comprobarRacha(racha) {
    const ultimoDia = new Date(racha.ultima_vez_jugado);
    const hoy = new Date();
    const diferenciaDias = Math.floor((hoy - ultimoDia) / (1000 * 60 * 60 * 24));
    const result = diferenciaDias <= 1;

    return { result, ultimoDia, hoy, diferenciaDias };
}

export async function cargarRanking(juegoId) {
    try {
        const response = await fetch(
            `/api/rankings/?juego=${encodeURIComponent(juegoId)}`
        );
        if (!response.ok) {
            throw new Error(`Error al cargar ranking: ${response.statusText}`);
        }
        return await response.json();
    } catch (error) {
        console.error("Error al cargar ranking:", error);
        throw error;
    }
}