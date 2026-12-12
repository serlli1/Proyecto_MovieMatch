# Aplicación

Esta carpeta contiene la **interfaz Streamlit de MovieMatch**, la única interfaz de búsqueda de la aplicación. Utiliza las funciones de `_04_consultas/` y no carga las bases de datos desde cero.

| Archivo | Función |
|---|---|
| `app.py` | Interfaz web con Streamlit: búsqueda por sinopsis, filtros, Top 10, perfiles, recomendaciones colaborativas y géneros favoritos. |
| `__init__.py` | Marca `_05_aplicacion` como paquete Python para poder ejecutar sus módulos. |

Desde la **raíz del repositorio**, con el entorno virtual activado y los servicios preparados:

```bash
python -m streamlit run _05_aplicacion/app.py --server.address 127.0.0.1
```

El selector horizontal ejecuta únicamente «Buscar películas» o «Para ti».
La búsqueda reúne texto, género, años y límite en un formulario y solo se ejecuta
al pulsar el botón. Al cambiar de sección pueden desaparecer los resultados.

Qdrant aporta el recuento del catálogo cargado y las opciones de filtros,
ejecuta la búsqueda y aplica los filtros; también aporta las sinopsis y los
géneros de las recomendaciones. NebulaGraph calcula las recomendaciones, el Top 10
y los géneros favoritos. No se conserva una caché de consultas de la interfaz.
