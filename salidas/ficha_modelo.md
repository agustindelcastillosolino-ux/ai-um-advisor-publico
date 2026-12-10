> **Versión de demostración.** Los estudiantes, asesores, materias y entrevistas de la plataforma son ficticios. El modelo y su desempeño, en cambio, son los del análisis real.

# Ficha del modelo de atraso (versión 6, 2026-S1)

**Para qué sirve.** Ordenar a los estudiantes que hoy van al día (semestres 1 a 6) según su riesgo de quedar atrasados un año después, para que el asesor decida a quién contactar primero. No toma decisiones ni dispara acciones automáticas.

**Qué predice.** Probabilidad de tener, dentro de dos semestres, menos del 75 % de los créditos esperados (36 por semestre desde el primer semestre con materias).

**Modelo.** Regresión logística con 4 variables: avance (ganados / esperados), créditos cursados en t, % aprobado en t, materias reprobadas. Entrenada con 2.947 situaciones (113 nuevos atrasos).

**Desempeño (validación temporal 2022-2025, 1.336 situaciones, 70 nuevos atrasos).**
- Regla: menor avance primero: ROC-AUC 0,91 (0,87-0,94); recall en el 20 % priorizado 0,86 (0,75-0,94); precisión 0,22 (0,16-0,29)
- Logística, 4 variables: ROC-AUC 0,91 (0,87-0,94); recall en el 20 % priorizado 0,83 (0,73-0,94); precisión 0,22 (0,16-0,28)
- Logística, 11 variables: ROC-AUC 0,87 (0,82-0,92); recall en el 20 % priorizado 0,74 (0,64-0,88); precisión 0,19 (0,15-0,25)
- Árboles (boosting), 11 variables: ROC-AUC 0,86 (0,82-0,91); recall en el 20 % priorizado 0,74 (0,65-0,85); precisión 0,19 (0,14-0,25)

**Límites.**
- La muestra describe sobre todo a las generaciones 2018-2022; las recientes tienen pocos estudiantes.
- El resultado depende de la definición de atraso (sección 6.6): con otras referencias el desempeño baja.
- La hoja de materias registra cerca del 82 % de los créditos; por eso el modelo no se aplica desde el semestre 7.
- La precisión entre los priorizados ronda el 20 %: la mayoría de los estudiantes con alerta no se atrasa.
- Entre quienes tienen beca la precisión es menor (sección 6.3); hay que volver a revisarlo con más datos.
- No usa sexo, beca, nacionalidad, estado administrativo ni notas de liceo.

**Otras alertas de la plataforma (reglas, sin modelo).** Atraso actual (avance menor al umbral), cierre de carrera exigente (indicador exploratorio, sección 7.1.2) y posible salida (activo sin materias en dos semestres, sección 7.1.1).

**Cuota por semestre.** Con la cuota del 20 % aplicada por separado en cada semestre, la logística encuentra 60 de 70 nuevos atrasos y la regla de menor avance 60, con 271 alertas en los cuatro años. Es la forma en que lo usaría el asesor y la que se informa como resultado principal.
