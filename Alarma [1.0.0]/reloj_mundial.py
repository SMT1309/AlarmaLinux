# Alarma - aplicación de alarma para Linux
# Copyright (C) 2026 Santiago [smt09]
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General de GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a tu
# elección) cualquier versión posterior.
#
# Se distribuye con la esperanza de que sea útil, pero SIN NINGUNA GARANTÍA;
# incluso sin la garantía implícita de COMERCIABILIDAD o IDONEIDAD PARA UN
# PROPÓSITO PARTICULAR. Consulta la Licencia Pública General de GNU para más
# detalles: <https://www.gnu.org/licenses/>.
"""Reloj mundial: países con su zona horaria y cálculo de la hora en cada uno.

Usa las zonas horarias del sistema (paquete tzdata de Debian), así los
cambios de horario de verano se aplican solos. Prueba rápida: python3 reloj_mundial.py
"""

import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# (nombre que se muestra, zona horaria IANA). Donde un país tiene varias
# zonas se pone la ciudad después del punto medio.
PAISES = [
    ("Alemania", "Europe/Berlin"),
    ("Arabia Saudita", "Asia/Riyadh"),
    ("Argelia", "Africa/Algiers"),
    ("Argentina", "America/Argentina/Buenos_Aires"),
    ("Australia · Perth", "Australia/Perth"),
    ("Australia · Sídney", "Australia/Sydney"),
    ("Austria", "Europe/Vienna"),
    ("Bélgica", "Europe/Brussels"),
    ("Bolivia", "America/La_Paz"),
    ("Brasil · São Paulo", "America/Sao_Paulo"),
    ("Canadá · Toronto", "America/Toronto"),
    ("Canadá · Vancouver", "America/Vancouver"),
    ("Chile", "America/Santiago"),
    ("China", "Asia/Shanghai"),
    ("Colombia", "America/Bogota"),
    ("Corea del Sur", "Asia/Seoul"),
    ("Costa Rica", "America/Costa_Rica"),
    ("Cuba", "America/Havana"),
    ("Dinamarca", "Europe/Copenhagen"),
    ("Ecuador", "America/Guayaquil"),
    ("Egipto", "Africa/Cairo"),
    ("El Salvador", "America/El_Salvador"),
    ("Emiratos Árabes", "Asia/Dubai"),
    ("España", "Europe/Madrid"),
    ("Estados Unidos · Alaska", "America/Anchorage"),
    ("Estados Unidos · Chicago", "America/Chicago"),
    ("Estados Unidos · Denver", "America/Denver"),
    ("Estados Unidos · Hawái", "Pacific/Honolulu"),
    ("Estados Unidos · Los Ángeles", "America/Los_Angeles"),
    ("Estados Unidos · Nueva York", "America/New_York"),
    ("Etiopía", "Africa/Addis_Ababa"),
    ("Filipinas", "Asia/Manila"),
    ("Finlandia", "Europe/Helsinki"),
    ("Francia", "Europe/Paris"),
    ("Grecia", "Europe/Athens"),
    ("Guatemala", "America/Guatemala"),
    ("Honduras", "America/Tegucigalpa"),
    ("India", "Asia/Kolkata"),
    ("Indonesia · Yakarta", "Asia/Jakarta"),
    ("Irán", "Asia/Tehran"),
    ("Irlanda", "Europe/Dublin"),
    ("Israel", "Asia/Jerusalem"),
    ("Italia", "Europe/Rome"),
    ("Japón", "Asia/Tokyo"),
    ("Kenia", "Africa/Nairobi"),
    ("Marruecos", "Africa/Casablanca"),
    ("México · Ciudad de México", "America/Mexico_City"),
    ("México · Tijuana", "America/Tijuana"),
    ("Nicaragua", "America/Managua"),
    ("Nigeria", "Africa/Lagos"),
    ("Noruega", "Europe/Oslo"),
    ("Nueva Zelanda", "Pacific/Auckland"),
    ("Pakistán", "Asia/Karachi"),
    ("Panamá", "America/Panama"),
    ("Paraguay", "America/Asuncion"),
    ("Países Bajos", "Europe/Amsterdam"),
    ("Perú", "America/Lima"),
    ("Polonia", "Europe/Warsaw"),
    ("Portugal", "Europe/Lisbon"),
    ("Puerto Rico", "America/Puerto_Rico"),
    ("Reino Unido", "Europe/London"),
    ("República Dominicana", "America/Santo_Domingo"),
    ("Rusia · Moscú", "Europe/Moscow"),
    ("Singapur", "Asia/Singapore"),
    ("Sudáfrica", "Africa/Johannesburg"),
    ("Suecia", "Europe/Stockholm"),
    ("Suiza", "Europe/Zurich"),
    ("Tailandia", "Asia/Bangkok"),
    ("Turquía", "Europe/Istanbul"),
    ("Ucrania", "Europe/Kyiv"),
    ("Uruguay", "America/Montevideo"),
    ("Venezuela", "America/Caracas"),
    ("Vietnam", "Asia/Ho_Chi_Minh"),
]

POR_DEFECTO = ["España", "México · Ciudad de México", "Colombia", "Argentina",
               "Estados Unidos · Nueva York", "Japón"]

# Nombres antiguos de zonas que cambiaron de nombre (según la versión de tzdata)
ALTERNATIVAS = {"Europe/Kyiv": "Europe/Kiev"}

# Solo los que el sistema conoce (si falta tzdata, queda vacío)
ZONAS = {}
for _nombre, _iana in PAISES:
    for _intento in (_iana, ALTERNATIVAS.get(_iana)):
        try:
            ZONAS[_nombre] = ZoneInfo(_intento)
            break
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            pass


def _plano(texto):
    """Minúsculas y sin acentos, para buscar 'mexico' y encontrar 'México'."""
    sin = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin if unicodedata.category(c) != "Mn")


def buscar(texto=""):
    """Nombres que contienen el texto, en orden alfabético."""
    q = _plano(texto.strip())
    return sorted((n for n in ZONAS if q in _plano(n)), key=_plano)


def ahora_en(nombre):
    """Fecha y hora actual en ese país, o None si no se conoce."""
    zona = ZONAS.get(nombre)
    return datetime.now(zona) if zona else None


def diferencia_con_local(nombre):
    """Cuánto se adelanta o atrasa ese país respecto a la hora de esta computadora."""
    return ahora_en(nombre).utcoffset() - datetime.now().astimezone().utcoffset()


def texto_diferencia(delta):
    minutos = round(delta.total_seconds() / 60)
    if minutos == 0:
        return "Misma hora"
    h, m = divmod(abs(minutos), 60)
    return f"{'+' if minutos > 0 else '-'}{h}h" + (f" {m}m" if m else "")


if __name__ == "__main__":
    if not ZONAS:
        print("No hay zonas horarias. Instala: sudo apt install tzdata")
    for n in POR_DEFECTO:
        d = ahora_en(n)
        if d:
            print(f"{n:32} {d:%H:%M}  {texto_diferencia(diferencia_con_local(n))}")
