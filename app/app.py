"""AI UM Advisor: plataforma del asesor (versión 1). Ejecutar desde la carpeta plataforma/ con:  streamlit run app/app.py"""
import streamlit as st

from datos import cargar_estudiantes, es_demo, fecha_corte
from textos import AVISO

st.set_page_config(page_title="AI UM Advisor", page_icon=":material/school:", layout="wide")

est = cargar_estudiantes()

paginas = st.navigation([
    st.Page("vistas/lista.py", title="Asesorados", icon=":material/groups:", default=True),
    st.Page("vistas/ficha.py", title="Ficha del estudiante", icon=":material/person:"),
    st.Page("vistas/consultas.py", title="Consultas", icon=":material/forum:"),
    st.Page("vistas/modelo.py", title="Cómo funciona", icon=":material/menu_book:", url_path="como-funciona"),
])

# Selector de asesor, compartido por todas las páginas.
with st.sidebar:
    st.subheader("AI UM Advisor", icon=":material/school:")
    if es_demo():
        st.badge("Versión de demostración", icon=":material/science:", color="orange")
        st.caption("Estudiantes, asesores, materias y entrevistas **ficticios**. El modelo y sus resultados son los del análisis real.")
    else:
        st.caption(f"Datos al cierre de {fecha_corte()} · muestra ampliada de FCEE")
    conteo = (est[est.tipo_alerta.ne("sin alerta")].groupby("asesor_cod").size()
              .reindex(est.asesor_cod.unique(), fill_value=0).sort_values(ascending=False))
    opciones = ["Todos los asesores"] + list(conteo.index)
    st.selectbox("Asesor", opciones, key="asesor",
                 format_func=lambda a: a if a == "Todos los asesores" else f"{a} · {conteo[a]} con alerta")
    st.space("medium")
    st.caption(f":material/info: {AVISO}")
paginas.run()
