"""Búsquedas y consultas del catálogo de Qdrant."""

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from _03_cargas.cargar_qdrant import COLECCION, URL_QDRANT


# Vectoriza el texto introducido por el usuario mediante el modelo E5.
def vectorizar(texto):

    # 1. Cargar el modelo de embeddings.
    modelo = SentenceTransformer("intfloat/multilingual-e5-base")
    modelo.max_seq_length = 512
    print(f"Dispositivo del modelo E5: {modelo.device}", flush=True)

    # 2. Generar el embedding de la consulta.
    vector = modelo.encode(
        "query: " + texto,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    # 3. Devolver el vector como una lista de Python.
    return vector.tolist()


# Obtiene el número de películas, los géneros y los años mínimo y máximo.
def obtener_metadatos():

    # 1. Conectar con Qdrant.
    db = QdrantClient(url=URL_QDRANT, timeout=30)

    try:
        # 2. Obtener el número total de películas.
        # El método count() permite contar cuántos puntos existen en una colección.
        total = db.count(COLECCION, exact=True).count

        # 3. Obtener los géneros disponibles.
        # El método facet() permite obtener los valores distintos de un campo del payload y 
        # conocer cuántos puntos contienen cada valor.
        facetas = db.facet(
            collection_name=COLECCION,
            key="generos",
            limit=50
        )

        generos = [faceta.value for faceta in facetas.hits]

        # 4. Obtener la película más antigua.
        # El método scroll() permite recuperar puntos de una colección sin realizar 
        # una búsqueda por similitud vectorial.
        peliculas_antiguas, _ = db.scroll(
            collection_name=COLECCION,
            order_by=models.OrderBy(key="anio", direction="asc"),
            limit=1,
            with_payload=["anio"],
            with_vectors=False
        )

        # 5. Obtener la película más reciente.
        peliculas_recientes, _ = db.scroll(
            collection_name=COLECCION,
            order_by=models.OrderBy(key="anio", direction="desc"),
            limit=1,
            with_payload=["anio"],
            with_vectors=False
        )

        # 6. Extraer los años mínimo y máximo.
        anio_minimo = peliculas_antiguas[0].payload["anio"]
        anio_maximo = peliculas_recientes[0].payload["anio"]

    finally:
        # 7. Cerrar la conexión.
        db.close()

    # 8. Devolver los metadatos del catálogo.
    return total, sorted(generos), anio_minimo, anio_maximo


# Busca las películas más similares al texto introducido por el usuario.
def buscar_semanticamente(texto, genero=None, desde=None, hasta=None, limite=5):

    # 1. Comprobar los parámetros de búsqueda.
    texto = texto.strip()

    if not texto:
        raise ValueError("Escribe un texto para buscar.")

    if limite < 1:
        raise ValueError("El límite de resultados debe ser positivo.")

    if desde is not None and hasta is not None and desde > hasta:
        raise ValueError("El año mínimo no puede superar al máximo.")

    # 2. Crear las condiciones de filtrado.
    condiciones = []

    # 2.1. Filtrar por género.
    if genero:
        condiciones.append(
            models.FieldCondition(
                key="generos",
                match=models.MatchValue(value=genero)
            )
        )

    # 2.2. Filtrar por año de estreno.
    if desde is not None or hasta is not None:
        condiciones.append(
            models.FieldCondition(
                key="anio",
                range=models.Range(gte=desde, lte=hasta)
            )
        )

    # 2.3. Construir el filtro definitivo.
    filtro = None
    if condiciones:
        filtro = models.Filter(must=condiciones)

    # 3. Vectorizar el texto de búsqueda.
    vector = vectorizar(texto)

    # 4. Conectar con Qdrant.
    db = QdrantClient(url=URL_QDRANT, timeout=30)

    try:
        # 5. Buscar las películas más similares al vector de consulta.
        # El método query_points() realiza la búsqueda vectorial.
        respuesta = db.query_points(
            collection_name=COLECCION,
            query=vector,
            query_filter=filtro,
            with_payload=True,
            limit=limite
        )

    finally:
        # 6. Cerrar la conexión.
        db.close()

    # 7. Devolver las películas encontradas.
    return respuesta.points


# Recupera los datos de las películas a partir de sus identificadores.
def obtener_peliculas(ids):

    # 1. Comprobar si existen identificadores que consultar.
    if not ids:
        return {}

    # 2. Conectar con Qdrant.
    db = QdrantClient(url=URL_QDRANT, timeout=30)

    try:
        # 3. Recuperar las películas mediante sus identificadores.
        # El método retrieve() recupera puntos por sus identificadores.
        puntos_recuperados = db.retrieve(
            collection_name=COLECCION,
            ids=ids,
            with_payload=True,
            with_vectors=False
        )

    finally:
        # 4. Cerrar la conexión.
        db.close()

    # 5. Crear un diccionario con los datos de cada película.
    peliculas = {}

    for punto in puntos_recuperados:
        peliculas[punto.id] = punto.payload or {} # Si el punto no tiene payload, almacenamos un diccionario vacío.

    # 6. Devolver las películas recuperadas.
    return peliculas