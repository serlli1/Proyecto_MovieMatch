"""Importa por lotes los cuatro CSV del catálogo integrado en NebulaGraph."""

import csv
import os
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


# Establece una conexión con NebulaGraph y devuelve el pool y la sesión.
def conectar(usar_espacio=True):

    # 1. Configurar el grupo de conexiones.
    config = Config()
    config.max_connection_pool_size = 2
    config.timeout = 30000

    host = os.getenv("NEBULA_HOST", "127.0.0.1")
    puerto = int(os.getenv("NEBULA_PORT", "9669"))
    usuario = os.getenv("NEBULA_USER", "root")
    contrasena = os.getenv("NEBULA_PASSWORD", "nebula")

    # 2. Conectar con el servidor y abrir una sesión.
    pool = ConnectionPool()
    sesion = None

    try:
        if not pool.init([(host, puerto)], config):
            raise ConnectionError("No se pudo conectar con NebulaGraph.")

        sesion = pool.get_session(usuario, contrasena)

        # 3. Seleccionar el espacio cuando corresponda.
        if usar_espacio:
            ejecutar(sesion, f"USE {ESPACIO}")

        return pool, sesion

    # 4. Liberar los recursos si falla la conexión.
    except Exception:
        try:
            if sesion is not None:
                sesion.release()
        finally:
            pool.close()
        raise


# Ejecuta una consulta nGQL y devuelve sus filas como diccionarios.
def ejecutar(sesion, consulta):

    # 1. Ejecutar la consulta y comprobar el resultado.
    resultado = sesion.execute(consulta)
    if not resultado.is_succeeded():
        raise RuntimeError(f"NebulaGraph: {resultado.error_msg()}")

    # 2. Convertir los resultados a tipos de Python.
    filas = []
    for indice in range(resultado.row_size()):
        fila = {}
        for nombre, valor in zip(resultado.keys(), resultado.row_values(indice)):
            fila[nombre] = valor.cast_primitive()
        filas.append(fila)

    return filas


# Lee los cuatro CSV generados durante el ETL.
def leer_fuentes():

    # 1. Crear un diccionario para almacenar las cuatro tablas.
    tablas = {}

    # 2. Leer los cuatro archivos de carga.
    for nombre in ("peliculas", "usuarios", "valoraciones", "peliculas_generos"):
        ruta = DATOS / f"{nombre}_nebula.csv"
        archivo = ruta.open(encoding="utf-8", newline="")
        tablas[nombre] = list(csv.DictReader(archivo))
        archivo.close()

    return tablas


# Registra el servidor de almacenamiento si todavía no existe.
def registrar_hosts(sesion):

    # 1. Comprobar si el servidor ya está registrado.
    hosts = ejecutar(sesion, "SHOW HOSTS")
    registrado = False

    for fila in hosts:
        if fila["Host"] == "storaged" and fila["Port"] == 9779:
            registrado = True
            if fila["Status"] == "ONLINE":
                return

    # 2. Registrar el servidor de almacenamiento si es necesario.
    if not registrado:
        ejecutar(sesion, 'ADD HOSTS "storaged":9779')

    # 3. Esperar y comprobar que el servidor está disponible.
    time.sleep(5)

    hosts = ejecutar(sesion, "SHOW HOSTS")
    for fila in hosts:
        if fila["Host"] == "storaged" and fila["Port"] == 9779:
            if fila["Status"] == "ONLINE":
                return

    raise RuntimeError("El servidor storaged:9779 no está ONLINE.")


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
    ejecutar(sesion, "CREATE EDGE IF NOT EXISTS VALORA(puntuacion double, fecha int)")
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
def importar(sesion, tablas):

    # 1. Crear los vértices de las películas.
    valores = []
    for fila in tablas["peliculas"]:

        movie_id = int(fila["movieId"])
        titulo = json.dumps(fila["titulo"], ensure_ascii=False)

        # Convertir el año a entero o utilizar NULL si no existe.
        anio = "NULL"
        if fila["anio"]:
            anio = str(int(fila["anio"]))

        valores.append(f'"pelicula:{movie_id}":({movie_id}, {titulo}, {anio})')

    insertar_lotes(sesion, "INSERT VERTEX Pelicula(movieId, titulo, anio)", valores)

    # 2. Crear los vértices de los usuarios.
    valores = []
    for fila in tablas["usuarios"]:
        user_id = int(fila["userId"])
        valores.append(f'"usuario:{user_id}":({user_id})')

    insertar_lotes(sesion, "INSERT VERTEX Usuario(userId)", valores)

    # 3. Crear los vértices de los géneros.
    generos = set()
    for fila in tablas["peliculas_generos"]:
        generos.add(fila["genero"])

    valores = []
    for genero in sorted(generos):
        identificador = json.dumps("genero:" + genero, ensure_ascii=False)
        nombre = json.dumps(genero, ensure_ascii=False)
        valores.append(f"{identificador}:({nombre})")

    insertar_lotes(sesion, "INSERT VERTEX Genero(nombre)", valores)

    # 4. Crear las relaciones VALORA entre usuarios y películas.
    valores = []
    for fila in tablas["valoraciones"]:
        usuario = int(fila["userId"])
        pelicula = int(fila["movieId"])
        nota = float(fila["puntuacion"])
        fecha = int(fila["timestamp"])

        valores.append(f'"usuario:{usuario}"->"pelicula:{pelicula}":({nota}, {fecha})')

    insertar_lotes(sesion, "INSERT EDGE VALORA(puntuacion, fecha)", valores)

    # 5. Crear las relaciones PERTENECE_A entre películas y géneros.
    valores = []
    for fila in tablas["peliculas_generos"]:
        pelicula = int(fila["movieId"])
        genero = json.dumps("genero:" + fila["genero"], ensure_ascii=False)

        valores.append(f'"pelicula:{pelicula}"->{genero}:()')

    insertar_lotes(sesion, "INSERT EDGE PERTENECE_A()", valores)


# Coordina el proceso completo de carga de los datos en NebulaGraph.
def main():

    # 1. Leer los cuatro archivos CSV generados durante el ETL.
    tablas = leer_fuentes()

    # 2. Establecer una sesión con NebulaGraph.
    pool, sesion = conectar(usar_espacio=False)

    try:
        # 2.1. Registrar el servidor de almacenamiento.
        registrar_hosts(sesion)

        # 2.2. Crear el espacio y los esquemas del grafo.
        preparar_grafo(sesion)

        # 2.3. Insertar los vértices y las relaciones.
        importar(sesion, tablas)

    finally:
        # 2.4. Liberar la sesión y cerrar las conexiones.
        try:
            sesion.release()
        finally:
            pool.close()

    # 3. Mostrar el resumen de los registros importados.
    print(
        f"Grafo preparado: {len(tablas['peliculas'])} películas, "
        f"{len(tablas['usuarios'])} usuarios, "
        f"{len(tablas['valoraciones'])} valoraciones y "
        f"{len(tablas['peliculas_generos'])} relaciones "
        "película–género importadas."
    )


# Ejecutar el proceso de carga y gestionar los posibles errores.
if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)