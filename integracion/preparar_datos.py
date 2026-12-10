"""Integra MovieLens y TMDB en DuckDB y exporta los CSV de NebulaGraph."""

import argparse
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
FUENTES = DATOS / "fuentes"
ML = FUENTES / "ml-latest-small"
RUTA_DUCKDB = DATOS / "moviematch.duckdb"
EXPORTACIONES = DATOS / "procesados"
RUTA_SQL = RAIZ / "integracion" / "preparar_catalogo.sql"

CSV = {
    "MOVIES_CSV": ML / "movies.csv",
    "LINKS_CSV": ML / "links.csv",
    "RATINGS_CSV": ML / "ratings.csv",
    "TMDB_CSV": FUENTES / "movies_metadata.csv",
}


def ruta_sql(ruta):
    """Convierte una ruta en un literal SQL, escapando los apóstrofos."""
    return "'" + ruta.resolve().as_posix().replace("'", "''") + "'"


def ejecutar_sql(con):
    sql = RUTA_SQL.read_text(encoding="utf-8")
    for token, ruta in CSV.items():
        sql = sql.replace("{{" + token + "}}", ruta_sql(ruta))

    con.execute("BEGIN TRANSACTION")
    try:
        con.execute(sql)
        total = con.execute("SELECT count(*) FROM peliculas_qdrant").fetchone()[0]
        if total == 0:
            raise RuntimeError("No se han obtenido películas con sinopsis.")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def exportar(con):
    # NebulaGraph solo recibe películas con sinopsis y alguna valoración.
    con.execute("""
        CREATE OR REPLACE TEMP VIEW peliculas_nebula AS
        SELECT p.* FROM peliculas_qdrant p
        WHERE EXISTS (SELECT 1 FROM valoraciones v WHERE v.movieId = p.movieId)
    """)
    EXPORTACIONES.mkdir(parents=True, exist_ok=True)
    consultas = {
        "peliculas_nebula.csv": """
            SELECT movieId, titulo, anio, tmdbId, imdbId
            FROM peliculas_nebula ORDER BY movieId
        """,
        "usuarios_nebula.csv": "SELECT userId FROM usuarios ORDER BY userId",
        "valoraciones_nebula.csv": """
            SELECT userId, movieId, puntuacion, timestamp
            FROM valoraciones WHERE movieId IN (SELECT movieId FROM peliculas_nebula)
            ORDER BY userId, movieId
        """,
        "peliculas_generos_nebula.csv": """
            SELECT movieId, genero FROM peliculas_generos
            WHERE movieId IN (SELECT movieId FROM peliculas_nebula)
            ORDER BY movieId, genero
        """,
    }
    for nombre, consulta in consultas.items():
        archivo = EXPORTACIONES / nombre
        con.execute(f"COPY ({consulta}) TO {ruta_sql(archivo)} (FORMAT CSV, HEADER TRUE)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solo-exportar", action="store_true",
                        help="Regenera los CSV desde DuckDB sin reconstruir sus tablas")
    args = parser.parse_args()

    if not args.solo_exportar:
        for ruta in CSV.values():
            if not ruta.is_file():
                raise FileNotFoundError(f"Falta {ruta}")

    with duckdb.connect(str(RUTA_DUCKDB), read_only=args.solo_exportar) as con:
        if not args.solo_exportar:
            ejecutar_sql(con)
        exportar(con)
        total, con_sinopsis = con.execute("""
            SELECT count(*), count(sinopsis) FROM peliculas
        """).fetchone()

    mensaje = "Exportaciones preparadas" if args.solo_exportar else "ETL completado"
    print(f"{mensaje}: {total} películas, {con_sinopsis} con sinopsis.")


if __name__ == "__main__":
    main()
