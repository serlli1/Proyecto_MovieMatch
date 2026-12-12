# Práctica de MovieMatch: terminal y Streamlit

Esta carpeta contiene los ejercicios para los compañeros, separados del programa.
Los comandos se ejecutan desde la raíz del repositorio con `.venv` activado.

## Archivos de esta carpeta

| Archivo | Función |
|---|---|
| `README.md` | Guía de instalación, experimentación y preguntas para los compañeros (este documento). |
| `practica_qdrant.py` | Permite crear, ver, buscar, actualizar y eliminar una película de prueba en la colección aislada `moviematch_practica`, sin modificar el catálogo real. |
| `consultas_ejemplo.py` | Incluye cinco ejercicios de lectura en Python: recuentos, películas sin sinopsis, duplicados, integridad referencial y valoraciones. |

Las dos fuentes se descargan manualmente desde el navegador según el README;
el ETL comprueba su existencia y transforma los archivos locales.

**Objetivo:** observar cómo un catálogo integrado en Python se consulta como vectores
en Qdrant y como relaciones en NebulaGraph. Entrega los comandos, una muestra de
salida y tus respuestas. No hace falta copiar sinopsis ni vectores completos.

## Parte A. Instalación guiada

Sigue las etapas de instalación del [README](../README.md) en su orden. Necesitas Git, Python 3.11, Docker Desktop con Compose e Internet.

| Etapa | Evidencia que debes guardar | Pregunta |
|---|---|---|
| Herramientas y clon | Versiones y directorio del proyecto | ¿Qué diferencia hay entre Git y Python? |
| Entorno virtual | Ruta de `sys.executable` y `pip check` | ¿Por qué instalar dentro de `.venv`? |
| Fuentes | Rutas y checksum manual | ¿Qué comprueba el checksum? |
| Docker y ETL | Espera de `metad` y `graphd`, recuentos del catálogo JSON | ¿Por qué se conservan más películas en el catálogo maestro? |
| Carga de NebulaGraph | Host ONLINE y resumen; después, espera de todos los servicios | ¿Por qué no esperar primero a `storaged`? |
| Carga de Qdrant | Resumen de películas cargadas | ¿Qué representa cada ID? |
| Interfaz | Búsqueda y cambio de perfil | ¿Qué base resuelve cada bloque de la pantalla? |

En Streamlit, el selector horizontal ejecuta solo la sección elegida. Completa texto,
género, años y límite en el formulario y pulsa «Buscar películas»; modificar los
campos no lanza una búsqueda. Las opciones proceden de Qdrant y los filtros se
aplican en Qdrant. El intervalo completo incluye películas sin año. Al cambiar de
sección pueden desaparecer los resultados.

A partir de aquí, las bases deben estar cargadas. Todos los comandos se ejecutan
desde `Proyecto_MovieMatch`, con `.venv` activado. Los bloques `text` sirven tanto
en Bash/zsh como en PowerShell: no incluyen continuaciones de línea propias de un sistema.
Si PowerShell restringe la activación, usa la alternativa del README.

El cargador de NebulaGraph requiere los contenedores disponibles y no reintenta
automáticamente las operaciones. Utiliza esperas fijas de cinco segundos para el
Storage Host cuando no está ONLINE, y tras crear el espacio y los esquemas.

## Parte B. Experimentación

### 1. Identificar las fuentes

```text
python -c "from pathlib import Path; import hashlib; carpeta=Path('_01_datos/01_fuentes/ml-latest-small'); print('\n'.join(nombre+': '+hashlib.sha256((carpeta/nombre).read_bytes()).hexdigest() for nombre in ['movies.csv','links.csv','ratings.csv']))"
python -c "from pathlib import Path; import hashlib; print(hashlib.md5(Path('_01_datos/01_fuentes/movies_metadata.csv').read_bytes()).hexdigest())"
```

MovieLens de referencia:

```text
movies.csv: 5a5f32dd9bb3797b8e728a1b98958789d2b13f294a69fdfbc5727f8a9611aa07
links.csv: 97ad18e4e56a09363c65676b6cb3482ce3e2cea2372a24620c1599c843325f31
ratings.csv: aa289ca83157595d0df6aea1be6a4ded676ddc4385472e8313a8ed9805352646
```

