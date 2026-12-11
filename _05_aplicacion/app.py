"""Buscador Streamlit: python -m streamlit run _05_aplicacion/app.py."""
import streamlit as st

from _04_consultas import motor_nebula
from _04_consultas.motor_qdrant import (
    buscar_semanticamente, obtener_metadatos, obtener_peliculas,
)

st.set_page_config(
    page_title="MovieMatch · Descubre tu película",
    page_icon="🎬",
    layout="wide",
)

st.markdown("""
<style>
.block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1150px;}
.movie-hero {
  padding: 2rem 2.2rem; border-radius: 20px;
  background: linear-gradient(115deg, #20143c 0%, #45235f 54%, #98344e 100%);
  color: white; margin-bottom: 1rem;
}
.movie-hero h1 {color: #fff; font-weight: 760; margin: 0; font-size: 2.4rem;}
.movie-hero p {color: #f1dce9; font-size: 1.1rem; margin: .6rem 0 0 0;}
.movie-hero .tag {font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; color: #f9b4d2;}
</style>
""", unsafe_allow_html=True)


def titulo_con_anio(pelicula):
    titulo = str(pelicula.get("titulo", "Sin título")).strip()
    anio = pelicula.get("anio")
    if anio is None or titulo.endswith(f"({anio})"):
        return titulo
    return f"{titulo} ({anio})"


def tarjeta_pelicula(pelicula, puesto, similitud=None, apoyos=None):
    """Presenta una película y la medida correspondiente a su consulta."""
    titulo = titulo_con_anio(pelicula)
    generos = ", ".join(pelicula.get("generos", [])) or "Sin género"

    with st.container(border=True):
        cabecera, marcador = st.columns([5, 1.4], vertical_alignment="center")
        with cabecera:
            st.markdown(f"**{puesto:02d} · {titulo}**")
            st.caption(generos)
        with marcador:
            if similitud is not None:
                st.metric("Similitud", f"{similitud:.4f}")
            elif apoyos is not None:
                st.metric("Apoyos", apoyos)
        st.write(pelicula.get("sinopsis") or "Sin sinopsis disponible.")


st.markdown("""
<div class="movie-hero">
    <div class="tag">Qdrant · Embeddings · Python</div>
    <h1>🎬 MovieMatch</h1>
    <p>Encuentra películas por el significado de sus historias.</p>
</div>
""", unsafe_allow_html=True)


def mostrar_buscador():
    try:
        total, generos_catalogo, minimo, maximo = obtener_metadatos()
    except Exception:
        st.error("No se ha podido consultar el catálogo de Qdrant.")
        st.info("Comprueba que Qdrant está iniciado y que el catálogo está cargado.")
        return

    st.metric("Películas del catálogo (Qdrant)", total)
    st.subheader("¿Qué te apetece ver hoy?")
    st.caption("Describe una trama, situación o temática. No necesitas conocer el título de la película.")

    with st.form("form_buscar"):
        consulta = st.text_input(
            "Describe la película",
            placeholder="Escribe la historia de la película que buscas...",
        )
        genero_elegido = st.selectbox("Género", ["Todos"] + generos_catalogo)
        desde, hasta = None, None
        if minimo is not None and maximo is not None and minimo < maximo:
            desde, hasta = st.slider(
                "Año de estreno", min_value=minimo, max_value=maximo,
                value=(minimo, maximo), step=1,
            )
            st.caption("El intervalo completo incluye películas sin año; al acotarlo, se excluyen.")
        limite = st.slider("Número de resultados", min_value=3, max_value=15, value=5)
        enviar = st.form_submit_button(
            "🔎 Buscar películas", type="primary", use_container_width=True
        )

    if enviar:
        texto = consulta.strip()
        if not texto:
            st.warning("Escribe un texto para buscar.")
            return
        genero = None
        if genero_elegido != "Todos":
            genero = genero_elegido
        if (desde, hasta) == (minimo, maximo):
            desde, hasta = None, None

        with st.spinner("Buscando películas..."):
            try:
                resultados = buscar_semanticamente(
                    texto, genero=genero, desde=desde, hasta=hasta, limite=limite
                )
            except Exception:
                st.error("No se pudo completar la búsqueda. Comprueba que Qdrant está iniciado y cargado.")
                return

        st.caption(f"{len(resultados)} resultados · búsqueda semántica · similitud coseno")
        if resultados:
            for puesto, resultado in enumerate(resultados, 1):
                tarjeta_pelicula(resultado.payload or {}, puesto, similitud=resultado.score)
        else:
            st.info("No se encontraron películas con estos filtros. Prueba otros criterios.")
        st.caption("La similitud coseno no es una probabilidad ni un porcentaje de acierto.")


