"""Buscador semántico de películas desde la terminal."""

import argparse

from _04_consultas.motor_qdrant import buscar_semanticamente


# Ejecuta el buscador semántico desde la terminal.
def main():

    # 1. Crear el intérprete de argumentos.
    parser = argparse.ArgumentParser(
        description="Buscador semántico de películas con Qdrant"
    )

    # 2. Definir los argumentos de entrada.
    parser.add_argument("texto", help="Descripción de la película")
    parser.add_argument("--genero", help="Género de la película")
    parser.add_argument("--desde", type=int, help="Año mínimo")
    parser.add_argument("--hasta", type=int, help="Año máximo")
    parser.add_argument("--limite", type=int, default=5)

    # 3. Obtener los argumentos introducidos por el usuario.
    args = parser.parse_args()

    # 4. Realizar la búsqueda semántica.
    try:
        resultados = buscar_semanticamente(
            texto=args.texto,
            genero=args.genero,
            desde=args.desde,
            hasta=args.hasta,
            limite=args.limite
        )

    except ValueError as exc:
        parser.error(str(exc))

    # 5. Mostrar el resumen de la búsqueda.
    print(f"\nBúsqueda: {args.texto} | {len(resultados)} resultados\n")

    # 6. Mostrar las películas encontradas.
    for puesto, resultado in enumerate(resultados, 1):

        pelicula = resultado.payload

        titulo = pelicula["titulo"]
        anio = pelicula["anio"] or "—"
        generos = ", ".join(pelicula["generos"])
        sinopsis = pelicula["sinopsis"]

        print(f"{puesto}. {titulo} ({anio})")
        print(f"   Similitud: {resultado.score:.4f}")
        print(f"   Géneros: {generos}")
        print(f"   Sinopsis: {sinopsis}\n")

    # 7. Informar si no se han encontrado películas.
    if not resultados:
        print("No se encontraron resultados con esos filtros.")

    # 8. Aclarar el significado de la puntuación de similitud.
    print("NOTA: la similitud no es una probabilidad ni un porcentaje de acierto.")


# Punto de entrada del programa.
if __name__ == "__main__":
    main()