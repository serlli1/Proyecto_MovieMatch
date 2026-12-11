# Carga de las bases de datos

Estos programas trasladan a las bases especializadas los datos **ya preparados por Python** en `_02_integracion/`. Se usan durante la instalación o cuando hay que actualizar una carga; **no hay que repetirlos para abrir la aplicación cada día**.

| Archivo | Función |
|---|---|
| `cargar_qdrant.py` | Lee `_01_datos/02_procesados/catalogo_qdrant.json`, selecciona las películas con sinopsis, elimina la colección de Qdrant si existe y la crea desde cero con sus índices. Genera embeddings E5 de todas las películas por lotes, realiza `upsert()` y comprueba el número final de puntos. |
| `cargar_nebula.py` | Lee los CSV de `_01_datos/02_procesados/nebula/`, prepara el esquema del grafo, importa usuarios, películas, valoraciones y géneros, y muestra los registros importados. Registra el Storage Host y espera su disponibilidad antes de crear los esquemas. Define también el espacio y las funciones de conexión y ejecución que reutiliza el motor de consultas. |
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

Los contenedores deben estar disponibles antes de ejecutar el cargador: `metad` y
`graphd` listos y el proceso de `storaged` iniciado. La comprobación de todos los
servicios con `--wait` se mantiene después del registro de `storaged`.
No hay reintentos automáticos. Si el Storage Host no está ONLINE, el cargador espera
cinco segundos y vuelve a comprobarlo una vez. La preparación del grafo espera cinco
segundos tras crear el espacio y otros cinco tras crear los esquemas. Si los servicios
no están preparados a tiempo o una consulta falla, la carga termina con un error.

Cada ejecución del cargador de Qdrant reconstruye completamente `peliculas_e5`:
elimina la colección existente, crea una nueva con vectores de 768 dimensiones y
distancia coseno, y crea explícitamente los índices `generos` (keyword) y `anio`
(integer). Después vuelve a calcular todos los embeddings y carga los puntos por lotes.
Si el proceso se interrumpe, la colección puede quedar vacía o incompleta; no se
conserva la colección anterior. No ejecutes este cargador para el arranque habitual.
