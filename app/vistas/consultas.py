"""Consultas guiadas sobre el estudiante seleccionado. Responde solo con los datos de la plataforma,
sin enviar información a servicios externos (acuerdo de confidencialidad). La lógica está en app/consultas_guiadas.py,
la misma que usa la API."""
import streamlit as st

from consultas_guiadas import responder as responder_guiada
from datos import ESTILO_ALERTA, cargar_entrevistas, cargar_estudiantes, cargar_materias, cargar_modelo, cargar_panel, fecha_referencia

est, panel, modelo = cargar_estudiantes(), cargar_panel(), cargar_modelo()
params = modelo["parametros"]
asesor = st.session_state.get("asesor", "Todos los asesores")
base = est if asesor == "Todos los asesores" else est[est.asesor_cod.eq(asesor)]
if base.empty:
    st.info("Este asesor no tiene estudiantes en la muestra."); st.stop()
codigos = list(base.estudiante)
actual = st.session_state.get("estudiante")
codigo = st.selectbox("Estudiante", codigos, index=codigos.index(actual) if actual in codigos else 0)
st.session_state["estudiante"] = codigo
f = base.set_index("estudiante").loc[codigo]
h = panel[panel.id.eq(f.id)].sort_values("idx")
mat = cargar_materias(); mat = mat[mat.id.eq(f.id)]
ent = cargar_entrevistas(); ent = ent[ent.id.eq(f.id)]
referencia = fecha_referencia()

st.title(f"Consultas sobre {codigo}", icon=":material/forum:")
corto, color, icono = ESTILO_ALERTA.get(f.tipo_alerta, (f.tipo_alerta, "gray", None))
with st.container(horizontal=True, vertical_alignment="center"):
    st.badge(corto, icon=icono, color=color)
    st.caption("Versión guiada: reconoce preguntas sobre la alerta, el avance, las materias reprobadas o pendientes, lo que cursa ahora, "
               "el promedio, las entrevistas y la trayectoria. Responde solo con los datos de la plataforma, sin enviarlos a servicios externos.")


hist = st.session_state.setdefault("chat", {}).setdefault(codigo, [])
SUGERENCIAS = [("¿Por qué aparece esta alerta?", ":material/help:"), ("¿Qué materias tiene pendientes?", ":material/assignment_late:"),
               ("¿Qué cursa ahora?", ":material/event_available:"), ("¿Cuándo fue la última entrevista?", ":material/forum:")]
pregunta = None
with st.container(horizontal=True):
    for texto, icono_s in SUGERENCIAS:
        if st.button(texto, icon=icono_s):
            pregunta = texto
pregunta = st.chat_input("Escribí una pregunta sobre este estudiante") or pregunta

if pregunta:
    resp, usados = responder_guiada(pregunta, f, h, mat, ent, params, modelo, referencia)
    hist.append(("user", pregunta, []))
    hist.append(("assistant", resp, usados))

if not hist:
    st.caption(":material/lightbulb: Elegí una de las preguntas de arriba o escribí la tuya abajo.")
for rol, texto, usados in hist:
    with st.chat_message(rol, avatar=":material/person:" if rol == "user" else ":material/school:"):
        st.markdown(texto)
        if usados:
            st.caption(":material/database: Datos usados: " + ", ".join(usados))
