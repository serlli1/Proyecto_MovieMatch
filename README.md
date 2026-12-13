# MovieMatch 🎬

MovieMatch es un proyecto desarrollado por Sergi Muñoz Aguiló y Sergio Ramírez Ricoy para la asignatura **Agregación y Presentación de Datos en IoT** del Máster en Ingeniería de Telecomunicación de la Universidad de Sevilla. Su objetivo es explorar la persistencia políglota mediante la integración de bases de datos vectoriales y de grafos en una aplicación de búsqueda y recomendación de películas.

El proyecto integra los datos de MovieLens y TMDB mediante un proceso ETL desarrollado en Python. Utiliza **Qdrant** para realizar búsquedas semánticas a partir de embeddings generados con el modelo multilingüe E5 y **NebulaGraph** para obtener recomendaciones personalizadas, clasificaciones y preferencias de los usuarios a partir de sus valoraciones. Ambas bases de datos se despliegan mediante Docker Compose y sus resultados se integran en una única interfaz web desarrollada con Streamlit.

## Documentación

Las instrucciones de instalación, configuración, carga de datos y ejecución de MovieMatch en macOS, Windows y Linux, junto con los ejercicios prácticos, se encuentran en el [guion de la práctica](_06_practica/Guion_Practica.pdf).

La [presentación del proyecto](_06_practica/Presentacion_MovieMatch.pdf) recoge los fundamentos teóricos, la arquitectura y las principales decisiones de implementación.
