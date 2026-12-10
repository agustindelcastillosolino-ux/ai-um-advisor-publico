"""Cómo funciona la plataforma: qué significa cada alerta, cómo se calcula y cuáles son los límites del modelo.
Todo sale de las salidas del notebook (modelo_atraso.json y ficha_modelo.md); no hay cifras escritas a mano."""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from datos import ESTILO_ALERTA, colores_grafico, cargar_estudiantes, cargar_ficha_modelo, cargar_modelo, es_demo
from textos import num, pct

est, modelo = cargar_estudiantes(), cargar_modelo()
params, desc, mod = modelo["parametros"], modelo.get("descripcion_modelo", {}), modelo.get("modelo", {})
metr = modelo.get("metricas_validacion", {})
sem_mod = params.get("sem_max_modelo", params["sem_max_atraso"] - 2)
conteo = est.tipo_alerta.value_counts()
con_alerta = int(est.tipo_alerta.ne("sin alerta").sum())

st.title("Cómo funciona", icon=":material/menu_book:")
st.caption(f"Qué significa cada alerta, de dónde sale y qué tan confiable es. Datos al cierre de {params['periodo_datos']}.")

st.info("La plataforma ordena a quién conviene contactar primero. Ninguna alerta es un diagnóstico ni implica una decisión "
        "sobre el estudiante: la decisión es siempre del asesor.", icon=":material/info:", title="Para qué sirve")

# ------------------------------------------------------------------------------------------ Avance
st.subheader("La medida base: el avance", icon=":material/speed:")
st.markdown(
    f"El **avance** compara los créditos que el estudiante ganó con los que se esperaría que tuviera a esta altura: "
    f"**{num(params['creditos_ref'])} créditos por semestre**, contando desde el primer semestre en que cursó materias. "
    f"Un avance de 100 % es ir al ritmo esperado; no es el porcentaje de la carrera completado. "
    f"Se considera **atrasado** a quien tiene un avance menor al **{pct(params['umbral_atraso'])}**.")

# ------------------------------------------------------------------------------------------ Alertas
st.subheader("Los cuatro tipos de alerta", icon=":material/notifications:")
st.caption("Cada estudiante recibe una sola alerta, en este orden de prioridad. Entre paréntesis, cuántos estudiantes la tienen hoy.")
DEFINICIONES = {
    "atraso actual": (f"Está en los semestres 1 a {sem_mod} y su avance ya es menor al {pct(params['umbral_atraso'])}.",
                      "Regla, sin modelo."),
    "riesgo de atraso (probabilidad alta)": (
        f"Hoy va al día (semestres 1 a {sem_mod}), pero el modelo estima una probabilidad de {pct(params['banda_alta'])} o más "
        f"de quedar atrasado dentro de un año.", "Modelo estadístico (ver abajo)."),
    "cierre de carrera exigente": (
        f"Está en el semestre {sem_mod + 1} o más y, para terminar en el semestre {params['sem_limite_cierre']}, necesitaría cursar "
        f"más de {num(params['creditos_ref'])} créditos por semestre (o ya pasó ese plazo).",
        "Indicador exploratorio, a validar con los asesores."),
    "posible salida (sin materias en dos semestres)": (
        "Figura como activo, pero no cursó materias en los dos últimos semestres cerrados y no está inscripto en el semestre en curso.",
        "Regla descriptiva: puede ser una pausa, un intercambio, un estado sin actualizar o un abandono."),
}
with st.grid(2, min_column_width=280):
    for tipo, (que, origen) in DEFINICIONES.items():
        corto, color, icono = ESTILO_ALERTA[tipo]
        with st.container(border=True, height="stretch"):
            st.badge(f"{corto} ({int(conteo.get(tipo, 0))})", icon=icono, color=color)
            st.markdown(que)
            st.caption(f"Origen: {origen}")

n_modelo = int(conteo.get("riesgo de atraso (probabilidad alta)", 0))
if es_demo():
    st.markdown(f"En esta demostración, de las **{con_alerta} alertas**, **{n_modelo}** vienen del modelo y el resto de reglas. "
                "Con los datos reales la proporción del modelo es todavía menor, porque casi todos los estudiantes inscriptos "
                "de la muestra están en los últimos semestres o ya atrasados.")
else:
    st.markdown(f"Hoy, de las **{con_alerta} alertas**, **{n_modelo}** vienen del modelo y el resto de reglas. "
                "La razón es la muestra: casi todos los estudiantes inscriptos están en los últimos semestres o ya atrasados, "
                "y el modelo solo se aplica a quienes van al día en los primeros semestres.")

# ------------------------------------------------------------------------------------------ Modelo
st.subheader("El modelo de riesgo de atraso", icon=":material/model_training:")
st.markdown(f"Es una **{desc.get('tipo', 'regresión logística')}** con {desc.get('n_variables', len(mod.get('variables', [])))} variables, "
            f"entrenada con {num(mod.get('entrenamiento', {}).get('situaciones'))} situaciones de estudiantes al día, "
            f"de las cuales {num(mod.get('entrenamiento', {}).get('positivos'))} terminaron atrasadas un año después. "
            "Se evaluó como se usaría en la práctica: se entrena con los años anteriores y se prueba en el año siguiente.")
