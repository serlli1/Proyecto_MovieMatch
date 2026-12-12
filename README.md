# MovieMatch 🎬

## 1. Descripción y objetivo de MovieMatch

Proyecto académico de **Agregación y Presentación de Datos en IoT** para buscar
películas por sus historias y recomendar títulos según las valoraciones de MovieLens.
El objetivo es comprender la integración y las bases vectoriales y de grafos.

## 2. Arquitectura y tecnologías utilizadas

| Componente | Responsabilidad |
|---|---|
| MovieLens y TMDB | Películas, identificadores, sinopsis y valoraciones |
| Python | Leer, normalizar e integrar los CSV; preparar un catálogo JSON y los CSV del grafo |
| Qdrant | Guardar embeddings y metadatos; resolver búsquedas, filtros, recuentos, géneros y años |
| NebulaGraph | Relacionar usuarios, películas y géneros; calcular recomendaciones y preferencias |
| Streamlit | Presentar las secciones «Buscar películas» y «Para ti» |

El código está en `_02_integracion/`, `_03_cargas/`, `_04_consultas/` y `_05_aplicacion/`.
Ejecuta los comandos desde la raíz del repositorio.

```text
_01_datos/01_fuentes/                 # datasets originales
_01_datos/02_procesados/catalogo_qdrant.json # catálogo maestro
_01_datos/02_procesados/nebula/       # cuatro CSV del grafo
_02_integracion/                      # preparación con IMDb
_03_cargas/                           # importación inicial
_04_consultas/                        # Qdrant y NebulaGraph
_05_aplicacion/                       # Streamlit
_06_practica/                         # ejercicios
```


```text
MovieLens + TMDB → Python → catálogo JSON → cargador E5 → Qdrant
                        └→ cuatro CSV → cargador → NebulaGraph
Streamlit → consultas → Qdrant / NebulaGraph
```

El JSON desacopla la integración de la carga; la aplicación consulta Qdrant y
NebulaGraph y no necesita leer los archivos locales de datos.

## 3. Requisitos previos

