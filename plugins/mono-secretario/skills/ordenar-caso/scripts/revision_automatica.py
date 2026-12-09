"""Busca los cambios de todos los casos del abogado en una sola pasada, para poner al día a los clientes cada mañana.

Uso:
    python3 revision_automatica.py carpetas <listado.json> --desde <fecha ISO>
    python3 revision_automatica.py por-caso <listado.json> <ids.json> <encargos.json>

listado.json: el de la carpeta raíz de casos, con una subcarpeta por caso: lista (o {"archivos": [...]}) de
{"ruta": relativa a la raíz, "modificado": fecha ISO, "creado": fecha ISO si viene, "bytes": tamaño, opcional}.
Se hace una sola vez y sin abrir archivos. Una carpeta es de un caso si tiene .monolegal/caso.json; cada archivo
se asigna a la carpeta de caso más cercana.

carpetas: los archivos con cambios son los de fecha efectiva posterior a --desde (la mayor entre modificado y creado:
en Windows una copia conserva la fecha de modificación original). Imprime {"desde", "carpetas": [...], "sinCaso": [...]}:
las carpetas de caso con cambios y los archivos nuevos que no están en ninguna.
ids.json: {"<carpeta>": "<casoId>"}, con el Id que figura en el caso.json de cada carpeta con cambios.
encargos.json: lo que devolvió obtener_encargos (buscarCambiosDesde, casosARevisar...).

por-caso: cruza las carpetas con los casos a revisar y, para cada caso sin duda abierta, se queda con los archivos
posteriores a su propio revisarDesde, repartidos en tandas como seleccionar_fuentes.py (las rutas son relativas a la
carpeta del caso). Imprime:
- casos: {"casoId", "carpeta", "revisarDesde", "tandas"} de los casos con archivos nuevos, como mucho 20;
- pendientes: los casos con archivos nuevos que no caben en esta ejecución; no se registran, salen mañana;
- sinCambios: los casos a revisar sin archivos nuevos (hay que registrar su revisión);
- noGuardados: carpetas con un Id que no está entre los casos a revisar.
Los casos con duda abierta no aparecen en ninguna lista.

Nunca cuentan como cambio: .monolegal/, los archivos ~$*, los descartes de seleccionar_fuentes.py (sistema, formatos que
no se leen, tamaño, jurisprudencia) y los nombres que no se comparten con el cliente (references/patrones.json).

Códigos de salida: 0 correcto, 5 carpetas sin ningún cambio, 1 un documento o una fecha no es válido (imprime
{"error": ...}), 2 uso incorrecto.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))  # los módulos hermanos, también con python -I

from identificar_caso import Reglas, cargar_patrones, normalizar
from seleccionar_fuentes import archivos_del_listado, elegir, fecha_local, motivo_descarte, ruta_relativa

SIN_CAMBIOS = 5             # carpetas: ningún archivo posterior a --desde que se pueda compartir
MAX_CASOS = 20              # casos con cambios por ejecución; el resto sale al día siguiente
TAMANO_TANDA = 15
CARPETA_DEL_CASO = (".monolegal", "caso.json")


class _Filtro:
    """Qué archivos cuentan como cambio: los posteriores a una fecha que se pueden leer y compartir."""

    def __init__(self) -> None:
        patrones = cargar_patrones()
        self._reglas = Reglas(patrones)
        self._no_compartibles = [re.compile(p, re.IGNORECASE) for p in patrones["nombresNoCompartibles"]]

    def cambios(self, entradas: list[dict], desde: dt.datetime) -> list[dict]:
        return [e for e in entradas if _fecha_efectiva(e) > desde and self._se_comparte(e)]

    def _se_comparte(self, entrada: dict) -> bool:
        ruta = PurePosixPath(entrada["ruta"])
        if motivo_descarte(ruta, int(entrada.get("bytes") or 0), self._reglas):
            return False
        nombre = normalizar(ruta.stem)
        return not any(patron.search(nombre) for patron in self._no_compartibles)


def _fecha_efectiva(entrada: dict) -> dt.datetime:
    return max(fecha_local(entrada.get("modificado")), fecha_local(entrada.get("creado")))


def _fecha_valida(valor, nombre: str) -> dt.datetime:
    fecha = fecha_local(valor)
    if fecha == dt.datetime.min:
        raise ValueError(f"{nombre} no es una fecha válida: {valor!r}")
    return fecha


def _agrupar(archivos: list[dict]) -> tuple[dict[str, list[dict]], list[dict]]:
    """(archivos por carpeta de caso, con la ruta relativa a esa carpeta; archivos que no están en ninguna)."""
    entradas = [{**e, "ruta": ruta_relativa(e["ruta"])} for e in archivos]
    carpetas_de_caso = {
        "/".join(partes[:-2]) for partes in (PurePosixPath(e["ruta"]).parts for e in entradas)
        if len(partes) > 2 and partes[-2:] == CARPETA_DEL_CASO}

    por_carpeta: dict[str, list[dict]] = {carpeta: [] for carpeta in carpetas_de_caso}
    sueltos = []
    for entrada in entradas:
        partes = PurePosixPath(entrada["ruta"]).parts
        carpeta = next(("/".join(partes[:i]) for i in range(len(partes) - 1, 0, -1) if "/".join(partes[:i]) in carpetas_de_caso), None)
        if carpeta is None:
            sueltos.append(entrada)
        else:
            por_carpeta[carpeta].append({**entrada, "ruta": "/".join(partes[len(carpeta.split("/")):])})
    return por_carpeta, sueltos


def carpetas(listado: list | dict, desde: str) -> dict:
    limite = _fecha_valida(desde, "--desde")
    filtro = _Filtro()
    por_carpeta, sueltos = _agrupar(archivos_del_listado(listado))
    return {"desde": desde,
            "carpetas": sorted(carpeta for carpeta, entradas in por_carpeta.items() if filtro.cambios(entradas, limite)),
            "sinCaso": [e["ruta"] for e in filtro.cambios(sueltos, limite)]}


def _valor(documento: dict, clave: str):
    """El valor de una clave sin distinguir mayúsculas: el encargo llega como lo devolvió el MCP, en camelCase o PascalCase."""
    return next((valor for k, valor in documento.items() if k.lower() == clave.lower()), None)


def _casos_a_revisar(encargos) -> list[dict]:
    lista = _valor(encargos, "casosARevisar") if isinstance(encargos, dict) else None
    if not isinstance(lista, list):
        raise ValueError("encargos.json no tiene la forma esperada: hace falta la lista casosARevisar de obtener_encargos.")
    casos = []
    for i, caso in enumerate(lista):
        caso_id = _valor(caso, "casoId") if isinstance(caso, dict) else None
        revisar_desde = _valor(caso, "revisarDesde") if isinstance(caso, dict) else None
        if not (isinstance(caso_id, str) and caso_id.strip()):
            raise ValueError(f"casosARevisar[{i}] necesita casoId.")
        casos.append({"casoId": caso_id, "revisarDesde": revisar_desde, "tieneDuda": bool(_valor(caso, "tieneDuda")),
                      "desde": _fecha_valida(revisar_desde, f"casosARevisar[{i}].revisarDesde")})
    return casos


def _ids_por_carpeta(ids) -> dict[str, str]:
    if not isinstance(ids, dict) or not all(isinstance(k, str) and k and isinstance(v, str) and v.strip() for k, v in ids.items()):
        raise ValueError('ids.json no tiene la forma esperada: {"<carpeta>": "<casoId>"}, con el Id de cada carpeta.')
    return {ruta_relativa(carpeta).rstrip("/"): caso_id for carpeta, caso_id in ids.items()}


def por_caso(listado: list | dict, ids: dict, encargos: dict, hoy: dt.date | None = None) -> dict:
    carpeta_de = {caso_id: carpeta for carpeta, caso_id in _ids_por_carpeta(ids).items()}
    a_revisar = _casos_a_revisar(encargos)
    por_carpeta, _ = _agrupar(archivos_del_listado(listado))
    filtro = _Filtro()

    con_cambios, sin_cambios = [], []
    for caso in a_revisar:
        if caso["tieneDuda"]:
            continue
        carpeta = carpeta_de.get(caso["casoId"])
        nuevos = filtro.cambios(por_carpeta.get(carpeta, []), caso["desde"])
        tandas = elegir(nuevos, TAMANO_TANDA, hoy=hoy)["tandas"]
        if tandas:
            con_cambios.append({"casoId": caso["casoId"], "carpeta": carpeta, "revisarDesde": caso["revisarDesde"], "tandas": tandas})
        else:
            sin_cambios.append(caso["casoId"])

    conocidos = {caso["casoId"] for caso in a_revisar}
    return {"casos": con_cambios[:MAX_CASOS],
            "pendientes": [caso["casoId"] for caso in con_cambios[MAX_CASOS:]],
            "sinCambios": sin_cambios,
            "noGuardados": sorted(carpeta for caso_id, carpeta in carpeta_de.items() if caso_id not in conocidos)}


def _leer_json(ruta: str, nombre: str):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"No se pudo leer {nombre}: {error.strerror or error}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"{nombre} no es un JSON válido: {error}") from error


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ordenes = parser.add_subparsers(dest="orden", required=True)
    orden_carpetas = ordenes.add_parser("carpetas")
    orden_carpetas.add_argument("listado")
    orden_carpetas.add_argument("--desde", required=True)
    orden_por_caso = ordenes.add_parser("por-caso")
    orden_por_caso.add_argument("listado")
    orden_por_caso.add_argument("ids")
    orden_por_caso.add_argument("encargos")
    try:
        args = parser.parse_args(argumentos)
    except SystemExit:
        return 2

    try:
        listado = _leer_json(args.listado, "El listado")
        if args.orden == "carpetas":
            resultado = carpetas(listado, args.desde)
        else:
            resultado = por_caso(listado, _leer_json(args.ids, "ids.json"), _leer_json(args.encargos, "encargos.json"))
    except ValueError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return SIN_CAMBIOS if args.orden == "carpetas" and not resultado["carpetas"] else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
