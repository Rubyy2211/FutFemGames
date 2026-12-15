# FutFemGames

Plataforma web de minijuegos sobre fútbol femenino.

El fútbol femenino ha ido en constante crecimiento en los últimos años, pasando de ser un deporte no profesional a obtener un reconocimiento y seguimiento bastante grandes. Sin embargo, a pesar de este constante crecimiento, la falta de plataformas digitales y de contenido sobre este mundo sigue siendo bastante notoria, lo que aleja a este deporte de recibir nuevos seguidores.

Por esta razón se ha creado **FutFemGames**: una plataforma web que ofrece una experiencia didáctica y divertida, tanto a los aficionados más experimentados como a quienes se acercan por primera vez, a través de minijuegos que ponen a prueba sus conocimientos sobre jugadoras, equipos y trayectorias. La plataforma también permite descubrir información sobre las jugadoras.

## Características

- **Minijuegos**: trayectoria (career), grid, bingo, compañeras (mates), adivina la jugadora (guess), higher/lower y XI de clubes.
- **Cuentas de usuario**: registro, inicio de sesión, perfil, ranking, rachas y recuperación de contraseña por email.
- **Multidioma**: español, valenciano e inglés.
- **Panel de administración** de Django personalizado para gestionar jugadoras, equipos, competiciones y trofeos.
- **Comandos de actualización de datos** (valor de mercado, altura y pie hábil) a partir de fuentes externas.

## Stack técnico

| Capa | Tecnología |
| --- | --- |
| Backend | Python 3.12, Django 5.2 |
| Base de datos | MySQL |
| Imágenes | Cloudinary |
| Estáticos | WhiteNoise, django-compressor |
| Despliegue | Gunicorn (configurado para Railway) |

## Estructura del proyecto

```text
FutFemGames/
├── FutFemGames/        # Configuración del proyecto (settings, urls, wsgi/asgi)
├── futfem/             # App principal: modelos de jugadoras, equipos, competiciones…
│   ├── management/     # Comandos (update_market_values, update_altura_pie)
│   ├── services/       # Integración con fuentes externas
│   └── views/          # API
├── minijuegos/         # App de minijuegos (vistas, plantillas, JS/CSS de cada juego)
├── usuarios/           # App de usuarios: autenticación, perfil, ranking, rachas
├── locale/             # Traducciones
├── scripts/            # Utilidades puntuales
├── .env.example        # Plantilla de variables de entorno
├── manage.py
└── requirements.txt
```

## Puesta en marcha en local

### Requisitos

- Python 3.12
- MySQL 8 (o compatible)
- Una cuenta de Cloudinary (para las imágenes)

### Instalación

```bash
git clone https://github.com/Rubyy2211/FutFemGames.git
cd FutFemGames

python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Configuración

1. Copia la plantilla de variables de entorno y rellénala:

   ```bash
   cp .env.example .env
   ```

   Genera una `SECRET_KEY` con:

   ```bash
   python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
   ```

2. Crea la base de datos en MySQL con el nombre que hayas puesto en `MYSQLDATABASE` (por defecto `futfemgames`):

   ```sql
   CREATE DATABASE futfemgames CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

3. Aplica las migraciones y crea un superusuario:

   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```

4. Arranca el servidor:

   ```bash
   python manage.py runserver
   ```

   La web estará en <http://127.0.0.1:8000> y el panel de administración en <http://127.0.0.1:8000/admin/>.

### Variables de entorno

| Variable | Descripción |
| --- | --- |
| `SECRET_KEY` | Clave secreta de Django. **Obligatoria** si `DEBUG` es `False`. |
| `DEBUG` | `True` en desarrollo, `False` en producción (por defecto `False`). |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por comas. |
| `CSRF_TRUSTED_ORIGINS` | Orígenes de confianza para CSRF, separados por comas. |
| `CORS_ALLOWED_ORIGINS` | Orígenes permitidos para CORS (vacío = solo mismo origen). |
| `MYSQLDATABASE`, `MYSQLUSER`, `MYSQLPASSWORD`, `MYSQLHOST`, `MYSQLPORT` | Conexión a MySQL. |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Credenciales de Cloudinary. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Envío de emails. Con Gmail, usa una contraseña de aplicación. |

> Nunca subas el archivo `.env` al repositorio. Está incluido en `.gitignore`.

## Actualización de datos

Hay comandos de Django para refrescar datos de jugadoras desde fuentes externas:

```bash
python manage.py update_market_values
python manage.py update_altura_pie
```

## Despliegue

El proyecto está preparado para desplegarse con Gunicorn (por ejemplo, en Railway). En producción:

1. Define todas las variables de entorno de la tabla anterior, con `DEBUG=False`.
2. Ejecuta `python manage.py collectstatic --noinput` y `python manage.py migrate`.
3. Arranca con `gunicorn FutFemGames.wsgi`.

## Traducciones

Los textos traducibles están en `locale/`. Para actualizarlos:

```bash
python manage.py makemessages -l ca -l en
python manage.py compilemessages
```

## Tests

```bash
python manage.py test
```