- Git: [macOS](https://git-scm.com/install/mac) o [Windows](https://git-scm.com/install/windows).
- [Python 3.11](https://www.python.org/downloads/release/python-3119/).
  En Windows, instala la versión de 64 bits con el lanzador `py`.
- Docker Desktop: [Mac](https://docs.docker.com/desktop/setup/install/mac-install/)
  o [Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
  En Windows utiliza WSL 2 y contenedores Linux. Docker Desktop incluye Compose.
- Internet y espacio para descargar datasets, dependencias, imágenes y el modelo E5.
  El proyecto se ha utilizado en un Mac con 16 GB de memoria.

Abre Docker Desktop. Comprueba `git --version`, `docker --version`,
`docker compose version` y `docker info`.

Python debe mostrar `3.11.x`: usa `python3.11 --version` en macOS o
`py -3.11 --version` en Windows. `docker info` debe responder sin errores de conexión.

## 4. Clonación y preparación del entorno Python

```text
git clone https://github.com/serlli1/Proyecto_MovieMatch.git
cd Proyecto_MovieMatch
```

**macOS:**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea la activación, utiliza `.\.venv\Scripts\python.exe`
en lugar de `python` en los comandos siguientes, sin activar el entorno.

Con el entorno activado, instala primero PyTorch según el equipo y después los
requisitos del proyecto. No se necesitan `torchvision` ni `torchaudio`.

**NVIDIA reciente, como la RTX 5060 (Windows o Linux, Python 3.11):**

Con un controlador NVIDIA compatible con CUDA 13.0, utiliza el índice oficial
`cu130` antes de instalar los requisitos:

```text
python -m pip install torch --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r requirements.txt
```

`cu130` identifica la compilación de PyTorch para CUDA 13.0; no se cambia el nombre
del índice para hacerlo coincidir con la versión máxima que indique el controlador.
El índice ofrece paquetes para Python 3.11 en Windows y Linux. Consulta las
[instrucciones oficiales de PyTorch](https://pytorch.org/get-started/previous-versions/)
y los [paquetes cu130](https://download.pytorch.org/whl/cu130/torch/).

**Sin GPU compatible (CPU, Windows o Linux):**

```text
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
```

**Mac con Apple Silicon (MPS):** utiliza Python nativo para Apple Silicon y la
instalación normal de PyTorch, sin índices CUDA:

```text
python -m pip install torch
python -m pip install -r requirements.txt
```

Sentence Transformers selecciona automáticamente CUDA, MPS o CPU según lo que esté
disponible; MovieMatch no fija `device`. En CPU puede tardar más. Véase la
[selección nativa del dispositivo](https://www.sbert.net/docs/sentence_transformer/usage/efficiency.html).

`requirements.txt` se mantiene común a todos los equipos. La versión fijada de
Sentence Transformers acepta `torch>=1.11.0`, por lo que la instalación previa de
PyTorch desde `cu130` satisface ese requisito sin añadir otra dependencia directa.

Comprueba la instalación desde el mismo entorno:

```text
python --version
python -c "import sys; print(sys.executable)"
python -m pip check
python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA de PyTorch:', torch.version.cuda); print('CUDA disponible:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CUDA no disponible')"
```

En NVIDIA, `torch.cuda.is_available()` debe devolver `True`. En Mac es normal que
CUDA sea `False`; comprueba MPS con:

```text
python -c "import torch; print('MPS disponible:', torch.backends.mps.is_available())"
```

El cargador y las búsquedas imprimen `Dispositivo del modelo E5: ...` usando
`modelo.device`: por ejemplo, `cuda:0`, `mps` o `cpu`. En Streamlit el mensaje aparece
en la terminal que ejecuta la aplicación. Esta salida identifica el dispositivo
real del modelo; la disponibilidad de CUDA por sí sola no muestra dónde está E5.
No ejecutes el cargador solo para comprobarlo: reconstruye la colección.

## 5. Descarga y ubicación de los datasets

Descarga ambas fuentes manualmente desde el navegador antes de ejecutar el ETL.

**MovieLens Latest Small:** descarga el [ZIP de MovieLens](https://files.grouplens.org/datasets/movielens/ml-latest-small.zip).
Si está en la carpeta habitual de Descargas:

**macOS:**

```bash
mkdir -p _01_datos/01_fuentes
unzip "$HOME/Downloads/ml-latest-small.zip" -d _01_datos/01_fuentes
```

**Windows (PowerShell):**

```powershell
New-Item -ItemType Directory -Force _01_datos/01_fuentes
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\ml-latest-small.zip" -DestinationPath _01_datos/01_fuentes
```

Deben existir estas rutas, sin carpetas intermedias duplicadas; `tags.csv` no se utiliza:

```text
_01_datos/01_fuentes/ml-latest-small/movies.csv
_01_datos/01_fuentes/ml-latest-small/links.csv
_01_datos/01_fuentes/ml-latest-small/ratings.csv
```

**TMDB:** descarga `movies_metadata.csv` desde [Zenodo](https://zenodo.org/records/18099452)
y guárdalo en `_01_datos/01_fuentes/movies_metadata.csv`. No se necesita una clave de API.
Puedes moverlo con Finder o el Explorador, o copiarlo desde Descargas:

**macOS:**

```bash
cp "$HOME/Downloads/movies_metadata.csv" _01_datos/01_fuentes/
```

**Windows (PowerShell):**

```powershell
Copy-Item -LiteralPath "$env:USERPROFILE\Downloads\movies_metadata.csv" -Destination _01_datos/01_fuentes/
```

Adapta las rutas si tu navegador descarga en otra carpeta. No vuelvas a guardar el
CSV con Excel. Comprueba su MD5 con el mismo comando en ambos sistemas:

```text
python -c "import hashlib; from pathlib import Path; print(hashlib.md5(Path('_01_datos/01_fuentes/movies_metadata.csv').read_bytes()).hexdigest())"
```

Debe ser `42bf3ef8c208a01a4776955875978b1e`. Si difiere, descarga el original de nuevo.
El ETL comprueba que existen los CSV; esta verificación MD5 se realiza por separado.
Las huellas de MovieLens están en la [práctica](_06_practica/README.md#1-identificar-las-fuentes).

## 6. Arranque de Docker

Con las dependencias y fuentes preparadas, ejecuta:

```text
docker compose up -d
docker compose up -d --wait metad graphd
```

Espera únicamente a `metad` y `graphd` en este punto. `storaged` puede no estar listo
hasta que el cargador de NebulaGraph lo registre en la etapa 8.
La espera de todos los servicios se realiza después de esa carga.

Qdrant publica `http://127.0.0.1:6333` y Graph Service `127.0.0.1:9669`.
Se utiliza IPv4 para evitar la latencia observada con `localhost` en Windows.

## 7. Ejecución del ETL

```text
python -m _02_integracion.preparar_datos
```

Python lee y normaliza los CSV. MovieLens proporciona `movieId`; mediante
`links.csv` obtenemos `imdbId`, que permite recuperar la sinopsis y el año de
`movies_metadata.csv`.
Una sinopsis válida tiene texto normalizado y al menos 40 caracteres.

El ETL genera un único catálogo maestro JSON para la carga de Qdrant y cuatro CSV
para NebulaGraph. El JSON conserva géneros como listas y valores ausentes como `null`:

```text
_01_datos/02_procesados/catalogo_qdrant.json
_01_datos/02_procesados/nebula/peliculas_nebula.csv
_01_datos/02_procesados/nebula/usuarios_nebula.csv
_01_datos/02_procesados/nebula/valoraciones_nebula.csv
_01_datos/02_procesados/nebula/peliculas_generos_nebula.csv
```

| Destino | Criterio y recuentos de referencia |
|---|---|
| Fuentes y catálogo JSON | 9.742 películas maestras, 610 usuarios y 100.836 valoraciones originales |
| Qdrant | 9.492 películas con sinopsis válida, tengan o no valoraciones |
| NebulaGraph | 9.474 películas con sinopsis válida y al menos una valoración |

La salida debe indicar `ETL completado: 9742 películas, 9492 con sinopsis`.
No se añaden filtros por año ni género. Cada ejecución regenera el catálogo JSON
y los cuatro CSV: no repitas este paso para abrir una instalación ya preparada.

## 8. Carga de NebulaGraph

```text
python -m _03_cargas.cargar_nebula
docker compose up -d --wait
docker compose ps
```

Los contenedores deben estar disponibles antes de ejecutar el cargador; no hay
reintentos automáticos de conexión ni de consultas. `metad` y `graphd` deben estar
listos, y el proceso de `storaged` debe estar iniciado aunque aún falte registrarlo.
El cargador lee los cuatro CSV y registra `storaged:9779` si falta. Si no está ONLINE,
espera cinco segundos y comprueba su estado una vez más. Crea el espacio `moviematch`,
espera cinco segundos, crea sus esquemas y espera otros cinco segundos antes de
importar por lotes. Si una espera no basta o una operación falla, el error se propaga.

Grafo: `Usuario --VALORA(puntuacion)--> Pelicula --PERTENECE_A--> Genero`.
El CSV de valoraciones contiene únicamente `userId`, `movieId` y `puntuacion`.
Este esquema se aplica al crear un grafo nuevo: `CREATE EDGE IF NOT EXISTS` no
modifica los esquemas ya existentes.

Resultado: **9.474 películas, 610 usuarios, 19 géneros, 100.242 valoraciones y
21.502 relaciones película–género**. El resumen muestra los registros importados.
Tras la espera de Docker, `metad`, `graphd` y `storaged` deben estar healthy;
Qdrant debe estar running. Si falla el arranque, consulta `docker compose ps -a` y:

```text
docker compose exec -T storaged tail -n 80 /logs/nebula-storaged.ERROR
```

## 9. Carga de Qdrant

```text
python -m _03_cargas.cargar_qdrant
```

Lee `_01_datos/02_procesados/catalogo_qdrant.json`, selecciona las películas con sinopsis
y genera embeddings E5 normalizados: modelo
`intfloat/multilingual-e5-base`, 768 dimensiones, coseno y máximo 512 tokens.
El texto contiene sinopsis y géneros; usa `passage: ` para películas y `query: ` para consultas.

La colección es `peliculas_e5`, con `movieId` como ID e índices sobre género y año.
Se procesan lotes de 64 películas y se calculan embeddings en grupos de 8.
La primera ejecución puede descargar el modelo. Ejecutar el cargador reconstruye
completamente `peliculas_e5`: elimina la colección si existe, la crea desde cero
y crea explícitamente los índices `generos` (keyword) y `anio` (integer).
Después recalcula todos los embeddings e inserta los puntos por lotes con `upsert()`.
Si la carga se interrumpe, la colección puede quedar vacía o incompleta; no se
conserva la colección anterior. No repitas la carga para abrir la aplicación.

Espera `Carga completada: 9492 películas en 'peliculas_e5'`. Comprueba el recuento:

```text
python -c "from qdrant_client import QdrantClient; from _03_cargas.cargar_qdrant import URL_QDRANT, COLECCION; db=QdrantClient(url=URL_QDRANT, timeout=30); print(db.count(COLECCION, exact=True)); db.close()"
```

## 10. Ejecución de Streamlit

```text
python -m streamlit run _05_aplicacion/app.py --server.address 127.0.0.1
```

Abre [MovieMatch](http://127.0.0.1:8501). El selector horizontal ejecuta solo la sección elegida:

- **Buscar películas:** completa texto, género, años y número de resultados y pulsa
  «Buscar películas». Qdrant proporciona el recuento y las opciones de los filtros
  mediante sus índices; también ejecuta la búsqueda y aplica los filtros.
  «Todos» y el intervalo completo no restringen género ni año: incluyen películas sin año.
  Los cambios del formulario requieren pulsar el botón; cambiar de sección descarta los resultados.
  El Top 10 exige al menos 20 valoraciones por película.
- **Para ti:** selecciona un usuario. NebulaGraph busca hasta 30 usuarios con al menos
  tres favoritas compartidas (nota ≥4) y recomienda hasta cinco películas que no hayas
  valorado, ordenadas por apoyos, media e ID. También muestra los géneros favoritos.
  Qdrant aporta la sinopsis y los géneros de las recomendaciones.

Para probar los filtros en «Buscar películas», escribe «aventuras en el espacio»,
selecciona «Ciencia ficción», acota los años a 1990–2010 y elige cinco resultados.
Pulsa «Buscar películas» para ejecutar la consulta.

La similitud coseno no es una probabilidad. Las sinopsis son principalmente inglesas;
E5 permite formular consultas en distintos idiomas.

## 11. Arranques posteriores y cierre

Abre Docker Desktop, sitúate en el repositorio y activa `.venv` como en la etapa 4.
Con las bases ya cargadas, basta con:

```text
docker compose up -d --wait
python -m streamlit run _05_aplicacion/app.py --server.address 127.0.0.1
```

No repitas descargas, ETL ni cargas. Para terminar, pulsa `Ctrl+C` y ejecuta:

```text
docker compose stop
deactivate
```

Omite `deactivate` si no activaste el entorno. `stop` conserva los volúmenes de Docker.
No elimines volúmenes, colecciones ni espacios. Las credenciales `root` / `nebula`
son para uso local. Las conexiones se configuran opcionalmente con `QDRANT_URL`,
`NEBULA_HOST`, `NEBULA_PORT`, `NEBULA_USER` y `NEBULA_PASSWORD`.

## 12. Ejercicios de la práctica

La [práctica](_06_practica/README.md) incluye los ejercicios de integración en Python, búsquedas,
filtros, CRUD aislado de Qdrant y consultas nGQL. El CRUD utiliza exclusivamente
`moviematch_practica`, sin modificar el catálogo principal.

El [registro de comprobaciones](_06_practica/README.md#comprobaciones-y-ensayo-del-alumno)
distingue las pruebas de cada revisión, las simulaciones y las consultas reales.
Una comprobación local no sustituye una instalación limpia en macOS o Windows.
