import streamlit as st
import requests
import urllib.parse
import re
import pandas as pd
from pytrends.request import TrendReq 
import time # Para añadir pausas entre llamadas a APIs externas

# --- Configuración de la Página ---
st.set_page_config(page_title="Keyword Explorer Educativo (completo)", layout="wide") 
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
    "Global": "" 
}
gl = pais_cod.get(pais, "AR") 
geo = pais_cod.get(pais, "AR") 
hl = idioma 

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

# --- Función para obtener sugerencias de Google ---
def get_google_suggestions(q, language, region):
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote(q)}&hl={language}&gl={region}"
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        return r.json()[1]
    except Exception:
        return []

if query:
    st.markdown(f"## Resultados para: **{query}**")
    sugerencias_totales = []

    # --- Contenedor para las 3 extracciones de datos ---
    col1, col2, col3 = st.columns(3)

    # Sección 1: Sugerencias de Google (Columna 1)
    with col1:
        st.subheader("📚 Sugerencias desde Google")
        google_suggestions = get_google_suggestions(query, hl, gl)
        sugerencias_totales.extend(google_suggestions)
        if google_suggestions:
            for s in google_suggestions:
                st.markdown(f"- {s}")
        else:
            st.info("No se encontraron sugerencias.")

    # Sección 2: Sugerencias de YouTube (Columna 2)
    with col2:
        st.subheader("🎥 Sugerencias desde YouTube")
        try:
            yt_url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q={urllib.parse.quote(query)}&hl={hl}&gl={gl}"
            r = requests.get(yt_url, timeout=5)
            r.raise_for_status()
            yt_suggestions = r.json()[1]
            sugerencias_totales.extend(yt_suggestions)
            if yt_suggestions:
                for s in yt_suggestions:
                    st.markdown(f"- {s}")
            else:
                st.info("No se encontraron sugerencias en YouTube.")
        except Exception as e:
            st.error(f"Error al obtener sugerencias de YouTube: {e}")

    # Sección 3: Wikipedia (Columna 3 - CORREGIDA)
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
            r = requests.get(wiki_api, params=params, timeout=5)
            r.raise_for_status() # Lanza error si no es 200 OK

            data = r.json()

            if 'query' in data and 'search' in data['query']:
                results = data["query"]["search"]
                if results:
                    for result in results:
                        title = result["title"]
                        url = f"https://es.wikipedia.org/wiki/{title.replace(' ', '_')}"
                        st.markdown(f"🔗 [{title}]({url})")
                else:
                    st.info("No se encontraron temas en Wikipedia.")
            else:
                st.info("No se pudo obtener la estructura de datos de Wikipedia.")
                
        except requests.exceptions.HTTPError as e:
            st.error(f"Error HTTP al consultar Wikipedia: {e}")
        except requests.exceptions.RequestException as e:
            st.error(f"Error de conexión/tiempo de espera: {e}")
        except Exception as e:
            st.error(f"Error inesperado al consultar Wikipedia: {e}")

    # --- NUEVA SECCIÓN: Expansión Temática de Segundo Nivel ---
    st.markdown("---")
    st.header("🔗 Expansión Semántica (Temas Relacionados)")
    st.caption("Se toman las sugerencias más populares y se buscan variaciones, revelando temas conceptualmente cercanos (ej: 'vida sustentable').")

    # Tomar las 5 primeras sugerencias de Google como "semillas"
    semillas = google_suggestions[:5]
    temas_segundo_nivel = set()

    # Iterar sobre las semillas para expandir la búsqueda
    if semillas:
        st.info(f"Buscando nuevas sugerencias a partir de las semillas: {', '.join(semillas)}")
        
        # Usamos un placeholder para mostrar el progreso
        placeholder = st.empty() 

        for i, seed in enumerate(semillas):
            # Añadir una pequeña pausa para ser amables con la API de Google
            time.sleep(0.5) 
            
            # Mostrar progreso
            placeholder.progress((i + 1) / len(semillas))

            expanded_suggestions = get_google_suggestions(seed, hl, gl)
            
            # Filtramos: Buscamos palabras clave que NO contengan la query original
            # y que tengan longitud razonable (no solo 'a', 'b', etc.)
            for item in expanded_suggestions:
                if query.lower() not in item.lower() and len(item.split()) > 1:
                    temas_segundo_nivel.add(item)
                    sugerencias_totales.append(item) # Añadir a totales para la clasificación final
        
        placeholder.empty() # Limpiar el placeholder de progreso
        
        if temas_segundo_nivel:
            df_temas = pd.DataFrame(list(temas_segundo_nivel), columns=['Tema Relacionado'])
            st.dataframe(df_temas, use_container_width=True, hide_index=True)
        else:
            st.warning("No se encontraron temas de segundo nivel.")

    # --- Sección 4: Data de Google Trends (Volumen Relativo y Relacionados) ---
    st.markdown("---")
    st.header("📈 Análisis de Popularidad (Google Trends)")
    st.info(
        "**Volumen Relativo (0-100):** Este dato muestra la popularidad de la palabra clave a lo largo del tiempo, NO el volumen de búsqueda absoluto."
    )
    
    try:
        pytrends = TrendReq(hl=hl, tz=360) 
        kw_list = [query]
        
        # 4.1 Gráfico de Interés a lo largo del tiempo
        pytrends.build_payload(kw_list, cat=0, timeframe='today 12-m', geo=geo)
        interest_over_time_df = pytrends.interest_over_time()
        
        if not interest_over_time_df.empty and query in interest_over_time_df.columns:
            st.subheader(f"Tendencia de Búsqueda de '{query}' ({pais})")
            st.line_chart(interest_over_time_df[[query]])
        else:
            st.warning("No hay suficientes datos de tendencia disponibles para generar el gráfico.")

        # 4.2 Palabras Clave y Temas Relacionados (Similares y Lematizadas)
        st.subheader("Palabras Clave Similares y Temas Emergentes")
        related_data = pytrends.related_queries()
        
        if related_data and query in related_data and related_data[query]:
            col_top, col_rising = st.columns(2)
            
            # Consultas Populares (Similares y Lematizadas)
            with col_top:
                st.markdown("**1. Consultas Populares (TOP)**")
                df_top = related_data[query]['top']
                if df_top is not None:
                    df_top['Intención'] = df_top['query'].apply(clasificar_intencion)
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
    st.caption("Esta clasificación aplica patrones de texto a todas las sugerencias de Google, YouTube y la Expansión Semántica.")

    sugerencias_unicas = sorted(set(sugerencias_totales))

    df_clasificacion = pd.DataFrame({
        'Palabra Clave': sugerencias_unicas,
        'Intención': [clasificar_intencion(s) for s in sugerencias_unicas]
    })
    
    for intencion, grupo in df_clasificacion.groupby('Intención'):
        st.subheader(f"Categoría: {intencion} ({len(grupo)} resultados)")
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
