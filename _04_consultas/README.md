# Consultas y recomendaciones

Aquí está la **lógica de acceso a Qdrant y NebulaGraph** que utilizan la interfaz y el buscador de terminal. Son módulos que normalmente se **importan**, no programas que haya que ejecutar directamente.

| Archivo | Función |
|---|---|
| `motor_qdrant.py` | Obtiene el recuento y las opciones de filtros desde Qdrant; carga E5 y ejecuta búsquedas semánticas con filtros de género y año. |
| `motor_nebula.py` | Conecta con NebulaGraph y ejecuta consultas de usuarios, identificadores de películas valoradas, Top 10, géneros favoritos y recomendaciones colaborativas. |
| `__init__.py` | Marca `_04_consultas` como paquete Python. |

**Cómo encajan:** `_05_aplicacion/app.py` y `_05_aplicacion/buscar.py` llaman a estas funciones para mostrar resultados. `motor_qdrant.py` importa la colección y la URL desde `_03_cargas/cargar_qdrant.py`, que no depende de consultas. `motor_nebula.py` importa `conectar()` y `ejecutar()` desde `_03_cargas/cargar_nebula.py`, que define el espacio y no depende de consultas.

Las colaborativas seleccionan hasta 30 usuarios con al menos tres favoritas compartidas (nota ≥4). Las candidatas reciben un apoyo por usuario similar; se ordenan por apoyos, media e ID y se devuelven hasta cinco. Se excluye todo el historial del usuario. Ambos pasos se calculan en nGQL.

Los metadatos usan `count()`, facetas de géneros y dos consultas ordenadas de un punto para los extremos de año. Aprovechan los índices existentes sin descargar el catálogo completo.

E5 se inicializa dentro de cada llamada a `vectorizar()`, sin caché del modelo.
El cargador lo inicializa una vez antes de procesar los lotes.

`conectar()` devuelve `(pool, sesion)`. Cada consulta libera la sesión y después
cierra el pool dentro del mismo bloque `finally`.

`perfil(user_id)` devuelve una lista de diccionarios con únicamente `movieId`,
sin orden garantizado. La aplicación pasa esa lista a `colaborativas()` para excluir
las películas ya valoradas; no necesita títulos ni puntuaciones del historial.
