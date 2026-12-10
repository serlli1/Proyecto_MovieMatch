# Integración de datos (ETL con DuckDB)

Esta carpeta prepara el catálogo común de MovieMatch a partir de los CSV de **MovieLens Latest Small y TMDB**. El catálogo se guarda en DuckDB, desde donde lo lee el cargador de Qdrant; se exportan cuatro CSV para NebulaGraph.

| Archivo | Función |
|---|---|
| `preparar_datos.py` | Comprueba que existen los CSV, ejecuta el SQL en una transacción, exporta los cuatro CSV de NebulaGraph y muestra el recuento de películas. |
| `preparar_catalogo.sql` | Contiene las operaciones SQL: importar CSV, limpiar campos, relacionar MovieLens con TMDB, seleccionar sinopsis válidas y construir tablas de películas, usuarios, valoraciones y géneros. |
| `__init__.py` | Marca `integracion` como paquete Python. |

Desde la **raíz del repositorio**:

```bash
python -m integracion.preparar_datos
```

Los CSV originales deben haberse descargado manualmente en `datos/fuentes/`; este programa **no los descarga**. La comprobación del MD5 de TMDB se realiza por separado, como se indica en el README principal y en la práctica. La ejecución normal reconstruye las tablas locales de DuckDB. Si la base ya existe y solo se necesitan de nuevo las exportaciones:

```bash
python -m integracion.preparar_datos --solo-exportar
```

Esta etapa no inserta datos directamente en Qdrant ni en NebulaGraph: de eso se ocupa `cargas/`.
