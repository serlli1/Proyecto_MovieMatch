# Integración de datos con Python

`preparar_datos.py` lee los CSV de MovieLens y TMDB con la biblioteca estándar.
Normaliza campos, traduce géneros y relaciona las películas mediante diccionarios;
utiliza IMDb como clave común y conserva sinopsis de al menos 40 caracteres.
`tmdbId` se mantiene únicamente como metadato.

Desde la raíz del repositorio:

```bash
python -m _02_integracion.preparar_datos
```

Las fuentes deben estar descargadas manualmente en `_01_datos/01_fuentes/`. Comprueba
el MD5 de TMDB por separado según el README principal.

El resultado se guarda en `_01_datos/02_procesados/`:

- `catalogo.json`: las 9.742 películas, incluidos valores nulos y listas de géneros.
  Desacopla el ETL de la generación de embeddings; el cargador selecciona las 9.492 con sinopsis.
- Cuatro CSV para NebulaGraph: películas con sinopsis y valoraciones, usuarios,
  valoraciones filtradas y relaciones película–género.

Cada ejecución regenera estos archivos. No escribe en Qdrant ni NebulaGraph;
de las inserciones se ocupan los programas de `_03_cargas/`.
