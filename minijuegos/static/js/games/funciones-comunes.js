/**
 * Renderiza elementos (banderas, clubes, ligas o trofeos) en una lista de IDs del DOM.
 */
async function renderizarEntidades({
    ids,
    posiciones,
    cargarDatos,
    mapearItem,
}) {
    const data = await cargarDatos(ids);
    if (!Array.isArray(data)) return;

    data.forEach((item, index) => {
        const posicionId = posiciones?.[index];
        const th = posicionId ? document.getElementById(posicionId) : null;

        if (!th) {
            console.error(`Elemento con id ${posicionId} no encontrado.`);
            return;
        }

        const config = mapearItem(item);

        const p = document.getElementById('nombre');
        if (p && config.nombre) {
            p.textContent = config.nombre;
        }

        th.innerHTML = '';

        if (typeof config.beforeRender === 'function') {
            config.beforeRender(th, config);
        }

        const img = document.createElement('img');
        img.alt = config.nombre || '';
        img.src = config.src || '#';
        img.style.width = config.width || '50px';
        img.style.height = config.height || 'auto';

        if (config.imgId) {
            img.id = config.imgId;
        }
        if (config.imgClass) {
            img.className = config.imgClass;
        }
        if (config.imgStyle) {
            Object.assign(img.style, config.imgStyle);
        }

        th.appendChild(img);

        if (typeof config.afterRender === 'function') {
            config.afterRender(th, config);
        }
    });
}

// -------------------- Poner Banderas --------------------
export async function ponerBanderas(ids, posiciones) {
    const { fetchPaisesById } = await import("/static/futfem/js/pais.js");

    return renderizarEntidades({
        ids,
        posiciones,
        cargarDatos: fetchPaisesById,
        mapearItem: (pais) => ({
            nombre: pais.nombre,
            src: '#',
            imgClass: `pais${pais.pais}`,
            imgStyle: { display: 'none' },
            afterRender: (th) => {
                const span = document.createElement('span');
                span.classList.add('fi', `fi-${pais.iso}`);
                span.style.fontSize = 'xx-large';
                th.appendChild(span);
            },
        }),
    });
}

// -------------------- Poner Clubes --------------------
export async function ponerClubes(ids, posiciones) {
    const { fetchEquiposById } = await import("/static/futfem/js/equipos.js");

    return renderizarEntidades({
        ids,
        posiciones,
        cargarDatos: fetchEquiposById,
        mapearItem: (club) => {
            const colorPrimario = club.color || 'var(--color-primario)';
            const colorSecundario = club.colorSecundario || 'var(--color-secundario)';

            return {
                nombre: club.nombre,
                src: club.escudo,
                imgClass: `club${club.club}`,
                beforeRender: (th) => {
                    th.style.background = `
                        linear-gradient(
                            135deg,
                            color-mix(in srgb, black 70%, ${colorSecundario} 30%) 60%,
                            ${colorPrimario} 100%
                        )
                    `;
                    th.style.border = `2px solid color-mix(in srgb, ${colorPrimario} 50%, transparent)`;
                },
            };
        },
    });
}

// -------------------- Poner Ligas --------------------
export async function ponerLigas(ids, posiciones) {
    const { fetchLigasById } = await import("/static/futfem/js/ligas.js");

    return renderizarEntidades({
        ids,
        posiciones,
        cargarDatos: fetchLigasById,
        mapearItem: (liga) => ({
            nombre: liga.nombre,
            src: liga.logo,
            imgClass: `liga${liga.liga}`,
        }),
    });
}

// -------------------- Poner Trofeos --------------------
export async function ponerTrofeos(ids, posiciones) {
    const { fetchTrofeosById } = await import("/static/futfem/js/trofeos.js");

    return renderizarEntidades({
        ids,
        posiciones,
        cargarDatos: fetchTrofeosById,
        mapearItem: (trofeo) => ({
            nombre: trofeo.nombre,
            src: trofeo.icono,
            imgId: trofeo.tipo,
            imgClass: `trofeo${trofeo.id}`,
        }),
    });
}

