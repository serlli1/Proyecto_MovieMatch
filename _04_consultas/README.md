# Consultas y recomendaciones

Aquí está la **lógica de acceso a Qdrant y NebulaGraph** que comparten la interfaz, el buscador de terminal y los cargadores. Son módulos que normalmente se **importan**, no programas que haya que ejecutar directamente.

| Archivo | Función |
|---|---|
| `motor.py` | Obtiene el recuento y las opciones de filtros desde Qdrant; carga E5 y ejecuta búsquedas semánticas con filtros de género y año. |
| `grafo.py` | Conecta con NebulaGraph y ejecuta consultas de usuarios, perfiles de valoraciones, Top 10, géneros favoritos y recomendaciones colaborativas. |
| `__init__.py` | Marca `_04_consultas` como paquete Python. |

**Cómo encajan:** `_05_aplicacion/app.py` y `_05_aplicacion/buscar.py` llaman a estas funciones para mostrar resultados. Los archivos de `_03_cargas/` también las reutilizan para conectarse a las bases.

Las colaborativas seleccionan hasta 30 usuarios con al menos tres favoritas compartidas (nota ≥4). Las candidatas reciben un apoyo por usuario similar; se ordenan por apoyos, media e ID y se devuelven hasta cinco. Se excluye todo el historial del usuario. Ambos pasos se calculan en nGQL.

Los metadatos usan `count()`, facetas de géneros y dos consultas ordenadas de un punto para los extremos de año. Aprovechan los índices existentes sin descargar el catálogo completo.