if metr:
    with st.grid(3, min_column_width=200):
        st.metric("Atrasos anticipados", pct(metr.get("Recall en el 20 % priorizado")), border=True,
                  delta_description="revisando el 20 % de mayor riesgo",
                  help="De todos los estudiantes que se atrasaron, qué proporción estaba entre el 20 % que el modelo marcó como de mayor riesgo. "
                       "Ordenando al azar sería 20 %. Se mide ordenando juntos los cuatro años de la prueba; si en cambio se revisa "
                       "el 20 % de cada semestre, como se usaría la herramienta, el informe reporta la cifra por semestre.")
        st.metric("Priorizados que se atrasaron", pct(metr.get("Precisión en el 20 % priorizado")), border=True,
                  delta_description="uno de cada cinco, aproximadamente",
                  help="Aproximadamente uno de cada cinco priorizados se atrasa: la lista sirve para decidir a quién llamar primero, "
                       "no para concluir que se va a atrasar.")
        st.metric("Capacidad de ordenar (ROC-AUC)", num(metr.get("ROC-AUC"), 2), border=True,
                  delta_description="1 = perfecto; 0,5 = al azar",
                  help="1 es un orden perfecto y 0,5 es un orden al azar.")
st.caption(f"Validación temporal: {desc.get('validacion', '')}.")

if mod.get("coeficientes"):
    pesos = pd.DataFrame({"Variable": desc.get("variables_texto", mod["variables"]), "coef": mod["coeficientes"]})
    pesos["Cambio de chance"] = np.exp(pesos.coef)
    pesos["Sentido"] = np.where(pesos.coef < 0, "Baja el riesgo", "Sube el riesgo")
    pesos["Cambio (%)"] = (pesos["Cambio de chance"] - 1) * 100
    pesos["Etiqueta"] = pesos["Cambio (%)"].map(lambda v: f"{v:+.0f} %".replace("-", "−"))
    pesos = pesos.reindex(pesos.coef.abs().sort_values(ascending=False).index)
    orden = list(pesos.Variable)
    with st.container(border=True):
        st.markdown("**Qué pesa en el modelo**")
        base_g = alt.Chart(pesos).encode(y=alt.Y("Variable:N", sort=orden, title=None, axis=alt.Axis(labelLimit=260)))
        barras_g = base_g.mark_bar(cornerRadius=3).encode(
            x=alt.X("Cambio (%):Q", title="Cambio en la chance estimada de atraso por un desvío más de la variable (%)",
                    scale=alt.Scale(domain=[-100, 40])),
            color=alt.Color("Sentido:N", scale=alt.Scale(domain=["Baja el riesgo", "Sube el riesgo"], range=[colores_grafico()["azul"], colores_grafico()["naranja"]]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Variable", alt.Tooltip("Etiqueta:N", title="Cambio de chance"), "Sentido"])
        cero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=colores_grafico()["gris"]).encode(x="x:Q")
        st.altair_chart(barras_g + cero, width="stretch", height=220,
                        alt="Peso de cada variable del modelo: cuánto cambia la chance estimada de atraso por un desvío")
        st.caption("El avance es, por lejos, la señal más fuerte. Son asociaciones que usa el modelo, no causas. "
                   "En la ficha de cada estudiante con riesgo se explica qué factores le suben o le bajan el riesgo.")

# ------------------------------------------------------------------------------------------ Límites
st.subheader("Qué tener en cuenta", icon=":material/warning:")
st.markdown(
    f"- **El modelo no le gana a una regla simple.** Ordenar por menor avance detecta casi lo mismo; lo que agrega el modelo es "
    f"una probabilidad y una explicación por estudiante.\n"
    f"- **La mayoría de las alertas de riesgo no termina en atraso.** La alerta propone una conversación; no anticipa el resultado.\n"
    f"- **Los datos de materias no están completos.** La hoja de materias registra cerca del 82 % de los créditos de un egresado, "
    f"sobre todo al final de la carrera. Por eso, desde el semestre {sem_mod + 1} se usa el indicador de cierre en lugar del avance.\n"
    f"- **La muestra tiene pocos estudiantes de las generaciones recientes.** El modelo se entrenó sobre todo con las cohortes 2018-2022.\n"
    f"- **No usa** sexo, beca, nacionalidad, estado administrativo ni notas de liceo.\n"
    f"- **Las definiciones son supuestos a validar con los asesores:** {num(params['creditos_ref'])} créditos por semestre, "
    f"el umbral de {pct(params['umbral_atraso'])}, las bandas de riesgo y el plazo de {params['sem_limite_cierre']} semestres del cierre.")

ficha = cargar_ficha_modelo()
if ficha:
    with st.expander("Ficha técnica completa del modelo", icon=":material/description:"):
        st.markdown(ficha)
with st.expander("Parámetros usados", icon=":material/tune:"):
    nombres = {"creditos_ref": "Créditos esperados por semestre", "umbral_atraso": "Umbral de atraso",
               "sem_max_atraso": "Atraso medido hasta el semestre", "sem_max_modelo": "Modelo aplicado hasta el semestre",
               "sem_limite_cierre": "Plazo del indicador de cierre (semestre)", "meta_hoja_cierre": "Meta de créditos del cierre",
               "ritmo_muy_exigente": "Ritmo muy exigente desde (créditos/semestre)", "banda_media": "Banda de riesgo media desde",
               "banda_alta": "Banda de riesgo alta desde", "capacidad_semanal": "Estudiantes por asesor y semana",
               "periodo_datos": "Último semestre cerrado", "periodo_en_curso": "Semestre en curso",
               "fecha_ultima_entrevista": "Fecha más reciente de los datos"}
    st.table(pd.DataFrame([(nombres[k], pct(v) if k in ("umbral_atraso", "banda_media", "banda_alta") else
                            (num(v) if isinstance(v, (int, float)) else v)) for k, v in params.items() if k in nombres],
                          columns=["Parámetro", "Valor"]).set_index("Parámetro"))
