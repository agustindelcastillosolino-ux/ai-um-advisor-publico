import altair as alt
import pandas as pd
import streamlit as st

from datos import (ESTILO_ALERTA, colores_grafico, cargar_entrevistas, cargar_estudiantes, cargar_materias, cargar_modelo, cargar_panel,
                   fecha_referencia, hay_detalle)
from seguimiento import ACCIONES, ICONO_ACCION, RUTA as RUTA_SEGUIMIENTO, borrar_ultimo, cargar_seguimiento, registrar
from textos import campos_entrevista, fecha_larga, hace_cuanto, num, pct, plural, por_que, resumen_pendientes

est, panel, modelo = cargar_estudiantes(), cargar_panel(), cargar_modelo()
params = modelo["parametros"]
asesor = st.session_state.get("asesor", "Todos los asesores")
base = est if asesor == "Todos los asesores" else est[est.asesor_cod.eq(asesor)]
if base.empty:
    st.info("Este asesor no tiene estudiantes en la muestra."); st.stop()

codigos = list(base.estudiante)
actual = st.session_state.get("estudiante")
codigo = st.selectbox("Estudiante", codigos, index=codigos.index(actual) if actual in codigos else 0,
                      format_func=lambda c: f"{c} · {base.set_index('estudiante').loc[c, 'alerta']}")
st.session_state["estudiante"] = codigo
f = base.set_index("estudiante").loc[codigo]
mat = cargar_materias(); mat = mat[mat.id.eq(f.id)]
ent = cargar_entrevistas(); ent = ent[ent.id.eq(f.id)]
referencia = fecha_referencia()

corto, color, icono = ESTILO_ALERTA.get(f.tipo_alerta, (f.tipo_alerta, "gray", None))
st.title(f"Estudiante {codigo}", icon=":material/person:")
with st.container(horizontal=True, vertical_alignment="center"):
    st.badge(corto, icon=icono, color=color)
    st.caption(f"Asesor {f.asesor_cod} · Generación {int(f.generacion)} · Semestre {num(f.semestre)} desde su inicio · "
               f"Datos al cierre de {f.periodo if pd.notna(f.periodo) else '-'}")

# Indicadores clave: grilla de tarjetas del mismo ancho (dos filas de 3; menos columnas en pantallas angostas).
ultima = "Ninguna" if pd.isna(f.ultima_entrevista) else pd.Timestamp(f.ultima_entrevista).strftime("%d/%m/%y")
with st.grid(3, min_column_width=180):
    st.metric("Avance vs. esperado", pct(f.avance), border=True,
              help=f"Créditos ganados / ({num(params['creditos_ref'])} × semestres). La alerta de atraso se activa por debajo de {pct(params['umbral_atraso'])}.")
    st.metric("Créditos ganados", num(f.cred_ganados_acum), border=True)
    st.metric("Promedio acumulado", num(f.prom_acum, 1), border=True, help="Ponderado por créditos, escala 0-12, sin contar exámenes no rendidos.")
    st.metric("Materias reprobadas", num(f.n_reprobadas_acum), border=True,
              help=f"De ellas, {num(f.n_no_se_presento_acum)} por no presentarse." +
                   ("" if pd.isna(f.n_pendientes) else f" Siguen pendientes {num(f.n_pendientes)}."))
    if pd.notna(f.prob_atraso):
        st.metric("Riesgo a un año", f.banda_riesgo.capitalize(), border=True,
                  help=f"Riesgo de atraso en un año. Probabilidad estimada: {pct(f.prob_atraso)}. Bandas: baja hasta {pct(params.get('banda_media', .05))}, "
                       f"alta desde {pct(params.get('banda_alta', .15))}.")
    elif pd.notna(f.ritmo_nec):
        st.metric("Ritmo para terminar", num(f.ritmo_nec) + " cr./sem.", border=True,
                  help=f"Para terminar en el semestre {params['sem_limite_cierre']}. Referencia: {num(params['creditos_ref'])}.")
    else:
        st.metric("Riesgo a un año", "No aplica", border=True,
                  help=f"Riesgo de atraso en un año. El modelo se aplica a estudiantes al día en los semestres 1 a {params.get('sem_max_modelo', params['sem_max_atraso'] - 2)}.")
    st.metric("Última entrevista", ultima, border=True,
              delta=None if pd.isna(f.ultima_entrevista) else hace_cuanto(f.ultima_entrevista, referencia), delta_color="off", delta_arrow="off",
              help=f"Entrevistas registradas: {num(f.entrevistas_acum)}. El tiempo se cuenta hasta la fecha más reciente de los datos ({fecha_larga(referencia)}).")

