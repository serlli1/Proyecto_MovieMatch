"""Importa por lotes los cuatro CSV del catálogo integrado en NebulaGraph."""

import csv
import json
import sys
import time
from pathlib import Path

from nebula3.Config import Config
from nebula3.gclient.net import ConnectionPool

# Configuración de NebulaGraph.
ESPACIO = "moviematch"

# Ruta de los cuatro CSV generados durante el ETL.
DATOS = Path(__file__).resolve().parents[1] / "_01_datos" / "02_procesados" / "nebula"

# Número de vértices o relaciones insertados en cada lote.
TAM_LOTE = 500


# Establece una conexión con NebulaGraph.
def conectar(usar_espacio=True):

    # 1. Configurar las conexiones.
    config = Config()
    config.max_connection_pool_size = 1
    config.timeout = 30000

    # 2. Conectar con el servidor.
    pool = ConnectionPool()
    if not pool.init([("127.0.0.1", 9669)], config):
        raise ConnectionError("No se pudo conectar con NebulaGraph.")

    # 3. Abrir una sesión.
    sesion = pool.get_session("root", "nebula")

    # 4. Seleccionar el espacio cuando corresponda.
    if usar_espacio:
        ejecutar(sesion, f"USE {ESPACIO}")

    return pool, sesion


# Ejecuta una consulta nGQL y devuelve sus filas como diccionarios.
def ejecutar(sesion, consulta):

    # 1. Ejecutar la consulta.
    resultado = sesion.execute(consulta)

    # 2. Comprobar que la consulta se ha ejecutado correctamente.
    if not resultado.is_succeeded():
        raise RuntimeError(f"NebulaGraph: {resultado.error_msg()}")

    # 3. Devolver los resultados como una lista de diccionarios.
    return resultado.as_primitive()


# Lee los cuatro CSV generados durante el ETL.
def leer_csvs():

    # 1. Crear un diccionario para almacenar los datos de los cuatro CSV.
    csvs = {}

    # 2. Leer los cuatro archivos de carga.
    for nombre in ("peliculas", "usuarios", "valoraciones", "peliculas_generos"):
        ruta = DATOS / f"{nombre}_nebula.csv"
        archivo = ruta.open(encoding="utf-8", newline="")
        csvs[nombre] = list(csv.DictReader(archivo))
        archivo.close()

    return csvs


# Registra el servidor de almacenamiento y comprueba su disponibilidad.
def registrar_host(sesion):

    # 1. Consultar el servidor de almacenamiento.
    host = ejecutar(sesion, "SHOW HOSTS")

    # 2. Registrar el servidor si no existe.
    if not host:
        ejecutar(sesion, 'ADD HOSTS "storaged":9779')
        time.sleep(5)
        host = ejecutar(sesion, "SHOW HOSTS")

    # 3. Comprobar que el servidor está disponible.
    if not host or host[0]["Status"] != "ONLINE":
        raise RuntimeError("El servidor de almacenamiento no está ONLINE.")


# Crea el espacio, los tipos de vértices y los tipos de relaciones.
def preparar_grafo(sesion):

    # 1. Crear el espacio de NebulaGraph.
    ejecutar(sesion, f"""
        CREATE SPACE IF NOT EXISTS {ESPACIO}
        (partition_num=10, replica_factor=1, vid_type=FIXED_STRING(80))
    """)
    time.sleep(5)

    # 2. Seleccionar el espacio.
    ejecutar(sesion, f"USE {ESPACIO}")

    # 3. Crear los tres tipos de vértices.
    ejecutar(sesion, "CREATE TAG IF NOT EXISTS Usuario(userId int)")
    ejecutar(sesion, "CREATE TAG IF NOT EXISTS Pelicula(movieId int, titulo string, anio int NULL)")
    ejecutar(sesion, "CREATE TAG IF NOT EXISTS Genero(nombre string)")

    # 4. Crear los dos tipos de relaciones.
    ejecutar(sesion, "CREATE EDGE IF NOT EXISTS VALORA(puntuacion double)")
    ejecutar(sesion, "CREATE EDGE IF NOT EXISTS PERTENECE_A()")

    # 5. Esperar a que los esquemas estén disponibles.
    time.sleep(5)


