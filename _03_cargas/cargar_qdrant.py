"""Carga por lotes el catálogo integrado en Qdrant, conservando movieId."""

import os
import sys
import json
from pathlib import Path

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

# Configuración de Qdrant y del procesamiento de embeddings.
COLECCION = "peliculas_e5"
DIMENSION = 768
TAM_EMBEDDINGS = 8
URL_QDRANT = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")

# Ruta del catálogo integrado generado durante el ETL.
RUTA_CATALOGO = Path(__file__).resolve().parents[1] / "_01_datos" / "02_procesados" / "catalogo_qdrant.json"

# Número de películas procesadas e insertadas en cada lote.
TAM_LOTE = 64


# Construye el texto de una película a partir de su sinopsis y géneros.
def texto_de_pelicula(pelicula):
    generos = ", ".join(pelicula["generos"])
    return f"{pelicula['sinopsis']} Géneros: {generos}."


# Crea desde cero la colección de Qdrant y sus índices.
def preparar_coleccion(db):

    # 1. Eliminar la colección si ya existe.
    if db.collection_exists(COLECCION):
        db.delete_collection(COLECCION)

    # 2. Crear la colección.
    db.create_collection(
        collection_name=COLECCION,
        vectors_config=models.VectorParams(
            size=DIMENSION,
            distance=models.Distance.COSINE,
        ),
    )

    # 3. Crear los índices de género y año.
    db.create_payload_index(
        collection_name=COLECCION,
        field_name="generos",
        field_schema=models.PayloadSchemaType.KEYWORD,
        wait=True,
    )

    db.create_payload_index(
        collection_name=COLECCION,
        field_name="anio",
        field_schema=models.PayloadSchemaType.INTEGER,
        wait=True,
    )


# Genera los embeddings de las películas y los inserta por lotes en Qdrant.
def cargar_lotes(peliculas, db, modelo):

    # Contador de películas cargadas.
    cargadas = 0

    # 1. Dividir las películas en lotes de tamaño TAM_LOTE.
    for inicio in range(0, len(peliculas), TAM_LOTE):
        lote = peliculas[inicio:inicio + TAM_LOTE]

        # 2. Construir los textos que representan a las películas del lote.
        textos = []
        for pelicula in lote:
            # E5 utiliza el prefijo "passage:" para los documentos indexados.
            textos.append("passage: " + texto_de_pelicula(pelicula))

        # 3. Generar los embeddings normalizados mediante el modelo E5.
        vectores = modelo.encode(
            textos, batch_size=TAM_EMBEDDINGS,
            normalize_embeddings=True, show_progress_bar=False,
        )

        # 4. Construir los puntos que se almacenarán en Qdrant.
        puntos = []
        for pelicula, vector in zip(lote, vectores):

            # Cada punto contiene el identificador, el vector y los metadatos.
            puntos.append(models.PointStruct(
                id=pelicula["movieId"], vector=vector.tolist(), payload=pelicula,
            ))

        # 5. Insertar o actualizar los puntos del lote en la colección.
        db.upsert(collection_name=COLECCION, points=puntos, wait=True)

        # 6. Actualizar el contador y mostrar el progreso de la carga.
        cargadas += len(lote)
        print(f"Películas cargadas: {cargadas}", flush=True)

    return cargadas


# Coordina el proceso completo de carga del catálogo en Qdrant.
def main():

    # 1. Comprobar que existe el catálogo generado durante el ETL.
    if not RUTA_CATALOGO.is_file():
        raise FileNotFoundError(
            f"No existe {RUTA_CATALOGO}. Ejecuta primero python -m _02_integracion.preparar_datos."
        )

    # 2. Leer el catálogo integrado desde el archivo JSON.
    with RUTA_CATALOGO.open(encoding="utf-8") as archivo:
        catalogo = json.load(archivo)

    # 3. Seleccionar únicamente las películas que tienen sinopsis.
    peliculas = []
    for pelicula in catalogo:
        if pelicula["sinopsis"] is not None:
            peliculas.append(pelicula)

    # 4. Cargar el modelo E5-base utilizado para generar los embeddings.
    print("Cargando el modelo E5-base...", flush=True)
    modelo = SentenceTransformer("intfloat/multilingual-e5-base")
    modelo.max_seq_length = 512
    print(f"Dispositivo del modelo E5: {modelo.device}", flush=True)

    # 5. Establecer la conexión con Qdrant y garantizar su cierre con finally.
    db = QdrantClient(url=URL_QDRANT, timeout=30)
    try:
        # 5.1. Preparar la colección y sus índices.
        preparar_coleccion(db)

        # 5.2. Generar los embeddings y cargar las películas por lotes.
        cargadas = cargar_lotes(peliculas, db, modelo)

        # 5.3. Comprobar el número total de puntos almacenados en Qdrant.
        total = db.count(COLECCION, exact=True).count
        if total != cargadas:
            raise RuntimeError(f"Se cargaron {cargadas} películas, pero Qdrant contiene {total} puntos.")
        
    finally:
        # 5.4. Cerrar el cliente de Qdrant.
        db.close()

    # 6. Mostrar el resultado final de la carga.
    print(f"Carga completada: {total} películas en '{COLECCION}'.", flush=True)


# Ejecutar el proceso de carga y gestionar los posibles errores.
if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)