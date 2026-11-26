// /static/js/games/ciclo-juego.js

export function clavesJuego(juegoId) {
    return {
        resKey: `res${juegoId}`,
        attrKey: `Attr${juegoId}`,
    };
}

export function leerUltimaRespuesta(raw, formato = 'string') {
    if (!raw) return null;

    if (formato === 'json-array') {
        try {
            const parsed = JSON.parse(raw);
            if (!Array.isArray(parsed) || parsed.length === 0) return null;
            return parsed[parsed.length - 1]?.answer ?? null;
        } catch {
            return null;
        }
    }

    if (formato === 'json-object') {
        try {
            const parsed = JSON.parse(raw);
            if (!parsed || typeof parsed !== 'object') return null;
            return parsed.answer ?? null;
        } catch {
            return null;
        }
    }

    return String(raw);
}

/**
 * 1. Valida racha, detecta si el reto diario/actual cambió y devuelve el estado normalizado.
 */
export async function cargarEstadoJuego({
    juegoId,
    idObjetivo,
    formatoRespuesta = 'string',
    valorResetRacha = '',
    onNuevoReto = null,
}) {
    const { obtenerUltimaRespuesta, comprobarRacha, updateRacha } = await import('/static/usuarios/js/rachas.js');
    const { resKey, attrKey } = clavesJuego(juegoId);

    const objetivo = String(idObjetivo);
    let ultimaRespuesta = await obtenerUltimaRespuesta(juegoId);

    const racha = comprobarRacha(ultimaRespuesta);
    if (racha.result === false) {
        const valorReset = typeof valorResetRacha === 'function'
            ? valorResetRacha(ultimaRespuesta)
            : valorResetRacha;
        await updateRacha(juegoId, 0, valorReset);
        ultimaRespuesta = await obtenerUltimaRespuesta(juegoId);
    }

    const resGuardado = localStorage.getItem(resKey);
    const esRetoNuevo = !resGuardado || resGuardado !== objetivo;

    if (esRetoNuevo) {
        localStorage.removeItem(attrKey);
        if (typeof onNuevoReto === 'function') {
            await onNuevoReto();
        }
    }

    const valorServidor = leerUltimaRespuesta(ultimaRespuesta?.ultima_respuesta, formatoRespuesta);
    const attrGuardado = localStorage.getItem(attrKey);
    const valorLocal = leerUltimaRespuesta(attrGuardado, formatoRespuesta);

    // Sincroniza AttrX si el servidor ya tiene victoria o derrota para este reto
    if (valorServidor === objetivo) {
        localStorage.setItem(attrKey, ultimaRespuesta.ultima_respuesta);
    } else if (valorServidor === `loss${objetivo}`) {
        localStorage.setItem(
            attrKey,
            formatoRespuesta === 'json-array' ? ultimaRespuesta.ultima_respuesta : `loss${objetivo}`
        );
    }

    const valorFinal = leerUltimaRespuesta(localStorage.getItem(attrKey), formatoRespuesta);

    return {
        juegoId,
        objetivo,
        resKey,
        attrKey,
        esRetoNuevo,
        ultimaRespuesta,
        valorServidor,
        valorLocal: valorFinal ?? valorLocal,
        ganoPorRespuesta: valorFinal === objetivo || valorServidor === objetivo,
        perdioPorRespuesta: valorFinal === `loss${objetivo}` || valorServidor === `loss${objetivo}`,
    };
}

/**
 * 2. Aplica victoria, derrota o temporizador según el estado ya resuelto del juego.
 */
export async function ejecutarFlujoContador({
    juegoId,
    dificultad = '',
    tiempos,
    estado,
    victoriaExtra = true,
    iniciarContadorEnCurso = true,
    onVictoria,
    onDerrota,
    onPrepararEnCurso,
}) {
    const { inicializarCounter, startCounter, stopCounter } = await import('/static/js/utils/counter.js');
    const { Ganaste } = await import('/static/js/games/funciones-comunes.js');

    const { resKey, objetivo, ganoPorRespuesta, perdioPorRespuesta, valorLocal } = estado;
    localStorage.setItem(resKey, objetivo);

    if (ganoPorRespuesta && victoriaExtra) {
        stopCounter(juegoId);
        if (typeof onVictoria === 'function') {
            await onVictoria();
        }
        Ganaste(juegoId);
        return 'win';
    }

    if (perdioPorRespuesta) {
        if (typeof onDerrota === 'function') {
            await onDerrota();
        }
        return 'loss';
    }

    if (typeof onPrepararEnCurso === 'function') {
        await onPrepararEnCurso();
    }

    const debeArrancar = iniciarContadorEnCurso && (!valorLocal || valorLocal.trim() === '');
    if (debeArrancar) {
        const segundos = inicializarCounter(tiempos[0], tiempos[1], tiempos[2], juegoId, dificultad);
        startCounter(segundos, juegoId, async () => {
            if (typeof onDerrota === 'function') {
                await onDerrota();
            }
        });
        return 'running';
    }

    return 'idle';
}