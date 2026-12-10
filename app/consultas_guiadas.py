"""Consultas guiadas sobre un estudiante: reconocen la pregunta por palabras clave y responden con plantillas armadas con
los datos de la plataforma. No es un modelo de lenguaje y no envía información a servicios externos (acuerdo de
confidencialidad).

Las usan la pantalla de consultas de la plataforma (app/vistas/consultas.py) y la API
(POST /api/v1/estudiantes/{código}/consulta), así las dos responden exactamente lo mismo.
"""
import unicodedata

import pandas as pd

from textos import campos_entrevista, fecha_larga, hace_cuanto, num, pct, plural, por_que, resumen_pendientes

SUGERENCIAS = ["¿Por qué aparece esta alerta?", "¿Qué materias tiene pendientes?", "¿Qué cursa ahora?",
               "¿Cuándo fue la última entrevista?"]
TEMAS = ("la alerta, el avance en créditos, las materias reprobadas o pendientes, lo que cursa ahora, el promedio, "
         "las entrevistas y la trayectoria por semestre")


# Temas que se reconocen, en orden de prioridad, con las palabras clave (sin tildes ni mayúsculas) que los activan.
# La versión del portal sin servidor (demo/armar_portal_offline.py) usa esta misma lista.
TEMAS_CLAVE = [
    ("alerta", ["por que", "alerta", "riesgo", "prioridad"]),
    ("avance", ["avance", "credito", "atrasad", "ritmo"]),
    ("en_curso", ["cursa ahora", "cursando", "inscript", "este semestre", "en curso"]),
    ("reprobadas", ["reprob", "perdio", "no se present", "examen", "pendiente", "debe", "critica", "recurs"]),
    ("promedio", ["promedio", "nota"]),
    ("entrevistas", ["entrevista", "asesor", "contact", "reunion"]),
    ("trayectoria", ["trayectoria", "semestre", "historia", "ultimo"]),
]