n_pend = int(mat.loc[mat.situacion_materia.eq("Reprobada, pendiente"), "materia"].nunique())
seg = cargar_seguimiento(); seg = seg[seg.estudiante.eq(codigo)]
tab_resumen, tab_materias, tab_entrevistas, tab_seguimiento = st.tabs([
    ":material/insights: Resumen",
    (f":material/menu_book: Materias ({n_pend} {'pendiente' if n_pend == 1 else 'pendientes'})" if len(mat) else ":material/menu_book: Materias"),
    f":material/forum: Entrevistas ({len(ent)})",
    f":material/checklist: Seguimiento ({len(seg)})"])

# ------------------------------------------------------------------------------------------ Resumen
with tab_resumen:
    if f.tipo_alerta != "sin alerta":
        exp = por_que(f, params, modelo)
        with st.container(border=True):
            st.markdown(f"**:material/help: ¿Por qué aparece esta alerta?** {exp['titulo']}.")
            for s in exp["factores"]:
                st.markdown(f"- {s}")
            if exp.get("en_contra"):
                st.markdown("**:material/thumb_up: Lo que juega a favor del estudiante:**")
                for s in exp["en_contra"]:
                    st.markdown(f"- {s}")
            st.caption(f"Origen: {exp['origen']} La alerta propone una conversación; no anticipa el resultado.")

    h = panel[panel.id.eq(f.id)].sort_values("idx")
    if h.empty:
        st.info("Este estudiante no tiene materias registradas en semestres cerrados.")
    else:
        st.subheader("Trayectoria por semestre", icon=":material/timeline:")
        h = h.assign(avance_pct=h.avance * 100)
        orden_x = list(h.periodo)          # orden cronológico explícito: las capas del gráfico no lo conservan solas
        c = colores_grafico()
        barras = alt.Chart(h).mark_bar(color=c["azul"], opacity=.85).encode(
            x=alt.X("periodo:N", title=None, sort=orden_x), y=alt.Y("cred_ganados:Q", title="Créditos ganados"),
            tooltip=[alt.Tooltip("periodo", title="Semestre"), alt.Tooltip("cred_intentados", title="Cursados"),
                     alt.Tooltip("cred_ganados", title="Ganados"), alt.Tooltip("n_reprobadas", title="Reprobadas"),
                     alt.Tooltip("entrevistas", title="Entrevistas")])
        ref = alt.Chart(pd.DataFrame({"y": [params["creditos_ref"]]})).mark_rule(color=c["naranja"], strokeDash=[4, 4]).encode(y="y:Q")
        marcas = alt.Chart(h[h.entrevistas.gt(0)]).mark_point(shape="triangle-down", color=c["gris"], size=70, filled=True).encode(
            x=alt.X("periodo:N", sort=orden_x), y=alt.value(6),
            tooltip=[alt.Tooltip("periodo", title="Semestre"), alt.Tooltip("entrevistas", title="Entrevistas")])
        linea = alt.Chart(h).mark_line(color=c["gris"], point=True).encode(
            x=alt.X("periodo:N", title=None, sort=orden_x), y=alt.Y("avance_pct:Q", title="Avance vs. esperado (%)", scale=alt.Scale(domain=[0, 130])),
            tooltip=[alt.Tooltip("periodo", title="Semestre"), alt.Tooltip("avance_pct", title="Avance (%)", format=".0f")])
        umbral = alt.Chart(pd.DataFrame({"y": [params["umbral_atraso"] * 100]})).mark_rule(color=c["rojo"], strokeDash=[2, 3]).encode(y="y:Q")
        g1, g2 = st.columns(2)
        with g1.container(border=True):
            st.altair_chart((barras + ref + marcas).properties(height=260, title="Créditos ganados por semestre"),
                            width="stretch", alt="Créditos ganados por semestre, con la referencia y los semestres con entrevista")
            st.caption(f"Línea naranja: {num(params['creditos_ref'])} créditos de referencia. ▼: semestre con entrevista.")
        with g2.container(border=True):
            st.altair_chart((linea + umbral).properties(height=260, title="Avance acumulado vs. esperado"),
                            width="stretch", alt="Avance acumulado por semestre frente al umbral de atraso")
            st.caption(f"Línea roja: umbral de atraso ({pct(params['umbral_atraso'])}).")

        with st.expander("Detalle semestre a semestre", icon=":material/table_rows:"):
            tabla = h[["periodo", "semestre", "cred_intentados", "cred_ganados", "n_reprobadas", "n_no_se_presento",
                       "cred_ganados_acum", "avance", "prom_acum", "entrevistas"]].rename(columns={
                "periodo": "Semestre", "semestre": "N.º", "cred_intentados": "Cursados", "cred_ganados": "Ganados",
                "n_reprobadas": "Reprobadas", "n_no_se_presento": "No rendidas", "cred_ganados_acum": "Ganados acum.",
                "avance": "Avance", "prom_acum": "Promedio acum.", "entrevistas": "Entrevistas"})
            st.dataframe(tabla, hide_index=True, width="stretch",
                         column_config={"Avance": st.column_config.NumberColumn(format="percent"),
                                        "Promedio acum.": st.column_config.NumberColumn(format="%.1f")})