TMDB: `42bf3ef8c208a01a4776955875978b1e` (MD5 publicado en Zenodo).
Estos comandos solo leen archivos. El enlace MovieLens «latest» puede cambiar;
si una huella difiere, identifica la versión antes de comparar resultados.
**Pregunta:** ¿un checksum comprueba integridad o relevancia de las sinopsis?

### 2. Distinguir procesos y bases preparadas

```text
docker compose ps
docker compose exec -T graphd ls -lah /logs
python -c "from qdrant_client import QdrantClient; from _03_cargas.cargar_qdrant import URL_QDRANT; db=QdrantClient(url=URL_QDRANT, timeout=30); print(db.get_collections()); db.close()"
python -c "from _04_consultas.motor_nebula import usuarios; print('Usuarios:',len(usuarios()))"
```

Esperado: cuatro servicios, archivos de registro internos de NebulaGraph,
colección `peliculas_e5` y 610 usuarios.
**Pregunta:** ¿un contenedor encendido garantiza que sus datos ya se han importado?

### 3. Examinar la integración con Python

```text
python -m _06_practica.consultas_ejemplo
```

El programa solo lee `_01_datos/02_procesados/catalogo_qdrant.json` y las fuentes originales.
Muestra 9.742 películas y 9.492 sinopsis, veinte películas sin sinopsis, los códigos
IMDb duplicados y el número de valoraciones sin película (esperado: cero).
Finalmente calcula cinco películas con mejores notas entre las que tienen al menos
30 valoraciones. Lee sus cinco bloques para seguir cada operación.
**Pregunta:** ¿por qué ese conjunto no equivale al Top 10 del grafo?

### 4. Contar e inspeccionar Qdrant

```text
python -c "from qdrant_client import QdrantClient; from _03_cargas.cargar_qdrant import URL_QDRANT, COLECCION; db=QdrantClient(url=URL_QDRANT, timeout=30); print(db.count(COLECCION,exact=True)); info=db.get_collection(COLECCION); print(info.config.params.vectors); print(info.config.hnsw_config); print(info.payload_schema); db.close()"
```

Esperado: 9.492 puntos, tamaño 768, distancia Cosine, configuración HNSW e índices
`generos` (keyword) y `anio` (integer). Ver una configuración HNSW no demuestra que
toda consulta lo utilice: el plan también depende del tamaño y de los filtros.
**Pregunta:** ¿qué diferencia hay entre un índice vectorial y uno de metadatos?

### 5. Recuperar una película por su ID

```text
python -c "from _04_consultas.motor_qdrant import obtener_peliculas; from pprint import pprint; pprint(obtener_peliculas([1]))"
```

Esperado: ID 1, Toy Story, año, géneros, sinopsis, `imdbId`.
**Pregunta:** ¿el Point ID es un identificador TMDB o MovieLens?

### 6. Buscar por significado

Abre Streamlit siguiendo el README y entra en «Buscar películas».
Selecciona género «Todos», el intervalo completo de años y tres resultados.

1. Escribe «Un hombre descubre que vive en una realidad simulada» y pulsa
   «Buscar películas». Anota los títulos y las similitudes.
2. Sustituye el texto por «A man discovers that his reality is a computer simulation»,
   conserva los filtros y vuelve a pulsar el botón. Compara los resultados.

Obtendrás hasta tres películas con sinopsis y similitud; no se exige un orden fijo
entre idiomas. Las consultas usan `query: `; los documentos se cargaron con `passage: `.
**Pregunta:** ¿por qué una similitud de 0,84 no significa un 84 % de acierto?

### 7. Comparar filtros y parámetros

En «Buscar películas», escribe «aventuras en el espacio» y realiza estas cuatro
búsquedas. Pulsa «Buscar películas» después de cada cambio y anota los resultados:

| Búsqueda | Género | Intervalo de años | Número de resultados |
|---|---|---|---:|
| Sin filtros | Todos | Completo | 5 |
| Solo género | Ciencia ficción | Completo | 5 |
| Solo años | Todos | 1990–2010 | 5 |
| Filtros combinados | Ciencia ficción | 1990–2010 | 3 |

Al pasar a «Solo años», vuelve a seleccionar «Todos» para aislar el efecto del año.

