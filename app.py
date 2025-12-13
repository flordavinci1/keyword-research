import streamlit as st
import requests
import urllib.parse
import re
import pandas as pd
from pytrends.request import TrendReq # Importación de pytrends

# --- Configuración de la Página ---
st.set_page_config(page_title="Keyword Explorer Educativo (completo)", layout="wide") # Cambiado a 'wide' para los gráficos
st.title("🔍 Flor de Research - Un Keyword Explorer Educativo")
st.write("Explorá ideas de palabras clave, descubrí intención de búsqueda y agrupá por tema para crear mejores contenidos.")

# --- Selección de país e idioma ---
st.sidebar.header("🌎 Configuración de búsqueda")
pais = st.sidebar.selectbox("Seleccioná un país:", ["Argentina", "España", "México", "Chile", "Colombia", "Estados Unidos", "Global"])
idioma = st.sidebar.selectbox("Seleccioná un idioma:", ["es", "en", "pt"])

# Mapeo simple para códigos de país que usa Google/pytrends
pais_cod = {
    "Argentina": "AR",
    "España": "ES",
    "México": "MX",
    "Chile": "CL",
    "Colombia": "CO",
    "Estados Unidos": "US",
    "Global": "" # "" representa Global o "ALL" en pytrends
}
gl = pais_cod.get(pais, "AR") # Para Google Suggest
geo = pais_cod.get(pais, "AR") # Para PyTrends
hl = idioma # Para Google Suggest y PyTrends

query = st.text_input("🔡 Ingresá una palabra clave o tema:", placeholder="Ej: compostaje urbano")

# Función: Clasificación de intención refinada
def clasificar_intencion(palabra):
    palabra_lower = palabra.lower()
    
    # 1️⃣ Informacional
    patrones_info = [
        r"^(qué|cómo|por qué|para qué|quién|cuándo|dónde|significado de|tipos de|beneficios de|ejemplo de|tutorial|guía|explicación|definición|historia de)"
    ]
    if any(re.match(p, palabra_lower) for p in patrones_info):
        return "📘 Informacional"
    
    # 2️⃣ Comercial / Transaccional
    keywords_comercial = [
        "comprar", "precio", "mejor", "oferta", "descuento", "envío", "suscripción",
        "opiniones", "reseña", "reserva", "cupon", "promoción", "barato", "barata", "servicio"
    ]
    if any(k in palabra_lower for k in keywords_comercial):
        return "🛒 Comercial / Transaccional"
    
    # 3️⃣ Navegacional
    keywords_navegacional = [
        "facebook", "instagram", "youtube", "mercadolibre", "wikipedia",
        ".com", ".ar", "login", "oficial", "portal"
    ]
    if any(k in palabra_lower for k in keywords_navegacional):
        return "🧭 Navegacional"
    
    # 4️⃣ Predeterminado
    return "📘 Informacional"


