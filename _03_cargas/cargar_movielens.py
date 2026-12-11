"""Carga por lotes el catálogo integrado en Qdrant, conservando movieId."""
import sys
import json
from contextlib import closing
from pathlib import Path

from qdrant_client import models

from _04_consultas.motor import (
    COLECCION, DIMENSION, TAM_EMBEDDINGS, cliente, obtener_modelo,
    texto_de_pelicula,
)

RUTA_CATALOGO = Path(__file__).resolve().parents[1] / "_01_datos" / "02_procesados" / "catalogo.json"
TAM_LOTE = 64


def preparar_coleccion(db):
    indices = {
        "generos": models.PayloadSchemaType.KEYWORD,
        "anio": models.PayloadSchemaType.INTEGER,
    }
    esquema = {}
    if db.collection_exists(COLECCION):
        info = db.get_collection(COLECCION)
        config = info.config.params.vectors
        if (
            not isinstance(config, models.VectorParams)
            or config.size != DIMENSION
            or config.distance != models.Distance.COSINE
        ):
            raise RuntimeError(
                f"La colección '{COLECCION}' requiere vectores de {DIMENSION} "
                "dimensiones y distancia coseno. No se ha modificado."
            )
        esquema = info.payload_schema or {}
        for campo, tipo in indices.items():
            if campo in esquema and esquema[campo].data_type != tipo:
                raise RuntimeError(f"El índice '{campo}' debe ser de tipo {tipo.value}.")
    else:
        db.create_collection(
            collection_name=COLECCION,
            vectors_config=models.VectorParams(
                size=DIMENSION, distance=models.Distance.COSINE
            ),
        )

    for campo, tipo in indices.items():
        if campo not in esquema:
            db.create_payload_index(
                collection_name=COLECCION,
                field_name=campo,
                field_schema=tipo,
                wait=True,
            )


def cargar_lotes(peliculas, db, modelo):
    cargadas = 0
    for inicio in range(0, len(peliculas), TAM_LOTE):
        lote = peliculas[inicio:inicio + TAM_LOTE]
        textos = []
        for pelicula in lote:
            textos.append("passage: " + texto_de_pelicula(pelicula))

        vectores = modelo.encode(
            textos, batch_size=TAM_EMBEDDINGS,
            normalize_embeddings=True, show_progress_bar=False,
        )
        puntos = []
        for pelicula, vector in zip(lote, vectores):
            puntos.append(models.PointStruct(
                id=pelicula["movieId"], vector=vector.tolist(), payload=pelicula,
            ))
        db.upsert(collection_name=COLECCION, points=puntos, wait=True)
        cargadas += len(lote)
        print(f"Películas cargadas: {cargadas}", flush=True)
    return cargadas


def main():
    if not RUTA_CATALOGO.is_file():
        raise FileNotFoundError(
            f"No existe {RUTA_CATALOGO}. Ejecuta primero python -m _02_integracion.preparar_datos."
        )
    with RUTA_CATALOGO.open(encoding="utf-8") as archivo:
        catalogo = json.load(archivo)
    peliculas = []
    for pelicula in catalogo:
        if pelicula["sinopsis"] is not None:
            peliculas.append(pelicula)
    print("Cargando el modelo E5-base...", flush=True)
    modelo = obtener_modelo()
    with closing(cliente()) as db:
        preparar_coleccion(db)
        cargadas = cargar_lotes(peliculas, db, modelo)
        total = db.count(COLECCION, exact=True).count
        if total != cargadas:
            raise RuntimeError(f"Se cargaron {cargadas} películas, pero Qdrant contiene {total} puntos.")
    print(f"Carga completada: {total} películas en '{COLECCION}'.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
