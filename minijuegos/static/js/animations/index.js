// 1. ANIMACIÓN DE ENTRADA (Zoom Out de llegada)
function animateIn() {
  gsap.fromTo('#container-index',
    { scale: 1.3, opacity: 0 },
    { scale: 1, opacity: 1, duration: 0.5, ease: 'power2.out' }
  );
}

window.addEventListener('pageshow', (event) => {
  if (event.persisted) {
    animateIn();
  }
});

document.addEventListener('DOMContentLoaded', () => {
  animateIn();
});

// Helper para detectar móvil o dispositivo sin hover real
const esMovilOTactil = () =>
  window.matchMedia('(hover: none), (max-width: 768px)').matches;

// ANIMACIÓN MENÚ PRINCIPAL
const selectorLinks = document.querySelectorAll('#selector a');
const panelsStack = document.querySelector('.panels-stack');
const dynamicBg = document.getElementById('dynamic-bg');
const defaultSection = document.getElementById('default');
const hoverSections = document.querySelectorAll('#juegos, #wiki, #online, #nosotros');

let currentActiveSection = defaultSection;
let currentActiveLink = null;

// Estado inicial de secciones y sus .panel-info
gsap.set(hoverSections, { autoAlpha: 0, display: 'none', y: 10 });

hoverSections.forEach(sec => {
  const infos = sec.querySelectorAll('.panel-info');
  gsap.set(infos, { autoAlpha: 0, y: 15 });
});

if (defaultSection) {
  gsap.set(defaultSection, { autoAlpha: 1, display: 'flex', y: 0 });
  const defaultInfos = defaultSection.querySelectorAll('.panel-info');
  gsap.set(defaultInfos, { autoAlpha: 1, y: 0 });
}

// Función centralizada para activar una opción del menú (PC hover o móvil tap)
function activarOpcion(link) {
  const dataSection = link.getAttribute('data-section');
  const href = link.getAttribute('href');
  let targetId = dataSection ? `#${dataSection}` : href;

  if (!targetId) {
    const text = link.querySelector('p')?.textContent.trim().toLowerCase();
    if (text) targetId = `#${text}`;
  }

  const targetSection = targetId && targetId.startsWith('#')
    ? document.querySelector(targetId)
    : null;

  if (typeof hoverSound !== 'undefined') {
    hoverSound.currentTime = 0;
    hoverSound.play().catch(() => {});
  }

  // 1. Gestión de clase active y esquinas neón
  selectorLinks.forEach(otherLink => {
    gsap.killTweensOf(otherLink);

    if (otherLink === link) {
      otherLink.classList.add('active');
      gsap.to(otherLink, {
        "--arrowOpacity": 1,
        "--arrowScale": 1,
        "--arrowYTop": "0px",
        "--arrowYBottom": "0px",
        duration: 0.3,
        ease: "back.out(1.7)"
      });
    } else {
      otherLink.classList.remove('active');
      gsap.to(otherLink, {
        "--arrowOpacity": 0,
        "--arrowScale": 1.5,
        "--arrowYTop": "-25px",
        "--arrowYBottom": "25px",
        duration: 0.2,
        ease: "power2.in"
      });
    }
  });

  currentActiveLink = link;

  // 2. Cambio de fondo dinámico
  const newBg = link.dataset.bg;
  if (newBg && dynamicBg) {
    gsap.killTweensOf(dynamicBg);
    gsap.to(dynamicBg, {
      opacity: 0,
      duration: 0.15,
      ease: "power1.in",
      onComplete: () => {
        dynamicBg.style.backgroundImage = `url('${newBg}')`;
        gsap.to(dynamicBg, { opacity: 1, duration: 0.35, ease: "power2.out" });
      }
    });
  }

  // 3. Cambio de sección panel
  if (targetSection && targetSection !== currentActiveSection) {
    if (currentActiveSection) {
      gsap.killTweensOf(currentActiveSection);
      gsap.to(currentActiveSection, {
        autoAlpha: 0,
        display: 'none',
        y: -10,
        duration: 0.15
      });
    }

    const panelInfos = targetSection.querySelectorAll('.panel-info');
    if (panelInfos.length > 0) {
      gsap.set(panelInfos, { autoAlpha: 1, y: 0 });
    }

    gsap.killTweensOf(targetSection);
    gsap.set(targetSection, { y: 15 });
    gsap.to(targetSection, {
      duration: 0.35,
      autoAlpha: 1,
      display: 'flex',
      y: 0,
      delay: 0.1,
      ease: "power2.out"
    });

    currentActiveSection = targetSection;
  }
}

selectorLinks.forEach(link => {
  gsap.set(link, {
    "--arrowOpacity": 0,
    "--arrowScale": 1.5,
    "--arrowYTop": "-25px",
    "--arrowYBottom": "25px"
  });

  // Escritorio: activa con hover
  link.addEventListener('mouseenter', () => {
    if (!esMovilOTactil()) {
      activarOpcion(link);
    }
  });

  // Móvil / táctil: abre el panel y lleva la vista hacia él; segundo toque en ruta navega
  link.addEventListener('click', (e) => {
    if (!esMovilOTactil()) return;

    const href = link.getAttribute('href');
    const esRutaInterna = href && href.startsWith('/');
    const yaEstabaActivo = currentActiveLink === link && link.classList.contains('active');

    if (esRutaInterna && yaEstabaActivo) {
      return; // Permite que el listener de salida navegue en el segundo toque
    }

    e.preventDefault();
    e.stopImmediatePropagation();
    activarOpcion(link);

    // Lleva suavemente hacia la pila de paneles para ver el contenido y su botón de acceso
    setTimeout(() => {
      panelsStack?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }, 120);
  });
});

// 2. ANIMACIÓN DE SALIDA (Zoom In al hacer clic en enlaces internos de la misma pestaña)
document.querySelectorAll('a').forEach(link => {
  link.addEventListener('click', (e) => {
    const href = link.getAttribute('href');
    const esEnlaceExternoHttp = href && /^https?:\/\//i.test(href) && !href.startsWith(window.location.origin);

    if (
      href &&
      !href.startsWith('#') &&
      !href.startsWith('javascript:') &&
      !esEnlaceExternoHttp &&
      link.target !== '_blank'
    ) {
      e.preventDefault();

      gsap.to('#container-index', {
        scale: 1.5,
        opacity: 0,
        duration: 0.4,
        ease: 'power2.in',
        onComplete: () => {
          window.location.href = href;
        }
      });
    }
  });
});