//--------------------Poner Edades--------------------------------------------------
export function ponerEdades(ids, rutasImagenes) {
    // Obtener las celdas por sus IDs
    const cell1 = document.getElementById(ids[0]);
    const cell2 = document.getElementById(ids[1]);
    const cell3 = document.getElementById(ids[2]);

    // Limpiar el contenido previo en cada celda
    cell1.innerHTML = '';
    cell2.innerHTML = '';
    cell3.innerHTML = '';

    // Crear imágenes y asignarles la ruta, clase y alt correspondiente
    const img1 = document.createElement('img');
    img1.src = rutasImagenes[0];
    img1.classList.add('EdadMayor30');  // Clase para edad menor de 20
    img1.alt = 'Edad';  // Asignar atributo alt
    img1.style.width = '50px';

    const img2 = document.createElement('img');
    img2.src = rutasImagenes[1];
    img2.classList.add('EdadIgual25');  // Clase para edad 25
    img2.alt = 'Edad';  // Asignar atributo alt
    img2.style.width = '50px';

    const img3 = document.createElement('img');
    img3.src = rutasImagenes[2];
    img3.classList.add('EdadMenor20');  // Clase para edad menor de 20
    img3.alt = 'Edad';  // Asignar atributo alt
    img3.style.width = '50px';

    // Insertar las imágenes en las celdas correspondientes
    cell1.appendChild(img1);
    cell2.appendChild(img2);
    cell3.appendChild(img3);
}//f()
//----------------------------------------------------------------------------------
//---------------Funciones para verificar banderas, clubes, edades------------------
//----------------------------------------------------------------------------------
async function sacarJugadora(id) {
    const { fetchJugadoraById } = await import("/static/futfem/js/jugadora.js");
    const data = await fetchJugadoraById(id)
    return data;
}

export async function Ganaste(modo) {
    const body = document.documentElement;
    const input = document.querySelectorAll('input');
    const button = document.getElementById('botonVerificar');
    const result = document.getElementById('resultado');
    const reloj = document.getElementById('reloj');
    const vidas = document.getElementById('vidas');
    const fondo = document.getElementById('fondo-web');
    const { cambiarImagenConFlip } = await import("/static/js/animations/generales.js");
    if(button){
        button.disabled=true;
        button.style.pointerEvents = 'none';
    }
    input.forEach(input => {
        input.disabled = true;
        input.style.pointerEvents = 'none';
    });

    body.classList.add('win');

    // Llamar a la función que cambia la imagen con flip
    if(modo==='grid'){
        result.textContent = gettext('¡Has Ganado!');
    }
    if(modo==='bingo'){
        const button = document.querySelector('.skip-button'); // usa querySelector
        button.disabled = true;
        reloj.style.display = 'none';
        result.textContent = gettext('¡Has Ganado!');
    }else if(modo==='trayectoria'){
        const div = document.getElementById('trayectoria');
        const jugadora_id = div.getAttribute('Attr1');
        reloj.textContent = gettext('¡Has Ganado!');
        localStorage.setItem('Attr1', jugadora_id);
        cambiarImagenConFlip();
    }else if(modo==='compañeras'){
        const button = document.getElementById('botonVerificar');
        result.textContent = gettext('¡Has Ganado!');
        button.disabled = true;
        cambiarImagenConFlip();
    }else if(modo === 'Guess Player'){
        const button = document.querySelector('button');
        result.textContent = gettext('¡Has Ganado!');
        vidas.style.display = 'none';
    }else if(modo === 'wordle'){
        const textoDiv = document.getElementById('message');
        textoDiv.textContent = gettext('¡Has Ganado!');
    }
}

// Función debounce para limitar las solicitudes
function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func(...args), wait);
    };
}

export function calcularEdad(fechaNacimiento) {
    const hoy = new Date(); // Fecha actual
    const nacimiento = new Date(fechaNacimiento); // Convertir la fecha de nacimiento a un objeto Date
    let edad = hoy.getFullYear() - nacimiento.getFullYear(); // Calcular la diferencia de años
    const mes = hoy.getMonth() - nacimiento.getMonth(); // Calcular la diferencia de meses

    // Ajustar la edad si el cumpleaños de este año aún no ha ocurrido
    if (mes < 0 || (mes === 0 && hoy.getDate() < nacimiento.getDate())) {
        edad--;
    }

    return edad;
}