# Inserta por lotes los vértices o relaciones mediante sentencias nGQL.
def insertar_lotes(sesion, sentencia, valores):

    # 1. Dividir los registros en lotes.
    for inicio in range(0, len(valores), TAM_LOTE):
        lote = valores[inicio:inicio + TAM_LOTE]

        # 2. Construir y ejecutar la sentencia de inserción.
        ejecutar(sesion, sentencia + " VALUES " + ", ".join(lote))


# Construye e inserta todos los vértices y relaciones del grafo.
def importar(sesion, csvs):

    # 1. Crear los vértices de las películas.
    datos_peliculas = []
    for fila in csvs["peliculas"]:
        movie_id = fila["movieId"]
        titulo = json.dumps(fila["titulo"], ensure_ascii=False)
        anio = fila["anio"] or "NULL"

        datos_peliculas.append(f'"pelicula:{movie_id}":({movie_id}, {titulo}, {anio})')

    insertar_lotes(sesion, "INSERT VERTEX Pelicula(movieId, titulo, anio)", datos_peliculas)

    # 2. Crear los vértices de los usuarios.
    datos_usuarios = []
    for fila in csvs["usuarios"]:
        user_id = fila["userId"]

        datos_usuarios.append(f'"usuario:{user_id}":({user_id})')

    insertar_lotes(sesion, "INSERT VERTEX Usuario(userId)", datos_usuarios)

    # 3. Crear los vértices de los géneros.
    generos = set()
    for fila in csvs["peliculas_generos"]:
        generos.add(fila["genero"])

    datos_generos = []
    for genero in generos:
        identificador = json.dumps(f"genero:{genero}", ensure_ascii=False)
        nombre = json.dumps(genero, ensure_ascii=False)

        datos_generos.append(f"{identificador}:({nombre})")

    insertar_lotes(sesion, "INSERT VERTEX Genero(nombre)", datos_generos)

    # 4. Crear las relaciones VALORA entre usuarios y películas.
    datos_valoraciones = []
    for fila in csvs["valoraciones"]:
        usuario = fila["userId"]
        pelicula = fila["movieId"]
        nota = fila["puntuacion"]

        datos_valoraciones.append(f'"usuario:{usuario}"->"pelicula:{pelicula}":({nota})')

    insertar_lotes(sesion, "INSERT EDGE VALORA(puntuacion)", datos_valoraciones)

    # 5. Crear las relaciones PERTENECE_A entre películas y géneros.
    datos_peliculas_generos = []
    for fila in csvs["peliculas_generos"]:
        pelicula = fila["movieId"]
        genero = json.dumps(f'genero:{fila["genero"]}', ensure_ascii=False)

        datos_peliculas_generos.append(f'"pelicula:{pelicula}"->{genero}:()')

    insertar_lotes(sesion, "INSERT EDGE PERTENECE_A()", datos_peliculas_generos)


# Coordina el proceso completo de carga de los datos en NebulaGraph.
def main():

    # 1. Leer los cuatro archivos CSV generados durante el ETL.
    csvs = leer_csvs()

    # 2. Establecer una sesión con NebulaGraph.
    pool, sesion = conectar(usar_espacio=False)

    try:
        # 2.1. Registrar el servidor de almacenamiento.
        registrar_host(sesion)

        # 2.2. Crear el espacio y los esquemas del grafo.
        preparar_grafo(sesion)

        # 2.3. Insertar los vértices y las relaciones.
        importar(sesion, csvs)

    finally:
        # 2.4. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 3. Mostrar el resumen de los registros importados.
    print(
        f"Grafo preparado: {len(csvs['peliculas'])} películas, "
        f"{len(csvs['usuarios'])} usuarios, "
        f"{len(csvs['valoraciones'])} valoraciones y "
        f"{len(csvs['peliculas_generos'])} relaciones "
        "película–género importadas."
    )


# Ejecutar el proceso de carga y gestionar los posibles errores.
if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)