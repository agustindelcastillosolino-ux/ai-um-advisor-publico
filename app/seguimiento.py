"""Registro de seguimiento: qué hizo el asesor con cada alerta. Se guarda en un archivo local (no se envía a ningún lado).

Por defecto el archivo es plataforma/seguimiento/seguimiento.csv; se puede cambiar con la variable de entorno AI_UM_SEGUIMIENTO.
Se guarda el código corto del estudiante (E-xxxxx), no su identificador, para que el archivo siga sirviendo cuando
se reemplace la carpeta salidas/ por una nueva."""
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import pandas as pd
import streamlit as st

RUTA = Path(os.environ.get("AI_UM_SEGUIMIENTO", Path(__file__).resolve().parents[1] / "seguimiento" / "seguimiento.csv"))
COLUMNAS = ["registrado", "fecha_contacto", "estudiante", "asesor", "alerta", "accion", "nota"]
ACCIONES = ["Contactado", "Entrevista agendada", "Entrevista realizada", "No respondió", "Derivado a otro servicio", "Situación resuelta"]
ICONO_ACCION = {"Contactado": ":material/call:", "Entrevista agendada": ":material/event:", "Entrevista realizada": ":material/forum:",
                "No respondió": ":material/phone_missed:", "Derivado a otro servicio": ":material/alt_route:",
                "Situación resuelta": ":material/task_alt:"}


@st.cache_data
def cargar_seguimiento() -> pd.DataFrame:
    if not RUTA.is_file():
        return pd.DataFrame(columns=COLUMNAS)
    t = pd.read_csv(RUTA, dtype=str, encoding="utf-8-sig").reindex(columns=COLUMNAS)
    t["registrado"] = pd.to_datetime(t.registrado, errors="coerce")
    t["fecha_contacto"] = pd.to_datetime(t.fecha_contacto, errors="coerce")
    t["nota"] = t.nota.fillna("")
    return t.sort_values(["estudiante", "fecha_contacto", "registrado"]).reset_index(drop=True)


@contextmanager
def _bloqueado(espera: float = 30):
    """Candado entre procesos (el mismo que usa la API, api/bloqueo.py): mientras uno escribe, el otro espera."""
    candado = Path(str(RUTA) + ".lock")
    candado.parent.mkdir(parents=True, exist_ok=True)
    limite = time.monotonic() + espera
    while True:
        try:
            os.close(os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - candado.stat().st_mtime > 120:     # candado abandonado por un proceso que se cortó
                    candado.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > limite:
                raise TimeoutError("El registro de seguimiento está ocupado; probá de nuevo en un momento.")
            time.sleep(0.05)
    try:
        yield
    finally:
        candado.unlink(missing_ok=True)


def _leer_archivo() -> pd.DataFrame:
    """Lectura sin caché, para modificar siempre la última versión del archivo."""
    cargar_seguimiento.clear()
    return cargar_seguimiento()


def _guardar(t: pd.DataFrame) -> None:
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    salida = t.reindex(columns=COLUMNAS).copy()
    salida["registrado"] = pd.to_datetime(salida.registrado).dt.strftime("%Y-%m-%d %H:%M:%S")
    salida["fecha_contacto"] = pd.to_datetime(salida.fecha_contacto).dt.strftime("%Y-%m-%d")
    temporal = RUTA.with_name(f".{RUTA.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    salida.to_csv(temporal, index=False, encoding="utf-8-sig")   # utf-8-sig: se abre bien en Excel
    os.replace(temporal, RUTA)                                    # reemplazo en un paso: no deja el archivo a medio escribir
    cargar_seguimiento.clear()


def registrar(estudiante: str, asesor: str, alerta: str, accion: str, fecha_contacto, nota: str) -> None:
    fila = pd.DataFrame([{"registrado": pd.Timestamp.now().floor("s"), "fecha_contacto": pd.Timestamp(fecha_contacto),
                          "estudiante": estudiante, "asesor": asesor, "alerta": alerta, "accion": accion, "nota": nota.strip()}])
    with _bloqueado():
        _guardar(pd.concat([_leer_archivo(), fila], ignore_index=True))


def borrar_ultimo(estudiante: str) -> bool:
    """Borra el último registro cargado para el estudiante (por si se cargó por error)."""
    with _bloqueado():
        t = _leer_archivo()
        propios = t[t.estudiante.eq(estudiante)]
        if propios.empty:
            return False
        _guardar(t.drop(index=propios.registrado.idxmax()))
    return True


def ultimo_por_estudiante() -> pd.DataFrame:
    """Último registro de cada estudiante, según la fecha del contacto."""
    t = cargar_seguimiento()
    return t.groupby("estudiante").tail(1).set_index("estudiante")


# ---------------------------------------------------------------- versión pública
# En el link público el registro vive solo en la sesión de cada visitante: no se comparte entre visitantes
# ni se guarda en el servidor, y se pierde al cerrar la pestaña.
RUTA = Path("seguimiento") / "solo en esta sesión del navegador"


def cargar_seguimiento() -> pd.DataFrame:
    t = st.session_state.get("_seguimiento_publico")
    if t is None:
        t = pd.DataFrame({c: pd.Series(dtype="datetime64[ns]" if c in ("registrado", "fecha_contacto") else str)
                          for c in COLUMNAS})
    return t.sort_values(["estudiante", "fecha_contacto", "registrado"]).reset_index(drop=True)


def registrar(estudiante: str, asesor: str, alerta: str, accion: str, fecha_contacto, nota: str) -> None:
    fila = pd.DataFrame([{"registrado": pd.Timestamp.now().floor("s"), "fecha_contacto": pd.Timestamp(fecha_contacto),
                          "estudiante": estudiante, "asesor": asesor, "alerta": alerta, "accion": accion,
                          "nota": nota.strip()[:500]}])
    st.session_state["_seguimiento_publico"] = pd.concat([cargar_seguimiento(), fila], ignore_index=True)


def borrar_ultimo(estudiante: str) -> bool:
    t = cargar_seguimiento()
    propios = t[t.estudiante.eq(estudiante)]
    if propios.empty:
        return False
    st.session_state["_seguimiento_publico"] = t.drop(index=propios.registrado.idxmax()).reset_index(drop=True)
    return True