Comprueba géneros, años y número de resultados. Los límites de año son inclusivos;
las películas sin año quedan fuera cuando se restringe el intervalo.
**Pregunta:** ¿el filtro cambia el texto vectorizado o las candidatas recuperables?

### 8. Crear una película de prueba aislada

```text
python -m _06_practica.practica_qdrant crear
python -m _06_practica.practica_qdrant ver
```

Se crea **solo** `moviematch_practica` y su punto 1, «PRUEBA — La misión del aula»,
con `es_prueba: true`. No es un `movieId` real y no se añade al catálogo JSON ni al grafo.
La herramienta fija el destino en `moviematch_practica`; no permite elegir otra colección.
Genera un único embedding E5 con la configuración del proyecto. Si repites `crear`,
rechaza sobrescribir el punto existente. Una colección con configuración incompatible
o un punto 1 sin marca de prueba tampoco se modifica.
**Pregunta:** ¿por qué el ID 1 puede coexistir con Toy Story sin reemplazarlo?

### 9. Buscar la prueba y actualizar sus metadatos

```text
python -m _06_practica.practica_qdrant buscar --texto "Una expedición espacial busca un planeta habitable"
python -m _06_practica.practica_qdrant actualizar --anio 2030
python -m _06_practica.practica_qdrant ver
python -m _06_practica.practica_qdrant buscar --texto "Una expedición espacial busca un planeta habitable"
```

Esperado: se recupera la película y el año pasa de 2026 a 2030. El año no forma parte
del texto vectorizado, por lo que esta actualización no requiere otro embedding.
**Pregunta:** ¿ocurriría lo mismo al modificar la sinopsis?

### 10. Revertir la escritura

```text
python -m _06_practica.practica_qdrant eliminar
python -m _06_practica.practica_qdrant ver
python -m _06_practica.practica_qdrant buscar
python -c "from qdrant_client import QdrantClient; from _03_cargas.cargar_qdrant import URL_QDRANT, COLECCION; db=QdrantClient(url=URL_QDRANT, timeout=30); print(db.count(COLECCION,exact=True)); db.close()"
```

Esperado: `[]`, cero resultados en la colección de prueba y **9.492** puntos en el
catálogo. Solo se elimina el punto de prueba; la colección vacía permanece y puede
reutilizarse. Si interrumpes el ejercicio, ejecuta `eliminar` cuando puedas continuar.
**Pregunta:** ¿qué se perdería si borrases una colección completa en lugar de un punto?

### 11. Consultar usuarios, valoraciones y recomendaciones

```text
python -c "from _04_consultas import motor_nebula; from pprint import pprint; print(motor_nebula.usuarios()[:10]); pprint(motor_nebula.perfil(1)[:5])"
python -c "from _04_consultas import motor_nebula; from pprint import pprint; valoradas=motor_nebula.perfil(1); pprint(motor_nebula.colaborativas(1,valoradas))"
```

`perfil(1)` devuelve diccionarios con una única clave, por ejemplo `{"movieId": 1}`.
La muestra `[:5]` no tiene orden garantizado: no representa las mejores notas ni
las últimas valoraciones. No incluye títulos ni puntuaciones. La lista completa
se pasa a `colaborativas()` para excluir todas las películas ya valoradas.

Compara usuario 1 y usuario 2. Las colaborativas usan hasta 30 vecinos con al menos
tres favoritas compartidas (nota ≥4), excluyen lo valorado y devuelven hasta cinco.
Las películas se ordenan por número de usuarios similares que las apoyan, nota media
e ID. Cada usuario similar cuenta como un apoyo. Qdrant aporta la sinopsis y los géneros.
**Pregunta:** ¿qué parte del cálculo se ejecuta en cada base?

### 12. Explorar el grafo con nGQL

Abre `python` en la terminal. Pega este bloque Python, incluida la línea en blanco
que termina el bloque `try-finally` antes de `exit()`. No pegues indicadores `>>>` ni el delimitador
Markdown. Funciona igual en el intérprete de macOS y de Windows.

