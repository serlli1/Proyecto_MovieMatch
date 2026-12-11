"""Integra MovieLens y TMDB y prepara los archivos de carga con Python."""

import csv
import json
import re
from pathlib import Path

# Rutas de los datos originales y de los archivos procesados.
RAIZ = Path(__file__).resolve().parents[1]
FUENTES = RAIZ / "_01_datos" / "01_fuentes"
ML = FUENTES / "ml-latest-small"
EXPORTACIONES = RAIZ / "_01_datos" / "02_procesados"
# Archivos originales y campos utilizados en la integración.
CSV = {
    # Películas: movieId, title, genres.
    "MOVIES_CSV": ML / "movies.csv",

    # Correspondencia de identificadores: movieId, imdbId, tmdbId.
    "LINKS_CSV": ML / "links.csv",

    # Valoraciones: userId, movieId, rating, timestamp.
    "RATINGS_CSV": ML / "ratings.csv",

    # Metadatos de TMDB (campos utilizados): imdb_id, overview, release_date.
    "TMDB_CSV": FUENTES / "movies_metadata.csv",
}

# Traducción al español de los géneros de MovieLens.
GENEROS = {
    "Action": "Acción", "Adventure": "Aventura", "Animation": "Animación",
    "Children": "Infantil", "Children's": "Infantil", "Comedy": "Comedia",
    "Crime": "Crimen", "Documentary": "Documental", "Fantasy": "Fantasía",
    "Film-Noir": "Cine negro", "Horror": "Terror", "Mystery": "Misterio",
    "Sci-Fi": "Ciencia ficción", "Thriller": "Suspense", "War": "Bélica",
    "Western": "Wéstern",
}


# Lee un CSV y devuelve una lista de diccionarios, uno por fila.
def leer_csv(ruta):
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


# Convierte un valor a entero o devuelve None si está vacío o mal formado.
def entero(texto):
    try:
        return int(texto)
    except (ValueError, TypeError):
        return None


# Integra las películas de MovieLens con los metadatos de TMDB mediante IMDb.
def integrar_peliculas():

    # 1. Relacionar cada movieId con sus identificadores externos.
    # tmdbId se conserva como metadato; IMDb es la clave de integración.
    enlaces = {}
    for fila in leer_csv(CSV["LINKS_CSV"]):
        imdb_id = "tt" + fila["imdbId"]
        enlaces[int(fila["movieId"])] = (entero(fila["tmdbId"]), imdb_id)

    # 2. Limpiar las sinopsis y organizarlas por identificador IMDb.
    sinopsis_por_imdb = {}
    for fila in leer_csv(CSV["TMDB_CSV"]):
        imdb_id = (fila["imdb_id"] or "").strip()
        # Conservar los espacios Unicode interiores del texto de referencia.
        sinopsis = re.sub(r"[ \t\n\r\f]+", " ", fila["overview"] or "").strip()
        if not imdb_id or len(sinopsis) < 40:
            continue
        anio = entero((fila["release_date"] or "")[:4])
        sinopsis_por_imdb[imdb_id] = (sinopsis, anio)

    # 3. Recorrer las películas de MovieLens y construir el catálogo.
    catalogo = []
    for fila in leer_csv(CSV["MOVIES_CSV"]):
        movie_id = int(fila["movieId"])

        # 3.1. Separar el título y el año de estreno.
        titulo = re.sub(r" \([0-9]{4}\)$", "", fila["title"]).strip()
        estreno = re.search(r"\(([0-9]{4})\)$", fila["title"])
        anio = int(estreno.group(1)) if estreno else None

        # 3.2. Separar y traducir los géneros.
        generos = []
        if fila["genres"] and fila["genres"].strip() not in ("", "(no genres listed)"):
            for genero in fila["genres"].split("|"):
                generos.append(GENEROS.get(genero, genero))

        # 3.3. Recuperar los identificadores externos de la película.
        tmdb_id, imdb_id = enlaces[movie_id]

        # 3.4. Recuperar la sinopsis y el año mediante IMDb.
        sinopsis, anio_tmdb = sinopsis_por_imdb.get(imdb_id, (None, None))

        # 3.5. Utilizar el año de TMDB si MovieLens no proporciona uno.
        anio_final = anio if anio is not None else anio_tmdb

        # 3.6. Añadir la película integrada al catálogo.
        catalogo.append({
            "movieId": movie_id, "titulo": titulo, "anio": anio_final,
            "generos": generos, "tmdbId": tmdb_id, "imdbId": imdb_id,
            "sinopsis": sinopsis,
        })

    return catalogo


