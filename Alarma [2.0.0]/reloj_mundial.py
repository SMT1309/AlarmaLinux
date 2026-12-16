# AlarmaLinux 2.0.0
# Copyright (C) 2026 AlarmaLinux
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los terminos de la Licencia Publica General GNU publicada por la
# Free Software Foundation, ya sea la version 3 de la Licencia o (a tu
# eleccion) cualquier version posterior. Se distribuye SIN NINGUNA GARANTIA.
# Consulta el archivo LICENSE o <https://www.gnu.org/licenses/>.
"""Reloj mundial: hora actual en cada pais."""
from datetime import datetime

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None

PAISES = [
    ("Argentina", "America/Argentina/Buenos_Aires"),
    ("Australia (Sídney)", "Australia/Sydney"),
    ("Bolivia", "America/La_Paz"),
    ("Brasil (São Paulo)", "America/Sao_Paulo"),
    ("Canadá (Toronto)", "America/Toronto"),
    ("Chile", "America/Santiago"),
    ("China", "Asia/Shanghai"),
    ("Colombia", "America/Bogota"),
    ("Corea del Sur", "Asia/Seoul"),
    ("Costa Rica", "America/Costa_Rica"),
    ("Cuba", "America/Havana"),
    ("Ecuador", "America/Guayaquil"),
    ("Egipto", "Africa/Cairo"),
    ("El Salvador", "America/El_Salvador"),
    ("Emiratos Árabes", "Asia/Dubai"),
    ("España", "Europe/Madrid"),
    ("Estados Unidos (Los Ángeles)", "America/Los_Angeles"),
    ("Estados Unidos (Nueva York)", "America/New_York"),
    ("Francia", "Europe/Paris"),
    ("Alemania", "Europe/Berlin"),
    ("Guatemala", "America/Guatemala"),
    ("Honduras", "America/Tegucigalpa"),
    ("India", "Asia/Kolkata"),
    ("Italia", "Europe/Rome"),
    ("Japón", "Asia/Tokyo"),
    ("México", "America/Mexico_City"),
    ("Nicaragua", "America/Managua"),
    ("Nueva Zelanda", "Pacific/Auckland"),
    ("Panamá", "America/Panama"),
    ("Paraguay", "America/Asuncion"),
    ("Perú", "America/Lima"),
    ("Portugal", "Europe/Lisbon"),
    ("Puerto Rico", "America/Puerto_Rico"),
    ("Reino Unido", "Europe/London"),
    ("República Dominicana", "America/Santo_Domingo"),
    ("Rusia (Moscú)", "Europe/Moscow"),
    ("Sudáfrica", "Africa/Johannesburg"),
    ("Uruguay", "America/Montevideo"),
    ("Venezuela", "America/Caracas"),
]


def hora_local():
    """(HH:MM, dias, diferencia_horas) de la hora local del equipo."""
    return datetime.now().strftime("%H:%M"), 0, 0.0


def hora_en(zona):
    """Devuelve (HH:MM, diferencia en dias, diferencia en horas) o None."""
    if ZoneInfo is None:
        return None
    try:
        local = datetime.now().astimezone()
        otra = local.astimezone(ZoneInfo(zona))
    except Exception:
        return None
    dias = (otra.date() - local.date()).days
    dif = (otra.utcoffset() - local.utcoffset()).total_seconds() / 3600
    return otra.strftime("%H:%M"), dias, dif


def etiqueta_dia(dias, dif):
    dia = {0: "Hoy", 1: "Mañana", -1: "Ayer"}.get(dias, "")
    if dif == 0:
        return f"{dia} · misma hora".strip(" ·")
    signo = "+" if dif > 0 else "−"
    valor = abs(dif)
    texto = f"{int(valor)} h" if valor == int(valor) else f"{valor:g} h"
    return f"{dia} · {signo}{texto}".strip(" ·")
