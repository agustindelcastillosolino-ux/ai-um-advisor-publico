"""Carga de las tablas que genera el notebook (carpeta salidas/). La plataforma solo lee: no recalcula nada."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from codigos import codigo   # código corto en pantalla (E-xxxxx, A-xxxxx), el mismo que usa la API

# Carpeta con las salidas del notebook. Se puede cambiar con la variable de entorno AI_UM_SALIDAS.
CARPETA = Path(os.environ.get("AI_UM_SALIDAS", Path(__file__).resolve().parents[1] / "salidas"))

ORDEN_ALERTAS = {
    "atraso actual": 0,
    "riesgo de atraso (probabilidad alta)": 1,
    "cierre de carrera exigente": 2,
    "posible salida (sin materias en dos semestres)": 3,
    "sin alerta": 9,
}
ETIQUETA_ALERTA = {
    "atraso actual": "🔴 Atraso actual",
    "riesgo de atraso (probabilidad alta)": "🟠 Riesgo de atraso",
    "cierre de carrera exigente": "🟡 Cierre de carrera exigente",
    "posible salida (sin materias en dos semestres)": "🟣 Posible salida",
    "sin alerta": "🟢 Sin alerta",
}
# Nombre corto, color de insignia (st.badge) e ícono de cada tipo de alerta. Los colores coinciden con los círculos de arriba.
ESTILO_ALERTA = {
    "atraso actual": ("Atraso actual", "red", ":material/trending_down:"),
    "riesgo de atraso (probabilidad alta)": ("Riesgo de atraso", "orange", ":material/warning:"),
    "cierre de carrera exigente": ("Cierre de carrera exigente", "yellow", ":material/flag:"),
    "posible salida (sin materias en dos semestres)": ("Posible salida", "violet", ":material/directions_walk:"),
    "sin alerta": ("Sin alerta", "green", ":material/check_circle:"),
}


def colores_grafico() -> dict:
    """Colores de los gráficos de Altair según el modo (claro u oscuro) que eligió el visitante."""
    if st.context.theme.type == "dark":
        return {"azul": "#5b9be6", "naranja": "#f08458", "gris": "#c4c3bd", "rojo": "#ef6b6b"}
    return {"azul": "#2a78d6", "naranja": "#eb6834", "gris": "#52514e", "rojo": "#c0392b"}




def _verificar_carpeta():
    faltan = [f for f in ["estudiantes_hoy.csv", "panel_estudiante_semestre.csv", "modelo_atraso.json"]
              if not (CARPETA / f).is_file()]
    if faltan:
        st.error(f"No se encontraron {', '.join(faltan)} en `{CARPETA}`. "
                 "Ejecutá el notebook `AI_UM_Advisor_Analisis_completo.ipynb` (sección 7.2) y copiá la carpeta `salidas/` junto a la carpeta `app/`.")
        st.stop()


COLUMNAS_NECESARIAS = ["id", "asesor", "generacion", "semestre", "periodo", "avance", "cred_ganados_acum", "cred_intentados",
                       "tasa_aprob_sem", "n_reprobadas_acum", "n_no_se_presento_acum", "prom_acum", "entrevistas_acum",
                       "tipo_alerta", "prob_atraso", "faltan", "ritmo_nec", "banda_riesgo", "factores_suben", "factores_bajan",
                       "ultimo_semestre_con_materias"]


@st.cache_data
def cargar_estudiantes() -> pd.DataFrame:
    _verificar_carpeta()
    t = pd.read_csv(CARPETA / "estudiantes_hoy.csv", dtype={"id": str, "asesor": str})
    faltan = [c for c in COLUMNAS_NECESARIAS if c not in t.columns]
    if faltan:
        st.error(f"A `estudiantes_hoy.csv` le faltan columnas: {', '.join(faltan)}. "
                 "Probablemente cambió su nombre en el notebook; hay que actualizar la app o volver al nombre anterior.")
        st.stop()
    t["estudiante"] = t.id.map(lambda v: codigo(v, "E"))
    t["asesor_cod"] = t.asesor.map(lambda v: codigo(v, "A"))
    t["orden"] = t.tipo_alerta.map(ORDEN_ALERTAS).fillna(9)
    t["alerta"] = t.tipo_alerta.map(ETIQUETA_ALERTA).fillna(t.tipo_alerta)
    t["ritmo_nec"] = t.ritmo_nec.replace([np.inf, -np.inf], np.nan)
    # Dentro de cada alerta: mayor probabilidad, mayor ritmo necesario o menor avance primero.
    t["clave_riesgo"] = t.prob_atraso.fillna(0) * 100 + t.ritmo_nec.fillna(0) - t.avance.fillna(1)
    # Columnas que no exportaban las versiones viejas del notebook; si faltan, la app sigue funcionando sin ellas.
    for col in ["n_pendientes", "n_criticas_pendientes", "n_materias_en_curso", "n_recursadas_acum"]:
        if col not in t.columns:
            t[col] = np.nan
    t["ultima_entrevista"] = pd.to_datetime(t["ultima_entrevista"]) if "ultima_entrevista" in t.columns else pd.NaT
    return t.sort_values(["orden", "clave_riesgo"], ascending=[True, False]).reset_index(drop=True)


@st.cache_data
def cargar_panel() -> pd.DataFrame:
    _verificar_carpeta()
    return pd.read_csv(CARPETA / "panel_estudiante_semestre.csv", dtype={"id": str})


@st.cache_data
def cargar_modelo() -> dict:
    _verificar_carpeta()
    return json.loads((CARPETA / "modelo_atraso.json").read_text(encoding="utf-8"))


@st.cache_data
def cargar_materias() -> pd.DataFrame:
    """Detalle por materia. Devuelve una tabla vacía si el notebook todavía no exporta el archivo."""
    ruta = CARPETA / "materias_estudiante.csv"
    if not ruta.is_file():
        return pd.DataFrame(columns=["id", "materia", "idx", "periodo", "creditos", "cred_ganados", "nota", "resultado",
                                     "intento", "situacion_materia", "critica", "unidad"])
    return pd.read_csv(ruta, dtype={"id": str, "materia": str})


@st.cache_data
def cargar_entrevistas() -> pd.DataFrame:
    """Historial de entrevistas. Devuelve una tabla vacía si el notebook todavía no exporta el archivo."""
    ruta = CARPETA / "entrevistas_estudiante.csv"
    columnas = ["id", "fecha", "idx", "periodo", "registra_temas", "registra_areas_fuertes", "registra_areas_debiles",
                "registra_metas", "antes_del_inicio"]
    if not ruta.is_file():
        return pd.DataFrame(columns=columnas)
    t = pd.read_csv(ruta, dtype={"id": str, "asesor": str}, parse_dates=["fecha"])
    return t.sort_values(["id", "fecha"])


@st.cache_data
def cargar_ficha_modelo() -> str:
    """Texto de la ficha del modelo que escribe el notebook (vacío si no está)."""
    ruta = CARPETA / "ficha_modelo.md"
    return ruta.read_text(encoding="utf-8") if ruta.is_file() else ""


def es_demo() -> bool:
    """True si la carpeta salidas/ tiene datos ficticios (versión de demostración)."""
    return bool(cargar_modelo()["parametros"].get("demo", False))


def hay_detalle() -> bool:
    return (CARPETA / "materias_estudiante.csv").is_file() and (CARPETA / "entrevistas_estudiante.csv").is_file()


def fecha_referencia() -> pd.Timestamp:
    """Fecha más reciente de los datos; se usa para decir hace cuánto fue la última entrevista."""
    f = cargar_modelo()["parametros"].get("fecha_ultima_entrevista")
    if f:
        return pd.Timestamp(f)
    e = cargar_entrevistas()
    return e.fecha.max() if len(e) else pd.Timestamp.today().normalize()


def fecha_corte() -> str:
    return cargar_modelo()["parametros"].get("periodo_datos") or cargar_panel().periodo.max()