# Escribe una lista de diccionarios en un CSV con las columnas indicadas.
def escribir_csv(ruta, columnas, filas):
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(
            archivo,
            fieldnames=columnas,
            extrasaction="ignore",
            lineterminator="\n",
        )
        escritor.writeheader()
        escritor.writerows(filas)


# Genera el catálogo JSON para Qdrant y los cuatro CSV de NebulaGraph.
def exportar(catalogo, valoraciones):

    # 1. Crear la carpeta de salida y guardar el catálogo completo en JSON.
    EXPORTACIONES.mkdir(parents=True, exist_ok=True)

    # JSON permite conservar las listas de géneros y los valores nulos.
    with (EXPORTACIONES / "catalogo.json").open("w", encoding="utf-8") as archivo:
        json.dump(catalogo, archivo, ensure_ascii=False, indent=2)
        archivo.write("\n")

    # 2. Identificar los usuarios y las películas que han sido valoradas.
    usuarios = set()
    valoradas = set()
    for fila in valoraciones:
        usuarios.add(fila["userId"])
        valoradas.add(fila["movieId"])

    # 3. Seleccionar películas con sinopsis y al menos una valoración.
    peliculas = []
    permitidas = set()
    relaciones = []
    for pelicula in sorted(catalogo, key=lambda p: p["movieId"]):
        if pelicula["sinopsis"] is None or pelicula["movieId"] not in valoradas:
            continue

        peliculas.append(pelicula)
        permitidas.add(pelicula["movieId"])

        # Crear una relación por cada género de la película.
        for genero in sorted(pelicula["generos"]):
            relaciones.append({"movieId": pelicula["movieId"], "genero": genero})

    # 4. Conservar únicamente las valoraciones de las películas seleccionadas.
    filtradas = []
    for fila in sorted(valoraciones, key=lambda v: (v["userId"], v["movieId"])):
        if fila["movieId"] in permitidas:
            filtradas.append(fila)

    # 5. Definir las columnas y los registros de los cuatro CSV.
    tablas = {
        "peliculas": ("movieId titulo anio tmdbId imdbId".split(), peliculas),
        "usuarios": (["userId"], [{"userId": usuario} for usuario in sorted(usuarios)]),
        "valoraciones": ("userId movieId puntuacion timestamp".split(), filtradas),
        "peliculas_generos": (["movieId", "genero"], relaciones),
    }

    # 6. Escribir los cuatro archivos de carga de NebulaGraph.
    carpeta_nebula = EXPORTACIONES / "nebula"
    carpeta_nebula.mkdir(parents=True, exist_ok=True)
    for nombre, (columnas, filas) in tablas.items():
        escribir_csv(carpeta_nebula / f"{nombre}_nebula.csv", columnas, filas)


# Coordina el proceso completo de integración y preparación de los _01_datos.
def main():

    # 1. Comprobar que existen los cuatro CSV originales.
    for ruta in CSV.values():
        if not ruta.is_file():
            raise FileNotFoundError(f"Falta {ruta}")

    # 2. Integrar las películas de MovieLens con las sinopsis de TMDB.
    catalogo = integrar_peliculas()

    # 3. Contar las películas que tienen una sinopsis válida.
    con_sinopsis = 0
    for pelicula in catalogo:
        if pelicula["sinopsis"] is not None:
            con_sinopsis += 1

    if con_sinopsis == 0:
        raise RuntimeError("No se han obtenido películas con sinopsis.")

    # 4. Leer las valoraciones de MovieLens y convertir sus tipos de _01_datos.
    valoraciones = []
    for fila in leer_csv(CSV["RATINGS_CSV"]):
        valoraciones.append({
            "userId": int(fila["userId"]), "movieId": int(fila["movieId"]),
            "puntuacion": float(fila["rating"]), "timestamp": int(fila["timestamp"]),
        })

    # 5. Exportar los archivos de carga y mostrar los resultados.
    exportar(catalogo, valoraciones)
    print(f"ETL completado: {len(catalogo)} películas, {con_sinopsis} con sinopsis.")


if __name__ == "__main__":
    main()
