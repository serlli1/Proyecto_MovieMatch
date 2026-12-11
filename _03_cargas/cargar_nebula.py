"""Importa por lotes los cuatro CSV del catálogo integrado en NebulaGraph."""

import csv
import os
import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from nebula3.Config import Config
from nebula3.gclient.net import ConnectionPool

# Configuración y funciones compartidas con el motor de consultas de NebulaGraph.
ESPACIO = "moviematch"

# Ruta de los cuatro CSV generados durante el ETL.
DATOS = Path(__file__).resolve().parents[1] / "_01_datos" / "02_procesados" / "nebula"

# Número de vértices o relaciones insertados en cada lote.
TAM_LOTE = 500


# Abre una sesión de NebulaGraph y libera sus recursos al terminar.
@contextmanager
def conectar(usar_espacio=True):
    # 1. Configurar y preparar el grupo de conexiones.
    config = Config()
    config.max_connection_pool_size = 2
    config.timeout = 30000
    pool = ConnectionPool()
    sesion = None
    try:
        # 2. Conectar con el servidor y abrir una sesión.
        host = os.getenv("NEBULA_HOST", "127.0.0.1")
        puerto = int(os.getenv("NEBULA_PORT", "9669"))
        if not pool.init([(host, puerto)], config):
            raise ConnectionError("No se pudo conectar con NebulaGraph.")
        sesion = pool.get_session(
            os.getenv("NEBULA_USER", "root"), os.getenv("NEBULA_PASSWORD", "nebula")
        )
        # 3. Seleccionar el espacio cuando corresponda y entregar la sesión.
        if usar_espacio:
            ejecutar(sesion, f"USE {ESPACIO}")
        yield sesion
    finally:
        # 4. Liberar la sesión y cerrar el grupo de conexiones.
        if sesion is not None:
            sesion.release()
        pool.close()


# Ejecuta una consulta nGQL y devuelve sus filas como diccionarios.
def ejecutar(sesion, consulta):
    # 1. Ejecutar la consulta y comprobar el resultado.
    resultado = sesion.execute(consulta)
    if not resultado.is_succeeded():
        raise RuntimeError(f"NebulaGraph: {resultado.error_msg()}")
    # 2. Convertir los valores de cada fila a tipos de Python.
    filas = []
    for indice in range(resultado.row_size()):
        fila = {}
        for nombre, valor in zip(resultado.keys(), resultado.row_values(indice)):
            fila[nombre] = valor.cast_primitive()
        filas.append(fila)
    # 3. Devolver las filas obtenidas.
    return filas


# Lee los cuatro CSV generados durante el ETL.
def leer_fuentes():

    # 1. Crear un diccionario para almacenar las cuatro tablas.
    tablas = {}

    # 2. Recorrer los cuatro archivos de carga.
    for nombre in ("peliculas", "usuarios", "valoraciones", "peliculas_generos"):

        # 2.1. Construir la ruta y comprobar que existe el archivo.
        ruta = DATOS / f"{nombre}_nebula.csv"
        if not ruta.is_file():
            raise FileNotFoundError(f"Falta {ruta}. Ejecuta primero el ETL.")

        # 2.2. Leer el CSV como una lista de diccionarios.
        with ruta.open(encoding="utf-8", newline="") as archivo:
            tablas[nombre] = list(csv.DictReader(archivo))

        # 2.3. Comprobar que el archivo contiene registros.
        if not tablas[nombre]:
            raise ValueError(f"El archivo {ruta.name} está vacío.")

    return tablas


# Reintenta una consulta mientras se propagan los cambios en NebulaGraph.
def esperar(sesion, consulta):

    # Los cambios de esquema se propagan mediante los heartbeats de NebulaGraph.
    for intento in range(60):
        try:
            return ejecutar(sesion, consulta)

        except RuntimeError:

            # Propagar el error si se alcanza el último intento.
            if intento == 59:
                raise

            # Esperar un segundo antes de repetir la consulta.
            time.sleep(1)


# Registra el servidor de almacenamiento y espera a que esté disponible.
def registrar_hosts(sesion):

    # 1. Consultar los servidores de almacenamiento registrados.
    hosts = ejecutar(sesion, "SHOW HOSTS")

    # 2. Registrar el servidor storaged si todavía no existe.
    if not any(fila.get("Host") == "storaged" and fila.get("Port") == 9779 for fila in hosts):
        ejecutar(sesion, 'ADD HOSTS "storaged":9779')

    # 3. Esperar a que el servidor de almacenamiento esté ONLINE.
    for intento in range(60):
        hosts = ejecutar(sesion, "SHOW HOSTS")

        if any(fila.get("Host") == "storaged" and fila.get("Port") == 9779
               and fila.get("Status") == "ONLINE" for fila in hosts):
            return

        time.sleep(1)

    # 4. Lanzar un error si el servidor no está disponible.
    raise RuntimeError("storaged:9779 no está ONLINE. Revisa docker compose logs storaged metad.")


