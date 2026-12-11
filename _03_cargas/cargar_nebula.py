"""Importa por lotes los cuatro CSV del catálogo integrado en NebulaGraph."""
import csv
import json
import sys
import time
from pathlib import Path

from _04_consultas.motor_nebula import ESPACIO, conectar, ejecutar

DATOS = Path(__file__).resolve().parents[1] / "_01_datos" / "02_procesados" / "nebula"
TAM_LOTE = 500


def leer_fuentes():
    tablas = {}
    for nombre in ("peliculas", "usuarios", "valoraciones", "peliculas_generos"):
        ruta = DATOS / f"{nombre}_nebula.csv"
        if not ruta.is_file():
            raise FileNotFoundError(f"Falta {ruta}. Ejecuta primero el ETL.")
        with ruta.open(encoding="utf-8", newline="") as archivo:
            tablas[nombre] = list(csv.DictReader(archivo))
        if not tablas[nombre]:
            raise ValueError(f"El archivo {ruta.name} está vacío.")
    return tablas


def esperar(sesion, consulta):
    # Los cambios de esquema se propagan mediante los heartbeats de NebulaGraph.
    for intento in range(60):
        try:
            return ejecutar(sesion, consulta)
        except RuntimeError:
            if intento == 59:
                raise
            time.sleep(1)


def registrar_hosts(sesion):
    hosts = ejecutar(sesion, "SHOW HOSTS")
    if not any(fila.get("Host") == "storaged" and fila.get("Port") == 9779 for fila in hosts):
        ejecutar(sesion, 'ADD HOSTS "storaged":9779')
    for intento in range(60):
        hosts = ejecutar(sesion, "SHOW HOSTS")
        if any(fila.get("Host") == "storaged" and fila.get("Port") == 9779
               and fila.get("Status") == "ONLINE" for fila in hosts):
            return
        time.sleep(1)
    raise RuntimeError("storaged:9779 no está ONLINE. Revisa docker compose logs storaged metad.")


def preparar_grafo(sesion):
    esperar(sesion, f"""
        CREATE SPACE IF NOT EXISTS {ESPACIO}
        (partition_num=10, replica_factor=1, vid_type=FIXED_STRING(80))
    """)
    esperar(sesion, f"USE {ESPACIO}")
    esquemas = [
        "CREATE TAG IF NOT EXISTS Usuario(userId int)",
        "CREATE TAG IF NOT EXISTS Pelicula(movieId int, titulo string, anio int NULL)",
        "CREATE TAG IF NOT EXISTS Genero(nombre string)",
        "CREATE EDGE IF NOT EXISTS VALORA(puntuacion double, fecha int)",
        "CREATE EDGE IF NOT EXISTS PERTENECE_A()",
    ]
    for esquema in esquemas:
        ejecutar(sesion, esquema)
    for etiqueta in ("Usuario", "Pelicula", "Genero"):
        esperar(sesion, f"DESCRIBE TAG {etiqueta}")
    for relacion in ("VALORA", "PERTENECE_A"):
        esperar(sesion, f"DESCRIBE EDGE {relacion}")


def insertar_lotes(sesion, sentencia, valores):
    for inicio in range(0, len(valores), TAM_LOTE):
        lote = valores[inicio:inicio + TAM_LOTE]
        esperar(sesion, sentencia + " VALUES " + ", ".join(lote))


def importar(sesion, tablas):
    valores = []
    for fila in tablas["peliculas"]:
        movie_id = int(fila["movieId"])
        titulo = json.dumps(fila["titulo"], ensure_ascii=False)
        anio = "NULL"
        if fila["anio"]:
            anio = str(int(fila["anio"]))
        valores.append(f'"pelicula:{movie_id}":({movie_id}, {titulo}, {anio})')
    insertar_lotes(sesion, "INSERT VERTEX Pelicula(movieId, titulo, anio)", valores)

    valores = []
    for fila in tablas["usuarios"]:
        user_id = int(fila["userId"])
        valores.append(f'"usuario:{user_id}":({user_id})')
    insertar_lotes(sesion, "INSERT VERTEX Usuario(userId)", valores)

    generos = set()
    for fila in tablas["peliculas_generos"]:
        generos.add(fila["genero"])
    valores = []
    for genero in sorted(generos):
        identificador = json.dumps("genero:" + genero, ensure_ascii=False)
        nombre = json.dumps(genero, ensure_ascii=False)
        valores.append(f"{identificador}:({nombre})")
    insertar_lotes(sesion, "INSERT VERTEX Genero(nombre)", valores)

    valores = []
    for fila in tablas["valoraciones"]:
        usuario = int(fila["userId"])
        pelicula = int(fila["movieId"])
        nota = float(fila["puntuacion"])
        fecha = int(fila["timestamp"])
        valores.append(f'"usuario:{usuario}"->"pelicula:{pelicula}":({nota}, {fecha})')
    insertar_lotes(sesion, "INSERT EDGE VALORA(puntuacion, fecha)", valores)

    valores = []
    for fila in tablas["peliculas_generos"]:
        pelicula = int(fila["movieId"])
        genero = json.dumps("genero:" + fila["genero"], ensure_ascii=False)
        valores.append(f'"pelicula:{pelicula}"->{genero}:()')
    insertar_lotes(sesion, "INSERT EDGE PERTENECE_A()", valores)


def main():
    tablas = leer_fuentes()
    print("Esperando a Graph Service y registrando el Storage Host...", flush=True)
    limite = time.monotonic() + 120
    # Reintentar el arranque; la importación queda fuera de este bucle.
    while True:
        try:
            with conectar(usar_espacio=False) as sesion:
                registrar_hosts(sesion)
            break
        except Exception:
            if time.monotonic() >= limite:
                raise
            time.sleep(2)
    print("Storage Host storaged:9779 registrado y ONLINE.")
    with conectar(usar_espacio=False) as sesion:
        preparar_grafo(sesion)
        importar(sesion, tablas)
    print(
        f"Grafo preparado: {len(tablas['peliculas'])} películas, "
        f"{len(tablas['usuarios'])} usuarios, {len(tablas['valoraciones'])} valoraciones "
        f"y {len(tablas['peliculas_generos'])} relaciones película–género importadas."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
