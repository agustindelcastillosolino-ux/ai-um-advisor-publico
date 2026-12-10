"""Códigos cortos para mostrar en pantalla (E-xxxxx, A-xxxxx) en lugar de los identificadores.

Los usan la plataforma (app/datos.py) y la API (api/almacen.py), así los dos muestran el mismo código.

- Sin clave (prototipo y demo): primeros 5 caracteres del SHA-1 del identificador. Es estable, pero quien tenga la lista
  de identificadores podría recalcular los códigos.
- Con clave (producción): si se define la variable de entorno AI_UM_CLAVE_CODIGOS, el código sale de un HMAC-SHA256 con
  esa clave y tiene 8 caracteres. Sin la clave no se puede pasar de un identificador a su código. Al activarla cambian
  todos los códigos, así que el registro de seguimiento hay que migrarlo una vez (ver api/GUIA_INTEGRACION_UM.md).
"""
import hashlib
import hmac
import os

import pandas as pd


def codigo(texto, prefijo: str) -> str:
    if pd.isna(texto):
        return "Sin asignar"
    clave = os.environ.get("AI_UM_CLAVE_CODIGOS", "")
    if clave:
        resumen = hmac.new(clave.encode(), str(texto).encode(), hashlib.sha256).hexdigest()[:8]
    else:
        resumen = hashlib.sha1(str(texto).encode()).hexdigest()[:5]
    return f"{prefijo}-{resumen.upper()}"