```python
from _03_cargas.cargar_nebula import conectar, ejecutar
from pprint import pprint
pool, sesion = conectar()
try:
    pprint(ejecutar(sesion, 'SHOW HOSTS'))
    pprint(ejecutar(sesion, 'MATCH (u:Usuario)-[v:VALORA]->(p:Pelicula)-[:PERTENECE_A]->(g:Genero) WHERE id(u) == "usuario:1" RETURN p.Pelicula.titulo AS titulo, v.puntuacion AS nota, g.Genero.nombre AS genero LIMIT 10'))
finally:
    sesion.release()
    pool.close()

exit()
```

Esperado: `storaged:9779` ONLINE y diez caminos usuario–película–género. Una película
puede aparecer varias veces si tiene varios géneros.
El recorrido parte del VID `usuario:1`; no necesita crear un índice de propiedades.
**Pregunta:** ¿en qué se distingue una fila de esta consulta de una valoración única?

### 13. Top 10 y preferencias

```text
python -c "from _04_consultas import motor_nebula; from pprint import pprint; pprint(motor_nebula.top_comunidad()); pprint(motor_nebula.generos_favoritos(1))"
```

El Top 10 requiere al menos 20 valoraciones por película; los géneros favoritos,
al menos cinco películas valoradas en ese género. Son reglas de consulta, no filtros
de eliminación del catálogo.
**Pregunta:** ¿por qué no ordenar únicamente por la nota de una sola valoración?

### 14. Terminar y volver a abrir

Detén Streamlit con `Ctrl+C` si lo tienes abierto, y ejecuta `docker compose stop`.
Repite el arranque habitual de la etapa 11 del README; comprueba que siguen las
9.492 películas y los 610 usuarios. No repitas el ETL ni las cargas.
**Pregunta:** ¿qué se guarda en los volúmenes Docker y qué archivos quedan en `_01_datos/`?

## Comprobaciones y ensayo del alumno

**Registro anterior a la reorganización y sincronización mediante IMDb.**


Revisión del **11 de diciembre de 2026**, en macOS, con la integración en Python
y Qdrant como única fuente del catálogo durante la ejecución de la aplicación.
Se guardaron referencias antes de modificar el código y se contrastaron después:

- ETL ejecutado en una carpeta temporal: las 9.742 películas coinciden por ID en
  todos sus campos, incluidos enlaces externos, géneros, años, sinopsis y nulos.
  Las 100.836 valoraciones, los 610 usuarios y las 22.050 relaciones película–género
  originales también coinciden. Los cuatro CSV del grafo son idénticos byte a byte.
- Las 9.494 películas seleccionadas coinciden con los payloads reales de Qdrant.
  Sus textos para embeddings son idénticos; se conservan modelo, prefijos,
  normalización y parámetros. El cargador por lotes se comprobó con un modelo
  y un cliente simulados, sin generar embeddings de películas ni escribir en Qdrant.
- Qdrant real: 9.494 puntos y payloads conservados. El recuento, los 19 géneros y
  los extremos de año (1902–2017) coinciden con la referencia. Se obtienen con
  `count`, facetas y dos consultas ordenadas de un punto, sin recorrer el catálogo.
- Cuatro búsquedas reales con E5 ya descargado: sin filtros, por género, por años
  y con ambos filtros. Se conservan IDs, orden y payloads; las similitudes se
  contrastaron con tolerancia numérica de 0,000001.
- NebulaGraph real: 9.476 películas, 610 usuarios, 19 géneros, 100.244 valoraciones
  y 21.504 relaciones película–género. Los historiales de los usuarios 1 y 2 tienen
  232 y 29 películas; sus cinco recomendaciones, apoyos y medias coinciden con la
  referencia y excluyen lo ya valorado. Top 10 y géneros favoritos también coinciden.
- Streamlit ejecutado con `AppTest` y servicios reales: inicio, recuento desde Qdrant,
  Top 10, búsqueda, filtros combinados, límite de resultados, perfiles 1 y 2 y regreso
  al buscador. Sin errores de aplicación. Esta revisión no incluye inspección visual
  en un navegador.
- Ejecutados los cinco ejercicios de `consultas_ejemplo.py`: cobertura del 97,45 %,
  películas sin sinopsis, duplicados TMDB, cero valoraciones sin película y clasificación.
- Sintaxis Python y `pip check` correctos; revisión de referencias, enlaces locales
  y `git diff --check` al cerrar los cambios.

