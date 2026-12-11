"""Ejercicios de lectura del catálogo integrado y las fuentes originales."""
import json
from collections import Counter, defaultdict

from _02_integracion.preparar_datos import CSV, EXPORTACIONES, entero, leer_csv


def main():
    with (EXPORTACIONES / "catalogo.json").open(encoding="utf-8") as archivo:
        catalogo = json.load(archivo)

    # 1. Cobertura de sinopsis en el catálogo maestro.
    con_sinopsis = 0
    for pelicula in catalogo:
        if pelicula["sinopsis"] is not None:
            con_sinopsis += 1
    print("Películas:", len(catalogo), "Con sinopsis:", con_sinopsis)
    print("Cobertura:", round(100 * con_sinopsis / len(catalogo), 2), "%")

    # 2. Primeras veinte películas sin sinopsis y sus identificadores externos.
    mostradas = 0
    for pelicula in sorted(catalogo, key=lambda p: p["movieId"]):
        if pelicula["sinopsis"] is None:
            print(pelicula["movieId"], pelicula["titulo"], pelicula["anio"],
                  pelicula["tmdbId"], pelicula["imdbId"])
            mostradas += 1
            if mostradas == 20:
                break

    # 3. Identificadores TMDB repetidos en la fuente.
    repeticiones = Counter()
    for fila in leer_csv(CSV["TMDB_CSV"]):
        identificador = entero(fila["id"])
        if identificador is not None:
            repeticiones[identificador] += 1
    for identificador, cantidad in sorted(repeticiones.items(), key=lambda par: (-par[1], par[0])):
        if cantidad > 1:
            print("TMDB repetido:", identificador, cantidad)

    # 4. Valoraciones sin película correspondiente en el catálogo.
    peliculas = {}
    for pelicula in catalogo:
        peliculas[pelicula["movieId"]] = pelicula
    sin_pelicula = 0
    notas = defaultdict(list)
    for fila in leer_csv(CSV["RATINGS_CSV"]):
        movie_id = int(fila["movieId"])
        if movie_id not in peliculas:
            sin_pelicula += 1
        else:
            notas[movie_id].append(float(fila["rating"]))
    print("Valoraciones sin película:", sin_pelicula)

    # 5. Cinco películas con mejor nota media y al menos treinta valoraciones.
    candidatas = []
    for movie_id, puntuaciones in notas.items():
        if len(puntuaciones) >= 30:
            media = round(sum(puntuaciones) / len(puntuaciones), 2)
            candidatas.append((movie_id, peliculas[movie_id]["titulo"], len(puntuaciones), media))
    candidatas.sort(key=lambda p: (-p[3], -p[2]))
    for pelicula in candidatas[:5]:
        print("Mejor valorada:", pelicula)


if __name__ == "__main__":
    main()
