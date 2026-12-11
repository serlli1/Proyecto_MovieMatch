# Datos locales de MovieMatch

Esta carpeta guarda los **archivos de entrada y los resultados generados** por el programa. No contiene código Python. La mayoría de sus contenidos están excluidos de Git porque se descargan o reconstruyen localmente.

| Ruta | Contenido |
|---|---|
| `01_fuentes/ml-latest-small/` | CSV de MovieLens: `movies.csv`, `links.csv` y `ratings.csv`. |
| `01_fuentes/movies_metadata.csv` | Metadatos y sinopsis de TMDB, descargados manualmente. |
| `02_procesados/catalogo_qdrant.json` | Catálogo maestro integrado con listas de géneros y valores nulos; entrada del cargador de Qdrant. |
| `02_procesados/nebula/` | Cuatro CSV para cargar las películas, usuarios, valoraciones y géneros de NebulaGraph. La aplicación consulta el catálogo cargado en Qdrant. |

Los datos persistentes de **Qdrant y NebulaGraph** se conservan en los volúmenes de Docker definidos en `docker-compose.yml`, no dentro de esta carpeta. No borres estas fuentes o bases locales para ordenar el repositorio.