No se ejecutaron los cargadores contra las bases reales ni el ejercicio CRUD.
Las fuentes y los CSV existentes se conservaron; solo se generó el nuevo catálogo
JSON local. Las bases y los embeddings existentes no se recargaron.

**macOS:** probar instalación de herramientas en un equipo sin preparar, clon nuevo,
creación/activación de `.venv`, instalación de requisitos, descarga y descompresión,
descarga manual del CSV de Zenodo, comprobación MD5, secuencia de registro, ETL,
cargas iniciales, Streamlit y persistencia tras detener y arrancar. Las comprobaciones
en el entorno de desarrollo no sustituyen una instalación limpia completa.

**Windows (PowerShell):** probar además el lanzador `py -3.11`, activación con la
política del centro (o Python directo), rutas de Descargas, `Expand-Archive`, backend
Linux/WSL 2, certificados corporativos y visualización de acentos. Repetir las etapas
y los ejercicios en un equipo Windows real antes de distribuir el PDF definitivo.

### Reorganización y sincronización mediante IMDb — 11 de diciembre de 2026

La implementación IMDb aportada se mantuvo, incluidos sus comentarios. Solo se
adaptaron rutas, importaciones y destinos de exportación. El catálogo conserva
9.742 películas; únicamente pierden sinopsis Walking with Monsters (94735) y
Hulk Vs. (102058). Todos los demás campos y textos de embeddings son idénticos.
Los CSV conservan las mismas filas salvo las dos películas, sus dos valoraciones
y sus dos relaciones de género; los usuarios permanecen iguales.

Se respaldaron los dos puntos completos (vectores y payloads) y los vértices con
sus relaciones fuera del repositorio antes de las eliminaciones puntuales.
Recuentos reales finales: Qdrant 9.492; NebulaGraph 9.474 películas, 610 usuarios,
19 géneros, 100.242 valoraciones y 21.502 relaciones película–género.

Pruebas realizadas con las nuevas rutas: cuatro búsquedas reales (sin filtros,
género, años y combinación), límites, Top 10, preferencias y recomendaciones de
los usuarios 1 y 2 sin películas ya valoradas. Los 9.492 payloads restantes
coinciden con la referencia. AppTest con servicios reales comprobó búsqueda,
filtros, navegación y ambos perfiles. El navegador mostró el arranque, el recuento
y el Top 10; las interacciones completas se comprobaron mediante AppTest.
También se ejecutaron los ejercicios Python y el entonces disponible buscador por terminal.
Este registro es histórico: la interfaz actual de búsqueda es Streamlit.

Sintaxis, importaciones, enlaces relativos, exclusiones de Git, huellas de las
fuentes y preservación de algoritmos comprobadas. No se regeneraron embeddings,
no se ejecutaron cargas completas ni se cambiaron dependencias. No se repitió
una instalación limpia en macOS o Windows ni el CRUD de escritura de la práctica.

### Simplificación de los identificadores — 11 de diciembre de 2026

El modelo actual utiliza movieId e imdbId. El catálogo conserva sus 9.742 películas,
9.492 con sinopsis y 250 sin ella. La comparación completa con la copia anterior
confirmó que únicamente desaparece el identificador propio de TMDB del JSON y del
CSV de películas; los otros tres CSV son idénticos byte a byte. Los textos para
embeddings permanecen iguales.

Se actualizaron 9.492 payloads mediante la operación nativa de eliminación de un
campo. Antes se guardaron los puntos completos fuera del repositorio. La lectura
posterior confirmó igualdad de todos los vectores y demás campos, así como de los
índices y la configuración. La colección de práctica estaba vacía.

NebulaGraph solo se consultó: 9.474 películas, 610 usuarios, 19 géneros,
100.242 valoraciones y 21.502 relaciones película–género. Se ejecutaron búsquedas
sin filtros y con filtros, la interfaz de terminal disponible en aquella revisión,
Top 10, preferencias y recomendaciones de los
usuarios 1 y 2, además de AppTest con servicios reales y los ejercicios Python.
Sintaxis, importaciones, enlaces y huellas de las fuentes comprobados. No se
regeneraron embeddings ni se ejecutaron cargadores contra las bases.
