"""Búsquedas y consultas del catálogo de Qdrant."""

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from _03_cargas.cargar_qdrant import COLECCION, URL_QDRANT


# Vectoriza una consulta con el modelo E5.
def vectorizar(texto):
    modelo = SentenceTransformer("intfloat/multilingual-e5-base")
    modelo.max_seq_length = 512
    vector = modelo.encode(
        "query: " + texto,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vector.tolist()


def obtener_metadatos():
    """Consulta los índices de Qdrant sin recorrer el catálogo completo."""
    db = QdrantClient(url=URL_QDRANT, timeout=30)
    try:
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
    finally:
        db.close()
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
    db = QdrantClient(url=URL_QDRANT, timeout=30)
    try:
        respuesta = db.query_points(
            collection_name=COLECCION,
            query=vector,
            query_filter=filtro,
            with_payload=True,
            limit=limite,
        )
    finally:
        db.close()
    return respuesta.points


def obtener_peliculas(ids):
    if not ids:
        return {}
    db = QdrantClient(url=URL_QDRANT, timeout=30)
    try:
        puntos = db.retrieve(COLECCION, ids=ids, with_payload=True, with_vectors=False)
    finally:
        db.close()
    peliculas = {}
    for punto in puntos:
        peliculas[punto.id] = punto.payload or {}
    return peliculas