# ------------------------------------------------------------------------------------------ Materias
with tab_materias:
    if not hay_detalle():
        st.info("El detalle por materia no está en la carpeta `salidas/`. Se genera al ejecutar el notebook completo (sección 7.2).")
    elif mat.empty:
        st.info("Este estudiante no tiene materias registradas.")
    else:
        cerradas = mat[mat.resultado.ne("En curso")]
        ahora = mat[mat.resultado.eq("En curso")]
        pendientes = resumen_pendientes(mat)
        n_crit = int((pendientes["Materia crítica"].eq("Sí") & pendientes["Situación"].eq("Pendiente")).sum())
        recursa = ahora[ahora.situacion_materia.eq("Reprobada, la cursa ahora")]
        with st.container(horizontal=True):
            st.metric("Materias aprobadas", int(cerradas.resultado.eq("Aprobada").sum()), border=True, help=f"De {len(cerradas)} cursadas en semestres cerrados.")
            st.metric("Pendientes", n_pend, border=True, help="Materias reprobadas al menos una vez que todavía no aprobó ni está cursando.")
            st.metric("Pendientes críticas", n_crit, border=True,
                      help=f"Materia crítica: 30 intentos o más en la muestra y una tasa de reprobación de al menos el doble de la general "
                           f"({pct(params.get('tasa_reprobacion_global'), 1)}). Hay {num(params.get('n_materias_criticas'))} en total.")
            st.metric(f"Cursa en {params.get('periodo_en_curso', 'el semestre en curso')}", len(ahora), border=True,
                      help="Materias en las que está inscripto en el semestre en curso; todavía no tienen nota." +
                           (f" {plural(len(recursa), 'ya la reprobó', 'ya las reprobó')} antes." if len(recursa) else ""))

        st.markdown("**:material/assignment_late: Materias reprobadas que todavía no aprobó**")
        if pendientes.empty:
            st.success("No tiene materias reprobadas sin aprobar.")
        else:
            st.dataframe(pendientes, hide_index=True, width="stretch",
                         column_config={"Créditos": st.column_config.NumberColumn(format="%.1f")})
            st.caption("Ordenadas con las críticas primero y, después, por cantidad de veces reprobada. "
                       "El archivo no trae el nombre de las materias, solo su código.")

        if len(ahora):
            st.markdown(f"**:material/event_available: Materias que cursa en {params.get('periodo_en_curso', 'el semestre en curso')}**")
            t = ahora.assign(antes=[("La reprobó antes" if s_ == "Reprobada, la cursa ahora" else "Primera vez" if n <= 1 else "Ya la cursó, sin resultado registrado")
                                    for n, s_ in zip(ahora.intento, ahora.situacion_materia)],
                             crit=ahora.critica.map({True: "Sí", False: "No"}))
            st.dataframe(t[["materia", "creditos", "antes", "crit", "unidad"]].rename(columns={
                "materia": "Materia", "creditos": "Créditos", "antes": "Antecedente", "crit": "Materia crítica", "unidad": "Unidad"}),
                hide_index=True, width="stretch", column_config={"Créditos": st.column_config.NumberColumn(format="%.1f")})

        with st.expander(f"Historial completo ({len(cerradas)} materias en semestres cerrados)", icon=":material/history:"):
            resultados = [r for r in ["Aprobada", "Reprobada", "No se presentó", "Sin resultado registrado"] if r in set(cerradas.resultado)]
            elegidos = st.multiselect("Resultado", resultados, default=resultados, key=f"res_{codigo}")
            t = cerradas[cerradas.resultado.isin(elegidos)].sort_values(["idx", "materia"], ascending=[False, True])
            st.dataframe(t.assign(crit=t.critica.map({True: "Sí", False: "No"}))[
                ["periodo", "materia", "creditos", "nota", "resultado", "intento", "crit", "unidad"]].rename(columns={
                    "periodo": "Semestre", "materia": "Materia", "creditos": "Créditos", "nota": "Nota", "resultado": "Resultado",
                    "intento": "Intento", "crit": "Materia crítica", "unidad": "Unidad"}),
                hide_index=True, width="stretch",
                column_config={"Créditos": st.column_config.NumberColumn(format="%.1f"), "Nota": st.column_config.NumberColumn(format="%d")})
            st.caption("«No se presentó»: materia sin créditos ganados y con nota final 0. "
                       "«Sin resultado registrado»: la fila no tiene créditos cursados ni ganados.")