def normalizar(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def tema_de(pregunta: str) -> str | None:
    """Primer tema cuya palabra clave aparece en la pregunta (None si no corresponde a ninguno)."""
    q = normalizar(pregunta)
    return next((tema for tema, claves in TEMAS_CLAVE if any(k in q for k in claves)), None)


def responder(pregunta: str, f, h: pd.DataFrame, mat: pd.DataFrame, ent: pd.DataFrame, params: dict, modelo: dict,
              referencia) -> tuple[str, list[str]]:
    """Devuelve la respuesta (Markdown simple: **negrita**, _cursiva_ y listas con "- ") y los datos usados.

    f: fila del estudiante (estudiantes_hoy.csv); h: su panel por semestre; mat: sus materias; ent: sus entrevistas;
    referencia: fecha más reciente de los datos (para decir "hace cuánto")."""
    tema = tema_de(pregunta)
    if tema == "alerta":
        if f.tipo_alerta == "sin alerta":
            return "No tiene alertas activas: va al día y no tiene señales de riesgo en los indicadores disponibles.", ["tipo de alerta"]
        e = por_que(f, params, modelo)
        txt = f"**{e['titulo']}.**\n\n" + "\n".join(f"- {s}" for s in e["factores"])
        if e.get("en_contra"):
            txt += "\n\nA su favor:\n" + "\n".join(f"- {s}" for s in e["en_contra"])
        return txt + f"\n\n_{e['origen']}_", ["tipo de alerta", "indicadores al último semestre cerrado"]
    if tema == "avance":
        txt = (f"Lleva {num(f.cred_ganados_acum)} créditos ganados en {plural(f.semestre, 'semestre', 'semestres')}, "
               f"lo que equivale a {pct(f.avance)} de lo esperado con {num(params['creditos_ref'])} créditos por semestre.")
        if pd.notna(f.ritmo_nec):
            txt += f" Para terminar en el semestre {params['sem_limite_cierre']} necesitaría unos {num(f.ritmo_nec)} créditos por semestre."
        return txt, ["créditos ganados acumulados", "semestres desde el inicio"]
    if tema == "en_curso":
        ahora = mat[mat.resultado.eq("En curso")]
        if ahora.empty:
            return (f"No tiene materias registradas en {params.get('periodo_en_curso', 'el semestre en curso')}. "
                    f"El último semestre con materias fue {f.ultimo_semestre_con_materias}."), ["materias del semestre en curso"]
        rec = ahora[ahora.intento.gt(1)]
        txt = (f"En {params.get('periodo_en_curso', 'el semestre en curso')} cursa {plural(len(ahora), 'materia', 'materias')} "
               f"({num(ahora.creditos.sum())} créditos).")
        if len(rec):
            txt += " Ya había cursado antes: " + ", ".join(f"{r.materia} (intento n.º {int(r.intento)})" for r in rec.itertuples()) + "."
        return txt, ["materias del semestre en curso"]
    if tema == "reprobadas":
        rep = h[h.n_reprobadas.gt(0)]
        txt = (f"Acumula {plural(f.n_reprobadas_acum, 'materia reprobada', 'materias reprobadas')}, "
               f"de las cuales {num(f.n_no_se_presento_acum)} por no presentarse al examen.")
        if not rep.empty:
            txt += " Semestres con reprobaciones: " + ", ".join(f"{r.periodo} ({num(r.n_reprobadas)})" for r in rep.itertuples()) + "."
        pend = resumen_pendientes(mat)
        if len(mat) and pend.empty:
            txt += "\n\nNo le queda ninguna materia reprobada sin aprobar."
        elif len(pend):
            txt += f"\n\nTodavía no aprobó {plural(len(pend), 'materia', 'materias')}:\n" + "\n".join(
                f"- Materia {r['Materia']} ({num(r['Créditos'], 1)} créditos): veces reprobada: {r['Veces reprobada']}; "
                f"último intento en {r['Último intento']}; "
                f"{'la cursa ahora' if r['Situación'] == 'La cursa ahora' else 'pendiente'}"
                + (", materia crítica" if r['Materia crítica'] == "Sí" else "")
                for r in pend.to_dict("records"))
        return txt, ["materias reprobadas por semestre", "detalle por materia"]
    if tema == "promedio":
        return (f"Su promedio acumulado es {num(f.prom_acum, 1)} (escala 0-12, ponderado por créditos, sin exámenes no rendidos).",
                ["promedio acumulado"])
    if tema == "entrevistas":
        if ent.empty:
            return "No tiene entrevistas registradas.", ["historial de entrevistas"]
        ult = ent.sort_values("fecha").iloc[-1]
        ult_anio = int(ent.fecha.gt(pd.Timestamp(referencia) - pd.DateOffset(years=1)).sum())
        txt = (f"Tiene {plural(len(ent), 'entrevista registrada', 'entrevistas registradas')}. La última fue el {fecha_larga(ult.fecha)} "
               f"({hace_cuanto(ult.fecha, referencia)}); campos completados: {campos_entrevista(ult).lower()}. "
               f"En los últimos 12 meses tuvo {plural(ult_anio, 'entrevista', 'entrevistas')}.")
        return txt + " Los textos de las entrevistas no están disponibles en esta muestra.", ["historial de entrevistas"]
    if tema == "trayectoria":
        u = h.tail(4)
        lineas = [f"- {r.periodo}: cursó {num(r.cred_intentados)} créditos y ganó {num(r.cred_ganados)}"
                  + (f", con {plural(r.n_reprobadas, 'reprobada', 'reprobadas')}" if r.n_reprobadas else "") for r in u.itertuples()]
        return (f"Últimos semestres (último con materias: {f.ultimo_semestre_con_materias}):\n" + "\n".join(lineas)), ["materias por semestre"]
    return f"No tengo ese dato. Puedo responder sobre {TEMAS}.", []