def mostrar_top():
    st.subheader("Top 10 de la comunidad")
    st.caption("Nota media · al menos 20 valoraciones por película")
    try:
        peliculas = motor_nebula.top_comunidad()
    except Exception:
        st.info("El Top 10 no está disponible. Comprueba que NebulaGraph está iniciado y cargado.")
        return
    if not peliculas:
        st.info("Todavía no hay suficientes valoraciones para elaborar la clasificación.")
    for puesto, pelicula in enumerate(peliculas, 1):
        titulo = titulo_con_anio(pelicula)
        st.markdown(f"**{puesto}. {titulo}**")
        st.caption(f"★ {pelicula['media']:.2f}/5 · {pelicula['votos']} valoraciones")


def mostrar_perfil():
    try:
        usuarios = motor_nebula.usuarios()
    except Exception:
        st.info("Los perfiles no están disponibles. Comprueba que NebulaGraph está iniciado y cargado.")
        return
    if not usuarios:
        st.info("Importa los datos del grafo para disponer de perfiles.")
        return
    usuario = st.selectbox("Tu perfil", usuarios, format_func=lambda numero: f"Usuario {numero}")
    st.caption("Perfiles anónimos de MovieLens. Se excluyen las películas que ya has valorado.")

    st.subheader("A usuarios como tú...")
    st.caption("Apoyos: usuarios similares que valoraron la película con 4 estrellas o más.")
    try:
        valoradas = motor_nebula.perfil(usuario)
        peliculas = motor_nebula.colaborativas(usuario, valoradas)
    except Exception:
        st.info("No se pudieron consultar las recomendaciones. Comprueba NebulaGraph.")
        peliculas = []
    else:
        if not peliculas:
            st.info("No hay suficientes coincidencias para recomendar películas de otros usuarios.")

    if peliculas:
        ids = [pelicula["movieId"] for pelicula in peliculas]
        try:
            detalles = obtener_peliculas(ids)
        except Exception:
            st.info("No se pudieron recuperar sinopsis y géneros. Comprueba Qdrant.")
            detalles = {}
        for puesto, pelicula in enumerate(peliculas, 1):
            detalle = detalles.get(pelicula["movieId"], {})
            pelicula["sinopsis"] = detalle.get("sinopsis")
            pelicula["generos"] = detalle.get("generos", [])
            tarjeta_pelicula(pelicula, puesto, apoyos=pelicula["apoyos"])

    st.subheader("Tus géneros favoritos")
    st.caption("Ordenados por nota media, con al menos 5 películas valoradas en cada género.")
    try:
        generos = motor_nebula.generos_favoritos(usuario)
        for genero in generos:
            etiqueta = (
                f"{genero['genero']} · {genero['media']:.2f}/5 "
                f"· {genero['peliculas']} películas valoradas"
            )
            st.progress(genero["media"] / 5, text=etiqueta)
        if not generos:
            st.info("Todavía no hay géneros con suficientes valoraciones.")
    except Exception:
        st.info("Tus géneros favoritos no están disponibles en este momento.")


seccion = st.radio(
    "Sección", ["Buscar películas", "Para ti"],
    horizontal=True, label_visibility="collapsed",
)
if seccion == "Buscar películas":
    mostrar_buscador()
    st.divider()
    mostrar_top()
else:
    mostrar_perfil()