# ------------------------------------------------------------------------------------------ Entrevistas
with tab_entrevistas:
    if not hay_detalle():
        st.info("El historial de entrevistas no está en la carpeta `salidas/`. Se genera al ejecutar el notebook completo (sección 7.2).")
    elif ent.empty:
        st.warning("No tiene entrevistas registradas." + (" Tiene una alerta activa: puede ser un buen momento para el primer contacto."
                                                          if f.tipo_alerta != "sin alerta" else ""))
    else:
        ultimo_anio = ent[ent.fecha.gt(referencia - pd.DateOffset(years=1))]
        with st.container(horizontal=True):
            st.metric("Entrevistas registradas", len(ent), border=True)
            st.metric("Última entrevista", fecha_larga(ent.fecha.max()), border=True,
                      help=f"{hace_cuanto(ent.fecha.max(), referencia).capitalize()}, contando hasta la fecha más reciente de los datos.")
            st.metric("En los últimos 12 meses", len(ultimo_anio), border=True, help=f"Contados hasta la fecha más reciente de los datos ({fecha_larga(referencia)}).")
        if f.tipo_alerta != "sin alerta" and ultimo_anio.empty:
            st.warning("Tiene una alerta activa y no registra entrevistas en los últimos 12 meses.")
        t = ent.sort_values("fecha", ascending=False)
        st.dataframe(pd.DataFrame({
            "Fecha": t.fecha.dt.strftime("%d/%m/%Y"), "Semestre": t.periodo,
            "Campos completados": [campos_entrevista(r) for _, r in t.iterrows()],
            "Momento": t.antes_del_inicio.map({True: "Antes de empezar a cursar", False: "Durante la carrera"})}),
            hide_index=True, width="stretch")
        st.caption("En esta muestra los textos de las entrevistas son de relleno, por lo que solo se indica qué campos se completaron. "
                   "Tampoco se sabe qué asesor hizo cada entrevista: el archivo registra siempre al asesor actual.")

# ------------------------------------------------------------------------------------------ Seguimiento
with tab_seguimiento:
    st.caption("Registrá qué hiciste con este estudiante. En esta versión pública de demostración el registro queda solo en tu sesión del navegador y se borra al cerrar la pestaña.")
    with st.form(f"form_seguimiento_{codigo}", clear_on_submit=True, border=True):
        accion = st.pills("¿Qué hiciste?", ACCIONES, format_func=lambda a: f"{ICONO_ACCION[a]} {a}", key=f"seg_accion_{codigo}")
        c1, c2 = st.columns([1, 3])
        fecha_c = c1.date_input("Fecha", value="today", max_value="today", format="DD/MM/YYYY", key=f"seg_fecha_{codigo}")
        nota = c2.text_area("Nota (opcional)", max_chars=500, height=80, key=f"seg_nota_{codigo}",
                            placeholder="Por ejemplo: acordamos revisar la inscripción del próximo semestre.")
        st.caption(":material/lock: Anotá solo lo necesario para el seguimiento académico; evitá datos de salud o de la vida personal.")
        enviado = st.form_submit_button("Guardar", icon=":material/save:", type="primary", key=f"seg_guardar_{codigo}")
    if enviado:
        if not accion:
            st.warning("Elegí qué hiciste antes de guardar.", icon=":material/touch_app:")
        else:
            registrar(codigo, f.asesor_cod, f.tipo_alerta, accion, fecha_c, nota or "")
            st.toast(f"Seguimiento guardado: {accion.lower()}.", icon=":material/check_circle:")
            st.rerun()

    if seg.empty:
        st.caption("Todavía no hay seguimiento registrado para este estudiante.")
    else:
        t = seg.sort_values(["fecha_contacto", "registrado"], ascending=False)
        st.dataframe(pd.DataFrame({
            "Fecha": t.fecha_contacto.dt.strftime("%d/%m/%Y"), "Acción": t.accion, "Nota": t.nota,
            "Alerta en ese momento": t.alerta.map(lambda a: ESTILO_ALERTA.get(a, (a,))[0]),
            "Registrado": t.registrado.dt.strftime("%d/%m/%Y %H:%M")}),
            hide_index=True, width="stretch", alt="Historial de seguimiento del estudiante",
            column_config={"Nota": st.column_config.TextColumn(width="large")})
        with st.popover("Borrar el último registro", icon=":material/delete:"):
            st.markdown("Se borra el último registro que cargaste para este estudiante. No se puede deshacer.")
            if st.button("Sí, borrarlo", type="primary", key=f"seg_borrar_{codigo}"):
                borrar_ultimo(codigo)
                st.toast("Se borró el último registro.", icon=":material/delete:")
                st.rerun()