# Crea el espacio, los tipos de vértices y los tipos de relaciones del grafo.
def preparar_grafo(sesion):

    # 1. Crear el espacio de NebulaGraph si todavía no existe.
    esperar(sesion, f"""
        CREATE SPACE IF NOT EXISTS {ESPACIO}
        (partition_num=10, replica_factor=1, vid_type=FIXED_STRING(80))
    """)

    # 2. Seleccionar el espacio sobre el que se realizarán las operaciones.
    esperar(sesion, f"USE {ESPACIO}")

    # 3. Definir los esquemas de los vértices y las relaciones.
    esquemas = [
        "CREATE TAG IF NOT EXISTS Usuario(userId int)",
        "CREATE TAG IF NOT EXISTS Pelicula(movieId int, titulo string, anio int NULL)",
        "CREATE TAG IF NOT EXISTS Genero(nombre string)",
        "CREATE EDGE IF NOT EXISTS VALORA(puntuacion double, fecha int)",
        "CREATE EDGE IF NOT EXISTS PERTENECE_A()",
    ]

    # 4. Crear los tres tipos de vértices y los dos tipos de relaciones.
    for esquema in esquemas:
        ejecutar(sesion, esquema)

    # 5. Esperar a que los esquemas de los vértices estén disponibles.
    for etiqueta in ("Usuario", "Pelicula", "Genero"):
        esperar(sesion, f"DESCRIBE TAG {etiqueta}")

    # 6. Esperar a que los esquemas de las relaciones estén disponibles.
    for relacion in ("VALORA", "PERTENECE_A"):
        esperar(sesion, f"DESCRIBE EDGE {relacion}")


# Inserta por lotes los vértices o relaciones mediante sentencias nGQL.
def insertar_lotes(sesion, sentencia, valores):

    # 1. Dividir los registros en lotes de tamaño TAM_LOTE.
    for inicio in range(0, len(valores), TAM_LOTE):
        lote = valores[inicio:inicio + TAM_LOTE]

        # 2. Construir y ejecutar la sentencia de inserción del lote.
        esperar(sesion, sentencia + " VALUES " + ", ".join(lote))


# Construye e inserta todos los vértices y relaciones del grafo.
def importar(sesion, tablas):

    # 1. Crear los vértices de las películas.
    valores = []
    for fila in tablas["peliculas"]:

        # 1.1. Recuperar el identificador y preparar el título.
        movie_id = int(fila["movieId"])
        titulo = json.dumps(fila["titulo"], ensure_ascii=False)

        # 1.2. Convertir el año a entero o utilizar NULL si no existe.
        anio = "NULL"
        if fila["anio"]:
            anio = str(int(fila["anio"]))

        # 1.3. Construir el identificador y las propiedades del vértice.
        valores.append(f'"pelicula:{movie_id}":({movie_id}, {titulo}, {anio})')

    insertar_lotes(sesion, "INSERT VERTEX Pelicula(movieId, titulo, anio)", valores)

    # 2. Crear los vértices de los usuarios.
    valores = []
    for fila in tablas["usuarios"]:
        user_id = int(fila["userId"])
        valores.append(f'"usuario:{user_id}":({user_id})')

    insertar_lotes(sesion, "INSERT VERTEX Usuario(userId)", valores)

    # 3. Crear los vértices de los géneros.

    # 3.1. Obtener los géneros únicos.
    generos = set()
    for fila in tablas["peliculas_generos"]:
        generos.add(fila["genero"])

    # 3.2. Construir los identificadores y las propiedades de los vértices.
    valores = []
    for genero in sorted(generos):
        identificador = json.dumps("genero:" + genero, ensure_ascii=False)
        nombre = json.dumps(genero, ensure_ascii=False)
        valores.append(f"{identificador}:({nombre})")

    insertar_lotes(sesion, "INSERT VERTEX Genero(nombre)", valores)

    # 4. Crear las relaciones VALORA entre usuarios y películas.
    valores = []
    for fila in tablas["valoraciones"]:

        # 4.1. Recuperar los identificadores y convertir las propiedades.
        usuario = int(fila["userId"])
        pelicula = int(fila["movieId"])
        nota = float(fila["puntuacion"])
        fecha = int(fila["timestamp"])

        # 4.2. Construir la relación dirigida del usuario hacia la película.
        valores.append(f'"usuario:{usuario}"->"pelicula:{pelicula}":({nota}, {fecha})')

    insertar_lotes(sesion, "INSERT EDGE VALORA(puntuacion, fecha)", valores)

    # 5. Crear las relaciones PERTENECE_A entre películas y géneros.
    valores = []
    for fila in tablas["peliculas_generos"]:
        pelicula = int(fila["movieId"])
        genero = json.dumps("genero:" + fila["genero"], ensure_ascii=False)

        # Construir la relación dirigida de la película hacia el género.
        valores.append(f'"pelicula:{pelicula}"->{genero}:()')

    insertar_lotes(sesion, "INSERT EDGE PERTENECE_A()", valores)


# Coordina el proceso completo de carga de los datos en NebulaGraph.
def main():

    # 1. Leer los cuatro archivos CSV generados durante el ETL.
    tablas = leer_fuentes()

    # 2. Esperar a que los servicios de NebulaGraph estén disponibles.
    print("Esperando a Graph Service y registrando el Storage Host...", flush=True)
    limite = time.monotonic() + 120

    # Reintentar el arranque; la importación queda fuera de este bucle.
    while True:
        try:

            # 2.1. Establecer una sesión y registrar el servidor de almacenamiento.
            with conectar(usar_espacio=False) as sesion:
                registrar_hosts(sesion)

            break

        except Exception:

            # 2.2. Comprobar el límite temporal antes de volver a intentarlo.
            if time.monotonic() >= limite:
                raise

            time.sleep(2)

    print("Storage Host storaged:9779 registrado y ONLINE.")

    # 3. Establecer una sesión con NebulaGraph.
    with conectar(usar_espacio=False) as sesion:

        # 3.1. Crear el espacio y los esquemas del grafo.
        preparar_grafo(sesion)

        # 3.2. Insertar los vértices y las relaciones.
        importar(sesion, tablas)

    # 4. Mostrar el resumen de los registros importados.
    print(
        f"Grafo preparado: {len(tablas['peliculas'])} películas, "
        f"{len(tablas['usuarios'])} usuarios, {len(tablas['valoraciones'])} valoraciones "
        f"y {len(tablas['peliculas_generos'])} relaciones película–género importadas."
    )


# Ejecutar el proceso de carga y gestionar los posibles errores.
if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)