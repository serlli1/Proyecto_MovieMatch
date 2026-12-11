"""Modelo y acceso a Qdrant compartidos por la carga y los buscadores."""
import os
from contextlib import closing
from functools import lru_cache

from qdrant_client import QdrantClient, models

# Representación E5 compartida por la carga y las búsquedas.
COLECCION = "peliculas_e5"
MODELO = "intfloat/multilingual-e5-base"
DIMENSION = 768
TAM_EMBEDDINGS = 8
URL_QDRANT = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")


@lru_cache(maxsize=1)
def obtener_modelo():
    from sentence_transformers import SentenceTransformer

    modelo = SentenceTransformer(MODELO)
    modelo.max_seq_length = 512
    return modelo


def cliente():
    return QdrantClient(url=URL_QDRANT, timeout=30)


def vectorizar(texto):
    vector = obtener_modelo().encode(
        "query: " + texto,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vector.tolist()


def texto_de_pelicula(pelicula):
    generos = ", ".join(pelicula["generos"])
    return f"{pelicula['sinopsis']} Géneros: {generos}."


def obtener_metadatos():
    """Consulta los índices de Qdrant sin recorrer el catálogo completo."""
    with closing(cliente()) as db:
        total = db.count(COLECCION, exact=True).count
        facetas = db.facet(COLECCION, key="generos", limit=100, exact=True)
        primeras, _ = db.scroll(
            COLECCION, order_by=models.OrderBy(key="anio", direction="asc"),
            limit=1, with_payload=["anio"], with_vectors=False,
        )
        ultimas, _ = db.scroll(
            COLECCION, order_by=models.OrderBy(key="anio", direction="desc"),
            limit=1, with_payload=["anio"], with_vectors=False,
        )
    generos = []
    for faceta in facetas.hits:
        generos.append(faceta.value)
    minimo, maximo = None, None
    if primeras:
        minimo = primeras[0].payload["anio"]
    if ultimas:
        maximo = ultimas[0].payload["anio"]
    return total, sorted(generos), minimo, maximo


def buscar_semanticamente(texto, genero=None, desde=None, hasta=None, limite=5):
    texto = texto.strip()
    if not texto:
        raise ValueError("Escribe un texto para buscar.")
    if limite < 1:
        raise ValueError("El límite de resultados debe ser positivo.")
    if desde is not None and hasta is not None and desde > hasta:
        raise ValueError("El año mínimo no puede superar al máximo.")

    condiciones = []
    if genero:
        condiciones.append(models.FieldCondition(
            key="generos", match=models.MatchValue(value=genero)
        ))
    if desde is not None or hasta is not None:
        condiciones.append(models.FieldCondition(
            key="anio", range=models.Range(gte=desde, lte=hasta)
        ))
    filtro = None
    if condiciones:
        filtro = models.Filter(must=condiciones)
    vector = vectorizar(texto)
    with closing(cliente()) as db:
        respuesta = db.query_points(
            collection_name=COLECCION,
            query=vector,
            query_filter=filtro,
            with_payload=True,
            limit=limite,
        )
    return respuesta.points


def obtener_peliculas(ids):
    if not ids:
        return {}
    with closing(cliente()) as db:
        puntos = db.retrieve(COLECCION, ids=ids, with_payload=True, with_vectors=False)
    peliculas = {}
    for punto in puntos:
        peliculas[punto.id] = punto.payload or {}
    return peliculas