if query:
    st.markdown(f"## Resultados para: **{query}**")
    sugerencias_totales = []

    # --- Contenedor para las 3 extracciones de datos (Google, YouTube, Wikipedia) ---
    col1, col2, col3 = st.columns(3)

    # Sección 1: Sugerencias de Google (Columna 1)
    with col1:
        st.subheader("📚 Sugerencias desde Google")
        try:
            google_url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote(query)}&hl={hl}&gl={gl}"
            r = requests.get(google_url)
            google_suggestions = r.json()[1]
            sugerencias_totales.extend(google_suggestions)
            if google_suggestions:
                for s in google_suggestions:
                    st.markdown(f"- {s}")
            else:
                st.info("No se encontraron sugerencias.")
        except Exception as e:
            st.error(f"Error al obtener sugerencias de Google: {e}")

    # Sección 2: Sugerencias de YouTube (Columna 2)
    with col2:
        st.subheader("🎥 Sugerencias desde YouTube")
        try:
            yt_url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q={urllib.parse.quote(query)}&hl={hl}&gl={gl}"
            r = requests.get(yt_url)
            yt_suggestions = r.json()[1]
            sugerencias_totales.extend(yt_suggestions)
            if yt_suggestions:
                for s in yt_suggestions:
                    st.markdown(f"- {s}")
            else:
                st.info("No se encontraron sugerencias en YouTube.")
        except Exception as e:
            st.error(f"Error al obtener sugerencias de YouTube: {e}")

    # Sección 3: Wikipedia (Columna 3)
    with col3:
        st.subheader("📖 Temas y Entidades (Wikipedia)")
        try:
            wiki_api = "https://es.wikipedia.org/w/api.php"
            params = {
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": query,
                "srlimit": 5
            }
            r = requests.get(wiki_api, params=params)
            results = r.json()["query"]["search"]
            if results:
                for result in results:
                    title = result["title"]
                    # Limitamos el snippet para mantener la limpieza
                    snippet = result["snippet"]
                    st.markdown(f"🔗 [{title}](https://es.wikipedia.org/wiki/{title.replace(' ', '_')})")
                
            else:
                st.info("No se encontraron temas en Wikipedia.")
        except Exception as e:
            st.error(f"Error al consultar Wikipedia: {e}")

    # --- Sección 4: Data de Google Trends (Volumen Relativo y Relacionados) ---
    st.markdown("---")
    st.header("📈 Análisis de Popularidad (Google Trends)")
    st.info(
        "**Volumen Relativo (0-100):** Este dato muestra la popularidad de la palabra clave a lo largo del tiempo, NO el volumen de búsqueda absoluto."
    )
    
    try:
        pytrends = TrendReq(hl=hl, tz=360) # Inicializar PyTrends con el idioma seleccionado
        kw_list = [query]
        
        # 4.1 Gráfico de Interés a lo largo del tiempo
        pytrends.build_payload(kw_list, cat=0, timeframe='today 12-m', geo=geo)
        interest_over_time_df = pytrends.interest_over_time()
        
        if not interest_over_time_df.empty and query in interest_over_time_df.columns:
            st.subheader(f"Tendencia de Búsqueda de '{query}' ({pais})")
            # Usar la columna 'date' como índice si no lo es, y graficar la columna del query
            st.line_chart(interest_over_time_df[[query]])
        else:
            st.warning("No hay suficientes datos de tendencia disponibles para generar el gráfico.")

        # 4.2 Palabras Clave y Temas Relacionados (Similares y Lematizados)
        st.subheader("Palabras Clave Similares y Temas Emergentes")
        related_data = pytrends.related_queries()
        
        if related_data and query in related_data and related_data[query]:
            col_top, col_rising = st.columns(2)
            
            # Consultas Populares (Similares y Lematizadas)
            with col_top:
                st.markdown("**1. Consultas Populares (TOP)**")
                df_top = related_data[query]['top']
                if df_top is not None:
                    # Agregamos la clasificación de intención a estas palabras
                    df_top['Intención'] = df_top['query'].apply(clasificar_intencion)
                    # Convertir a DataFrame y mostrar solo las que nos interesan
                    df_top_display = df_top[['query', 'value', 'Intención']].rename(
                        columns={'query': 'Palabra Clave', 'value': 'Índice de Popularidad'}
                    )
                    st.dataframe(df_top_display, use_container_width=True)
                else:
                    st.info("No hay consultas populares disponibles.")

            # Temas Emergentes (Breakout)
            with col_rising:
                st.markdown("**2. Temas Emergentes (RISING)**")
                df_rising = related_data[query]['rising']
                if df_rising is not None:
                    # Agregamos la clasificación de intención a estas palabras
                    df_rising['Intención'] = df_rising['query'].apply(clasificar_intencion)
                    df_rising_display = df_rising[['query', 'value', 'Intención']].rename(
                        columns={'query': 'Palabra Clave', 'value': 'Potencial de Crecimiento'}
                    )
                    st.dataframe(df_rising_display, use_container_width=True)
                else:
                    st.info("No hay temas emergentes disponibles.")
        else:
            st.warning("No se encontraron consultas o temas relacionados en Google Trends.")

    except Exception as e:
        st.error(f"Ocurrió un error al procesar Google Trends: {e}")
        st.warning("Asegúrate de que la palabra clave no sea demasiado genérica o regional. Intenta con un plazo mayor o un país diferente.")


    # --- Sección 5: Clasificación Final (Combinada) ---
    st.markdown("---")
    st.header("🔎 Clasificación de Intención (Palabras Clave Totales)")
    st.caption("Esta clasificación aplica patrones de texto a las sugerencias de Google y YouTube.")

    # Aseguramos que la lista sea única y ordenada
    sugerencias_unicas = sorted(set(sugerencias_totales))

    # Creamos un DataFrame para mostrar la clasificación de forma limpia
    df_clasificacion = pd.DataFrame({
        'Palabra Clave': sugerencias_unicas,
        'Intención': [clasificar_intencion(s) for s in sugerencias_unicas]
    })
    
    # Agrupamos por Intención
    for intencion, grupo in df_clasificacion.groupby('Intención'):
        st.subheader(f"Categoría: {intencion}")
        st.dataframe(grupo['Palabra Clave'].reset_index(drop=True), use_container_width=True, hide_index=True)


# --- CTA final (Tus datos) ---
st.markdown("---")
st.markdown(
    """
    <div style="text-align: center;">
        <p>✨ Esta herramienta fue creada con fines educativos y de asistencia a profesionales que están comenzando en SEO.</p>
        <p>💌 ¿Te sirvió? ¿Tenés alguna sugerencia? ¿Querés charlar sobre SEO, comunicación digital o IA aplicada? Escribime a <a href="mailto:florencia@crawla.agency">florencia@crawla.agency</a></p>
        <br>
        <a href="https://www.linkedin.com/in/festevez3005/" target="_blank">
            <button style="background-color:#4B8BBE; color:white; padding:10px 20px; font-size:16px; border:none; border-radius:6px; cursor:pointer;">
                🌐 Conectá conmigo en LinkedIn
            </button>
        </a>
    </div>
    """,
    unsafe_allow_html=True
)
