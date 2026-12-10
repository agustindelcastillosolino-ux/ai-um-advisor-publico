"""Frases para el asesor. Un mismo lugar para la ficha y para las consultas, así ambas dicen lo mismo."""
import pandas as pd


def pct(x, d=0):
    return "-" if pd.isna(x) else f"{100 * x:.{d}f} %".replace(".", ",")


def num(x, d=0):
    return "-" if pd.isna(x) else f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def plural(n, uno, varios):
    if pd.isna(n):
        return "sin dato de " + varios
    n = int(n)
    return f"{n} {uno if n == 1 else varios}"


def describir_modelo(modelo) -> str:
    d = modelo.get("descripcion_modelo", {})
    if not d:
        return "Modelo estadístico de riesgo de atraso."
    return f"Modelo de {d['tipo']} con {d['n_variables']} variables ({', '.join(v.lower() for v in d['variables_texto'])}); {d['validacion']}."


def por_que(f, params, modelo=None) -> dict:
    """Devuelve el motivo de la alerta y los factores que la explican, en lenguaje del asesor."""
    ref, umbral = params["creditos_ref"], params["umbral_atraso"]
    limite, meta = params["sem_limite_cierre"], params["meta_hoja_cierre"]
    t = f.tipo_alerta
    if t == "atraso actual":
        return {"titulo": "Está por debajo del ritmo esperado",
                "factores": [f"Lleva {pct(f.avance)} de los créditos esperados para su semestre; la alerta se activa por debajo de {pct(umbral)}.",
                             f"Acumula {num(f.cred_ganados_acum)} créditos en {plural(f.semestre, 'semestre', 'semestres')} "
                             f"(la referencia es {num(ref)} por semestre)."]
                + ([f"Acumula {plural(f.n_reprobadas_acum, 'materia reprobada', 'materias reprobadas')}."] if f.n_reprobadas_acum > 0 else []),
                "origen": "Regla: avance acumulado menor al umbral."}
    if t == "riesgo de atraso (probabilidad alta)":
        sube = [s[0].upper() + s[1:] + "." for s in str(f.factores_suben).split("; ") if s and s != "nan"]
        baja = [s[0].upper() + s[1:] + "." for s in str(f.factores_bajan).split("; ") if s and s != "nan"]
        return {"titulo": "Hoy va al día, pero tiene riesgo de atrasarse en el próximo año",
                "factores": sube, "en_contra": baja,
                "origen": describir_modelo(modelo or {})}
    if t == "cierre de carrera exigente":
        if pd.isna(f.ritmo_nec) and f.semestre >= limite:
            ritmo = f"Ya superó los {limite} semestres y le faltan unos {num(f.faltan)} créditos para la meta."
        else:
            ritmo = (f"Para terminar en el semestre {limite} necesita unos {num(f.ritmo_nec)} créditos por semestre; "
                     f"la referencia es {num(ref)}.")
        return {"titulo": "El cierre de la carrera le exige un ritmo alto",
                "factores": [ritmo, f"Está en su semestre {num(f.semestre)} y acumula {num(f.cred_ganados_acum)} créditos "
                                    f"(la meta de referencia es {num(meta)})."],
                "origen": "Indicador exploratorio de ritmo necesario (a validar con los asesores)."}
    if t.startswith("posible salida"):
        return {"titulo": "Figura activo, pero no cursó materias en los dos últimos semestres",
                "factores": [f"El último semestre con materias registradas fue {f.ultimo_semestre_con_materias}.",
                             "No está inscripto en el semestre en curso."],
                "origen": "Regla descriptiva. Puede ser una pausa, un intercambio, un estado sin actualizar o un abandono: conviene confirmarlo."}
    return {"titulo": "Sin alerta", "factores": [], "origen": ""}


def fecha_larga(f) -> str:
    return "-" if pd.isna(f) else pd.Timestamp(f).strftime("%d/%m/%Y")


def hace_cuanto(f, referencia) -> str:
    """Tiempo entre una fecha y la fecha más reciente de los datos, en palabras."""
    if pd.isna(f):
        return "sin entrevistas registradas"
    meses = max(0, round((pd.Timestamp(referencia) - pd.Timestamp(f)).days / 30.4))
    if meses < 1:
        return "hace menos de un mes"
    if meses < 12:
        return f"hace {plural(meses, 'mes', 'meses')}"
    anios, resto = divmod(meses, 12)
    return f"hace {plural(anios, 'año', 'años')}" + (f" y {plural(resto, 'mes', 'meses')}" if resto else "")


def campos_entrevista(e) -> str:
    campos = [nombre for col, nombre in [("registra_temas", "temas abordados"), ("registra_areas_fuertes", "áreas fuertes"),
                                         ("registra_areas_debiles", "áreas débiles"), ("registra_metas", "metas")] if bool(e[col])]
    return ", ".join(campos).capitalize() if campos else "Sin campos completados"


def resumen_pendientes(mat) -> pd.DataFrame:
    """Materias reprobadas que el estudiante todavía no aprobó (pendientes o que cursa ahora)."""
    p = mat[mat.situacion_materia.isin(["Reprobada, pendiente", "Reprobada, la cursa ahora"])]
    if p.empty:
        return pd.DataFrame(columns=["Materia", "Créditos", "Veces reprobada", "Último intento", "Situación", "Materia crítica"])
    rep = p[p.resultado.isin(["Reprobada", "No se presentó"])]
    r = rep.groupby("materia").agg(creditos=("creditos", "max"), veces=("resultado", "size"),
                                   no_rindio=("resultado", lambda s: int(s.eq("No se presentó").sum())),
                                   ultimo_idx=("idx", "max"), critica=("critica", "any"))
    r["ultimo"] = r.ultimo_idx.map(rep.drop_duplicates("idx").set_index("idx").periodo)
    r["situacion"] = p.groupby("materia").situacion_materia.first().map(
        {"Reprobada, pendiente": "Pendiente", "Reprobada, la cursa ahora": "La cursa ahora"})
    r = r.sort_values(["critica", "veces", "ultimo_idx"], ascending=[False, False, False]).reset_index()
    return pd.DataFrame({"Materia": r.materia, "Créditos": r.creditos,
                         "Veces reprobada": [f"{v}" + (f" ({n} sin presentarse)" if n else "") for v, n in zip(r.veces, r.no_rindio)],
                         "Último intento": r.ultimo, "Situación": r.situacion, "Materia crítica": r.critica.map({True: "Sí", False: "No"})})


AVISO = ("Herramienta de apoyo: las alertas sugieren a quién contactar primero. "
         "Ninguna alerta implica una decisión sobre el estudiante; la decisión es del asesor.")
