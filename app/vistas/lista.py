import streamlit as st

import pandas as pd

from datos import cargar_estudiantes, cargar_modelo, fecha_referencia, ESTILO_ALERTA, ETIQUETA_ALERTA
from seguimiento import ultimo_por_estudiante
from textos import fecha_larga, num, pct

est = cargar_estudiantes()
params = cargar_modelo()["parametros"]
asesor = st.session_state.get("asesor", "Todos los asesores")
base = est if asesor == "Todos los asesores" else est[est.asesor_cod.eq(asesor)]

st.title("Asesorados", icon=":material/groups:")
st.caption(("Todos los asesores" if asesor == "Todos los asesores" else f"Asesor {asesor}") +
           f" · {len(base)} estudiantes. Ordenados por tipo de alerta y, dentro de cada tipo, del mayor al menor riesgo.")

# Resumen: una tarjeta por tipo de alerta. Se acomodan solas al ancho de la pantalla.
with st.container(horizontal=True):
    for tipo, (corto, _, icono) in ESTILO_ALERTA.items():
        st.metric(corto, int(base.tipo_alerta.eq(tipo).sum()), icon=icono, border=True)

with st.container(border=True):
    tipos = st.pills("Tipo de alerta", list(ETIQUETA_ALERTA), selection_mode="multi", key="f_tipos",
                     default=[k for k in ETIQUETA_ALERTA if k != "sin alerta"], format_func=ETIQUETA_ALERTA.get)
    f2, f3, f4 = st.columns([1.2, 1, 1.3], vertical_alignment="bottom")
    gens = sorted(base.generacion.dropna().astype(int).unique())
    gen_sel = f2.multiselect("Generación", gens, placeholder="Todas")
    buscar = f3.text_input("Buscar código", placeholder="E-…", icon=":material/search:")
    referencia = fecha_referencia()
    with f4:
        sin_contacto = st.toggle("Sin entrevista en 12 meses", help=f"Estudiantes sin entrevistas registradas en los 12 meses anteriores al {fecha_larga(referencia)}, "
                                                                    "la fecha más reciente de los datos.")
        sin_seguimiento = st.toggle("Sin seguimiento registrado", help="Estudiantes para los que todavía no se registró ninguna acción en la pestaña Seguimiento de la ficha.")

# Último seguimiento registrado por el asesor (pestaña Seguimiento de la ficha).
ult_seg = ultimo_por_estudiante()
base = base.assign(seguimiento=base.estudiante.map(
    lambda e: f"{ult_seg.loc[e, 'accion']} · {ult_seg.loc[e, 'fecha_contacto']:%d/%m/%Y}" if e in ult_seg.index else None))

vista = base[base.tipo_alerta.isin(tipos)]
if sin_seguimiento:
    vista = vista[vista.seguimiento.isna()]
if gen_sel:
    vista = vista[vista.generacion.isin(gen_sel)]
if buscar:
    vista = vista[vista.estudiante.str.contains(buscar.strip(), case=False)]
if sin_contacto:
    vista = vista[~vista.ultima_entrevista.gt(referencia - pd.DateOffset(years=1))]

columnas = ["estudiante", "alerta", "seguimiento", "generacion", "semestre", "avance", "banda_riesgo", "ritmo_nec",
            "n_reprobadas_acum", "n_pendientes", "ultima_entrevista", "ultimo_semestre_con_materias"]
if asesor == "Todos los asesores":
    columnas.insert(1, "asesor_cod")
mostrar = vista[columnas].copy()
mostrar["avance"] = (mostrar.avance * 100).round()
mostrar["banda_riesgo"] = mostrar.banda_riesgo.fillna("—").str.capitalize()
mostrar["ritmo_nec"] = vista.ritmo_nec.map(lambda v: "—" if v != v else f"{v:.0f}")
mostrar.loc[vista.tipo_alerta.eq("cierre de carrera exigente") & vista.ritmo_nec.isna(), "ritmo_nec"] = f"superó {params['sem_limite_cierre']} sem."
if vista.empty:
    st.info("Ningún estudiante cumple los filtros elegidos.", icon=":material/filter_alt_off:")
st.caption(":material/touch_app: Hacé clic en una fila para abrir la ficha del estudiante.")
sel = st.dataframe(
    mostrar, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
    alt="Lista de estudiantes con su tipo de alerta e indicadores principales",
    placeholder="—",   # texto de las celdas vacías (por ejemplo, sin seguimiento o sin entrevistas)
    column_config={
        "estudiante": st.column_config.TextColumn("Estudiante"),
        "asesor_cod": st.column_config.TextColumn("Asesor"),
        "alerta": st.column_config.TextColumn("Alerta", width="medium"),
        "seguimiento": st.column_config.TextColumn("Último seguimiento", help="Última acción registrada en la pestaña Seguimiento de la ficha. Vacío: sin seguimiento."),
        "generacion": st.column_config.NumberColumn("Generación", format="%d"),
        "semestre": st.column_config.NumberColumn("Semestre", format="%d"),
        "avance": st.column_config.ProgressColumn("Avance vs. esperado", min_value=0, max_value=120, format="%d %%",
                                                  help=f"Créditos ganados / créditos esperados ({num(params['creditos_ref'])} por semestre). {pct(params['umbral_atraso'])} es el umbral de atraso."),
        "banda_riesgo": st.column_config.TextColumn("Riesgo de atraso", help=f"Solo para estudiantes al día en los semestres 1 a {params.get('sem_max_modelo', params['sem_max_atraso'] - 2)}."),
        "ritmo_nec": st.column_config.TextColumn("Créditos/sem. necesarios",
                                                   help=f"Para terminar en el semestre {params['sem_limite_cierre']}. Solo semestre {params.get('sem_max_modelo', params['sem_max_atraso'] - 2) + 1} en adelante."),
        "n_reprobadas_acum": st.column_config.NumberColumn("Reprobadas", format="%d"),
        "n_pendientes": st.column_config.NumberColumn("Pendientes", format="%d", help="Materias reprobadas que todavía no aprobó ni está cursando."),
        "ultima_entrevista": st.column_config.DateColumn("Última entrevista", format="DD/MM/YYYY", help="Vacío: sin entrevistas registradas."),
        "ultimo_semestre_con_materias": st.column_config.TextColumn("Último semestre cursado"),
    },
)
sin_12m = int((~vista.ultima_entrevista.gt(referencia - pd.DateOffset(years=1))).sum())
st.caption(f"{len(vista)} estudiantes en la vista; {sin_12m} sin entrevistas registradas en los últimos 12 meses; "
           f"{int(vista.seguimiento.isna().sum())} sin seguimiento registrado.")

filas = sel.selection.rows
if filas:
    st.session_state["estudiante"] = vista.iloc[filas[0]].estudiante
    st.switch_page("vistas/ficha.py")
