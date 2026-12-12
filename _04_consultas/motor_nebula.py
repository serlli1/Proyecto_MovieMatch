"""Consultas de perfiles y recomendaciones ejecutadas en NebulaGraph."""

from _03_cargas.cargar_nebula import conectar, ejecutar


# Obtiene los identificadores de todos los usuarios del grafo.
def usuarios():

    # 1. Conectar con NebulaGraph.
    pool, sesion = conectar()

    try:
        # 2. Consultar todos los usuarios y ordenarlos por su identificador.
        usuarios_recuperados = ejecutar(sesion, """
            MATCH (u:Usuario)
            RETURN u.Usuario.userId AS userId
            ORDER BY userId
        """)

    finally:
        # 3. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 4. Devolver una lista con los identificadores de los usuarios.
    return [usuario["userId"] for usuario in usuarios_recuperados]


# Obtiene todas las películas valoradas por un usuario.
def perfil(user_id):

    # 1. Conectar con NebulaGraph.
    pool, sesion = conectar()

    try:
        # 2. Consultar las películas valoradas por el usuario.
        # Ordenar las películas de mayor a menor puntuación.
        peliculas_valoradas = ejecutar(sesion, f"""
            MATCH (u:Usuario)-[v:VALORA]->(p:Pelicula)
            WHERE id(u) == "usuario:{int(user_id)}"
            RETURN p.Pelicula.movieId AS movieId,
                   p.Pelicula.titulo AS titulo,
                   v.puntuacion AS puntuacion
            ORDER BY puntuacion DESC, movieId
        """)

    finally:
        # 3. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 4. Devolver las películas valoradas.
    return peliculas_valoradas


# Obtiene las diez películas mejor valoradas por la comunidad.
def top_comunidad():

    # 1. Conectar con NebulaGraph.
    pool, sesion = conectar()

    try:
        # 2. Calcular la puntuación media y el número de valoraciones
        # de cada película.
        # Considerar únicamente películas con al menos 20 valoraciones.
        peliculas_top = ejecutar(sesion, """
            MATCH (:Usuario)-[v:VALORA]->(p:Pelicula)
            WITH p, avg(v.puntuacion) AS media, count(v) AS votos
            WHERE votos >= 20
            RETURN p.Pelicula.movieId AS movieId,
                   p.Pelicula.titulo AS titulo,
                   p.Pelicula.anio AS anio,
                   media,
                   votos
            ORDER BY media DESC, votos DESC, movieId
            LIMIT 10
        """)

    finally:
        # 3. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 4. Devolver las diez películas mejor valoradas.
    return peliculas_top


# Recomienda películas a partir de los gustos de usuarios similares.
def colaborativas(user_id, valoradas):

    # 1. Obtener los identificadores de las películas ya valoradas.
    # Estas películas no deben aparecer en las recomendaciones.
    peliculas_excluidas = [
        pelicula["movieId"] for pelicula in valoradas
    ]

    # 2. Conectar con NebulaGraph.
    pool, sesion = conectar()

    try:
        # 3. Buscar usuarios con gustos similares.
        # Considerar favoritas las películas con puntuación igual o superior a 4.
        # Exigir al menos tres películas favoritas en común.
        # Seleccionar como máximo los 30 usuarios con más coincidencias.
        usuarios_similares = ejecutar(sesion, f"""
            MATCH (u:Usuario)-[a:VALORA]->(comun:Pelicula)
                  <-[b:VALORA]-(vecino:Usuario)
            WHERE id(u) == "usuario:{int(user_id)}"
                  AND id(vecino) != id(u)
                  AND a.puntuacion >= 4
                  AND b.puntuacion >= 4
            WITH vecino, count(DISTINCT comun) AS coincidencias
            WHERE coincidencias >= 3
            RETURN id(vecino) AS vid,
                   coincidencias
            ORDER BY coincidencias DESC, vid
            LIMIT 30
        """)

        # 4. Terminar si no existen usuarios similares.
        if not usuarios_similares:
            return []

        # 5. Obtener los identificadores de los usuarios similares.
        ids_vecinos = [
            usuario["vid"] for usuario in usuarios_similares
        ]

        # 6. Buscar películas valoradas positivamente por los usuarios similares.
        # Excluir las películas que el usuario ya ha valorado.
        # Cada usuario similar cuenta como un apoyo.
        # Seleccionar las cinco películas con más apoyos.
        peliculas_recomendadas = ejecutar(sesion, f"""
            MATCH (u:Usuario)-[v:VALORA]->(p:Pelicula)
            WHERE id(u) IN {ids_vecinos}
                  AND v.puntuacion >= 4
                  AND NOT p.Pelicula.movieId IN {peliculas_excluidas}
            RETURN p.Pelicula.movieId AS movieId,
                   p.Pelicula.titulo AS titulo,
                   p.Pelicula.anio AS anio,
                   count(DISTINCT u) AS apoyos,
                   avg(v.puntuacion) AS media
            ORDER BY apoyos DESC, media DESC, movieId
            LIMIT 5
        """)

    finally:
        # 7. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 8. Devolver las películas recomendadas.
    return peliculas_recomendadas


# Obtiene los cinco géneros favoritos de un usuario.
def generos_favoritos(user_id):

    # 1. Conectar con NebulaGraph.
    pool, sesion = conectar()

    try:
        # 2. Calcular la puntuación media del usuario para cada género.
        # Considerar únicamente géneros con al menos cinco películas valoradas.
        generos = ejecutar(sesion, f"""
            MATCH (u:Usuario)-[v:VALORA]->(:Pelicula)
                  -[:PERTENECE_A]->(g:Genero)
            WHERE id(u) == "usuario:{int(user_id)}"
            WITH g, count(v) AS peliculas,
                    avg(v.puntuacion) AS media
            WHERE peliculas >= 5
            RETURN g.Genero.nombre AS genero,
                   peliculas,
                   media
            ORDER BY media DESC, peliculas DESC, genero
            LIMIT 5
        """)

    finally:
        # 3. Liberar la sesión y cerrar las conexiones.
        sesion.release()
        pool.close()

    # 4. Devolver los cinco géneros favoritos.
    return generos