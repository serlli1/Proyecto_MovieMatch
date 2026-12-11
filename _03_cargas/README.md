# Carga de las bases de datos

Estos programas trasladan a las bases especializadas los datos **ya preparados por Python** en `_02_integracion/`. Se usan durante la instalación o cuando hay que actualizar una carga; **no hay que repetirlos para abrir la aplicación cada día**.

| Archivo | Función |
|---|---|
| `cargar_qdrant.py` | Lee `_01_datos/02_procesados/catalogo_qdrant.json`, selecciona las películas con sinopsis, crea o comprueba la colección de Qdrant, genera embeddings E5 de todas las películas por lotes, realiza `upsert()` y comprueba el número final de puntos. |
| `cargar_nebula.py` | Lee los CSV de `_01_datos/02_procesados/nebula/`, prepara el esquema del grafo, importa usuarios, películas, valoraciones y géneros, y muestra los registros importados. Registra el Storage Host y espera su disponibilidad antes de crear los esquemas. |
| `__init__.py` | Marca `_03_cargas` como paquete Python. |

En la primera instalación, prepara las dependencias y los datasets y ejecuta desde
la **raíz del repositorio**, en este orden:

```bash
docker compose up -d
docker compose up -d --wait metad graphd
python -m _02_integracion.preparar_datos
python -m _03_cargas.cargar_nebula
docker compose up -d --wait
python -m _03_cargas.cargar_qdrant
```

La espera de todos los servicios se realiza después de cargar NebulaGraph: el cargador
registra `storaged`, reintentando la conexión inicial durante 120 segundos, y espera
la propagación de esquemas. La importación queda fuera del bucle de conexión.

Cada ejecución del cargador de Qdrant vuelve a calcular todos los embeddings.
Una colección incompatible provoca un error; no se elimina.