export function crearPopupInicialJuego(titulo, explicacion, imagen, tipo, iniciarCallback) {
    // Crear el contenedor del popup
    const popup = document.createElement('div');
    popup.classList.add('popup-ex');
    popup.id = 'popup-ex';

    // Crear el contenedor de la explicación
    const explicar = document.createElement('div');
    explicar.classList.add('explicar');

    // Crear el contenedor de la imagen
    const imagenDiv = document.createElement('div');
    const imagenElemento = document.createElement('img');
    imagenElemento.src = imagen;
    imagenElemento.alt = titulo;
    imagenElemento.fetchPriority = 'high'; // Prioridad alta para cargar la imagen rápidamente
    imagenDiv.appendChild(imagenElemento);

    // Crear el contenedor de la explicación con el título y el texto
    const textoExplicacion = document.createElement('div');
    const tituloElemento = document.createElement('h2');
    tituloElemento.textContent = titulo;
    const parrafoExplicacion = document.createElement('p');
    parrafoExplicacion.textContent = explicacion;

    // Añadir el título y el párrafo a la sección de explicación
    popup.appendChild(tituloElemento);
    textoExplicacion.appendChild(parrafoExplicacion);

    // Añadir la imagen y la explicación al contenedor "explicar"
    explicar.appendChild(imagenDiv);
    explicar.appendChild(textoExplicacion);
    popup.appendChild(explicar);

    if(tipo){
        // BOTÓN ÚNICO DE INICIAR
        const contenedorBoton = document.createElement('div');
        contenedorBoton.classList.add('boton-unico');

        const botonIniciar = document.createElement('button');
        botonIniciar.textContent = gettext("Iniciar");
        botonIniciar.addEventListener('click', () => iniciarCallback());

        contenedorBoton.appendChild(botonIniciar);
        popup.appendChild(contenedorBoton);
    } else{

    // Crear el contenedor de los botones de dificultad
    const selectorDificultad = document.createElement('div');
    selectorDificultad.classList.add('selector-dificultad');
    const textoSelectorDificultad = document.createElement('p');
    textoSelectorDificultad.textContent = gettext('Selecciona dificultad');
    const botonesSelectorDificultad = document.createElement('div');


    // Crear los botones de dificultad
    const botonSinTiempo = document.createElement('button');
    botonSinTiempo.title = gettext('infinite');
    botonSinTiempo.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-infinity" viewBox="0 0 16 16">
  <path d="M5.68 5.792 7.345 7.75 5.681 9.708a2.75 2.75 0 1 1 0-3.916ZM8 6.978 6.416 5.113l-.014-.015a3.75 3.75 0 1 0 0 5.304l.014-.015L8 8.522l1.584 1.865.014.015a3.75 3.75 0 1 0 0-5.304l-.014.015zm.656.772 1.663-1.958a2.75 2.75 0 1 1 0 3.916z"/>
</svg>`;
    botonSinTiempo.addEventListener('click', () => iniciarCallback('infinito'));  // Usamos una función de flecha para pasar el parámetro 'facil'
    
    const botonFacil = document.createElement('button');
    botonFacil.textContent = gettext('Fácil');
    botonFacil.title = 'easy';
    botonFacil.addEventListener('click', () => iniciarCallback('facil'));  // Usamos una función de flecha para pasar el parámetro 'facil'

    const botonMedio = document.createElement('button');
    botonMedio.textContent = gettext('Medio');
    botonMedio.title = 'medium';
    botonMedio.addEventListener('click', () => iniciarCallback('medio'));  // Usamos una función de flecha para pasar el parámetro 'normal'
    
    const botonDificil = document.createElement('button');
    botonDificil.textContent = gettext('Difícil');
    botonDificil.title = 'hard';
    botonDificil.addEventListener('click', () => iniciarCallback('dificil'));  // Usamos una función de flecha para pasar el parámetro 'dificil'

    // Añadir los botones al contenedor de dificultad
    selectorDificultad.appendChild(textoSelectorDificultad);
    botonesSelectorDificultad.appendChild(botonSinTiempo);
    botonesSelectorDificultad.appendChild(botonFacil);
    botonesSelectorDificultad.appendChild(botonMedio);
    botonesSelectorDificultad.appendChild(botonDificil);
    selectorDificultad.appendChild(botonesSelectorDificultad);

    // Añadir los contenedores de la explicación y los botones al popup
    
    popup.appendChild(selectorDificultad);
    }
    // Añadir el popup al cuerpo del documento o a un contenedor específico
    document.body.appendChild(popup);
}

export function resolverUrlMedia(ruta) {
    if (!ruta) return '';
    if (ruta.startsWith('http://') || ruta.startsWith('https://') || ruta.startsWith('/')) {
        return ruta;
    }
    return `/media/${ruta.replace(/^\/+/, '')}`;
}