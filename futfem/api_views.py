from django.http import JsonResponse
from .utils import construir_url_imagen, parse_temporada
from django.db import connection, IntegrityError
from django.db.models import Q, CharField, F, Value, CharField
from django.db.models.functions import Concat
from django.db.models.functions import Concat
from .models import EquipoTrofeo, Posicion, Competicion, Trofeo
import re
# Create your views here.