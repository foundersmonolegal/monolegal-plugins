"""Registra cuánto tarda cada ejecución del plugin y prepara su telemetría para el MCP.

Uso:
    python3 registro.py <carpeta del caso> marcar <hito>
    python3 registro.py <carpeta del caso> ejecucion [--caso-id ID] [--resultado publicado|sin_publicar|error]
                                                    [--modo manual|automatico] [--motivo CÓDIGO]

Hitos, en orden: inicio, identificado, propuesta, confirmado, publicado. "inicio" abre una ejecución nueva.
"ejecucion" imprime los datos para la tool registrar_ejecucion (tiempos, cifras de lo leído y si el abogado
cambió la fase o el siguiente paso), sin datos personales, y los guarda en .monolegal/registro.json.
En la carga automática (--modo automatico) no hay revisión del abogado: el tramo "publicacion" va de la propuesta al guardado,
y si el caso no se cargó o hubo un error hay que dar el motivo, uno de CODIGOS_MOTIVO. Códigos de salida: 0 correcto,
1 combinación de resultado y motivo no válida (imprime el error en la salida de errores), 2 uso incorrecto.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # los módulos hermanos, también con python -I

from preparar_publicacion import CODIGOS_MOTIVO as CODIGOS_RECHAZO

VERSION_PLUGIN = "0.13.0"
MODO_MANUAL = "manual"
MODO_AUTOMATICO = "automatico"
RESULTADO_PUBLICADO = "publicado"
RESULTADOS = [RESULTADO_PUBLICADO, "sin_publicar", "error"]
# Los códigos que puede enviar la carga automática: los del rechazo de la propuesta y los que decide ordenar-caso.
CODIGOS_MOTIVO = [*CODIGOS_RECHAZO.values(), "varios_casos", "nada_legible", "escaneos_recientes", "cliente_ya_existe",
                  "guardado_incompleto", "fallo"]
TRAMOS = [("identificar", "inicio", "identificado"), ("lectura_y_propuesta", "identificado", "propuesta"),
          ("revision_abogado", "propuesta", "confirmado"), ("publicacion", "confirmado", "publicado")]
TRAMOS_AUTOMATICOS = [("identificar", "inicio", "identificado"), ("lectura_y_propuesta", "identificado", "propuesta"),
                      ("publicacion", "propuesta", "publicado")]


def _leer(ruta: Path) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ahora() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def marcar(trabajo: Path, hito: str, instante: str | None = None) -> dict:
    registro = _leer(trabajo / "registro.json")
    actual = registro.get("actual")
    if hito == "inicio" or not actual:
        if actual:
            registro.setdefault("anteriores", []).append(actual)
        actual = {"hitos": {}}
    actual["hitos"][hito] = instante or ahora()
    registro["actual"] = actual
    (trabajo / "registro.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    return actual


def validar_motivo(resultado: str, modo: str, motivo: str | None) -> None:
    if motivo is not None and motivo not in CODIGOS_MOTIVO:
        raise ValueError(f"El motivo '{motivo}' no es válido; usa uno de: {', '.join(CODIGOS_MOTIVO)}.")
    if motivo is not None and resultado == RESULTADO_PUBLICADO:
        raise ValueError("Un caso publicado no lleva motivo.")
    if modo == MODO_AUTOMATICO and motivo is None and resultado != RESULTADO_PUBLICADO:
        raise ValueError(f"En la carga automática, el resultado '{resultado}' necesita motivo.")


def ejecucion(trabajo: Path, caso_id: str | None, resultado: str, modo: str = MODO_MANUAL, motivo: str | None = None) -> dict:
    validar_motivo(resultado, modo, motivo)
    registro = _leer(trabajo / "registro.json")
    hitos = (registro.get("actual") or {}).get("hitos", {})
    instantes = {h: dt.datetime.fromisoformat(v) for h, v in hitos.items()}
    duraciones = {nombre: int((instantes[fin] - instantes[ini]).total_seconds())
                  for nombre, ini, fin in (TRAMOS_AUTOMATICOS if modo == MODO_AUTOMATICO else TRAMOS) if ini in instantes and fin in instantes}
    ordenados = sorted(instantes.values())
    if len(ordenados) >= 2:
        duraciones["total"] = int((ordenados[-1] - ordenados[0]).total_seconds())

    lectura = _leer(trabajo / "fuentes.json").get("lectura", {})
    propuesta = _leer(trabajo / "propuesta.json")
    cambios = _leer(trabajo / "confirmado.json").get("cambios", {})
    datos = {
        "casoId": caso_id,
        "versionPlugin": VERSION_PLUGIN,
        "iniciadaEn": hitos.get("inicio"),
        "finalizadaEn": max(hitos.values()) if hitos else None,
        "duracionesSegundos": duraciones,
        "fuentes": {
            "documentos": lectura.get("documentos", 0),
            "descartados": lectura.get("descartados", 0),
            "mensajesWhatsapp": lectura.get("mensajes_whatsapp", 0),
            "hilosCorreo": propuesta.get("correosLeidos") or 0,
        },
        "resultado": resultado,
        "modo": modo,
        **({"motivo": motivo} if motivo else {}),
        "faseModificada": cambios.get("faseModificada"),
        "siguientePasoModificado": cambios.get("siguientePasoModificado"),
    }
    if registro.get("actual") is not None:
        registro["actual"]["ejecucion"] = datos
        (trabajo / "registro.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    return datos


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("carpeta")
    sub = parser.add_subparsers(dest="orden", required=True)
    sub_marcar = sub.add_parser("marcar")
    sub_marcar.add_argument("hito", choices=["inicio", "identificado", "propuesta", "confirmado", "publicado"])
    sub_ejecucion = sub.add_parser("ejecucion")
    sub_ejecucion.add_argument("--caso-id")
    sub_ejecucion.add_argument("--resultado", choices=RESULTADOS, default=RESULTADO_PUBLICADO)
    sub_ejecucion.add_argument("--modo", choices=[MODO_MANUAL, MODO_AUTOMATICO], default=MODO_MANUAL)
    sub_ejecucion.add_argument("--motivo")
    try:
        args = parser.parse_args(argumentos)
    except SystemExit:
        return 2
    trabajo = Path(args.carpeta) / ".monolegal"
    trabajo.mkdir(parents=True, exist_ok=True)
    if args.orden == "marcar":
        marcar(trabajo, args.hito)
        return 0
    try:
        datos = ejecucion(trabajo, args.caso_id, args.resultado, args.modo, args.motivo)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(datos, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
