import streamlit as st
import requests
import urllib.parse
import re
import pandas as pd
from pytrends.request import TrendReq 
import time 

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

# Definir las cabeceras para solicitudes web (CORRECCIÓN 403)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# Función: Clasificación de intención refinada (Sin Cambios)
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

# --- Función para obtener sugerencias de Google (Sin Cambios) ---
def get_google_suggestions(q, language, region):
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote(q)}&hl={language}&gl={region}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=5) # Usar HEADERS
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
            r = requests.get(yt_url, headers=HEADERS, timeout=5) # Usar HEADERS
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
            # CORRECCIÓN CLAVE: Usar HEADERS para evitar el 403
            r = requests.get(wiki_api, params=params, headers=HEADERS, timeout=5)
            r.raise_for_status() 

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
            if r.status_code == 403:
                st.error("Error 403: Wikipedia rechazó la conexión. Intenta en unos minutos.")
            else:
                st.error(f"Error HTTP al consultar Wikipedia: {e}")
        except requests.exceptions.RequestException as e:
            st.error(f"Error de conexión/tiempo de espera: {e}")
        except Exception as e:
            st.error(f"Error inesperado al consultar Wikipedia: {e}")


    # --- Sección de Expansión Temática de Segundo Nivel (Sin Cambios Lógicos) ---
    st.markdown("---")
    st.header("🔗 Expansión Semántica (Temas Relacionados)")
    st.caption("Se toman las sugerencias más populares y se buscan variaciones, revelando temas conceptualmente cercanos (ej: 'vida sustentable').")

    semillas = google_suggestions[:5]
    temas_segundo_nivel = set()

    if semillas:
        st.info(f"Buscando nuevas sugerencias a partir de las semillas: {', '.join(semillas)}")
        placeholder = st.empty() 

        for i, seed in enumerate(semillas):
            time.sleep(0.5) 
            placeholder.progress((i + 1) / len(semillas))

            expanded_suggestions = get_google_suggestions(seed, hl, gl)
            
            for item in expanded_suggestions:
                if query.lower() not in item.lower() and len(item.split()) > 1:
                    temas_segundo_nivel.add(item)
                    sugerencias_totales.append(item) 
        
        placeholder.empty() 
        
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
    
    trends_data_found = False
    
    try:
        pytrends = TrendReq(hl=hl, tz=360) 
        kw_list = [query]
        
        # 4.1 Gráfico de Interés a lo largo del tiempo
        pytrends.build_payload(kw_list, cat=0, timeframe='today 12-m', geo=geo)
        
        # Manejo de error específico de pytrends (CORRECCIÓN DE ROBUSTEZ)
        try:
            interest_over_time_df = pytrends.interest_over_time()
        except Exception as e:
            if "no results" in str(e).lower():
                st.warning(f"Google Trends: No hay resultados de tendencia para '{query}' en esta región.")
                interest_over_time_df = pd.DataFrame() # Vaciar el DF para el chequeo posterior
            else:
                raise e # Relanzar otros errores

        if not interest_over_time_df.empty and query in interest_over_time_df.columns:
            st.subheader(f"Tendencia de Búsqueda de '{query}' ({pais})")
            st.line_chart(interest_over_time_df[[query]])
            trends_data_found = True
        else:
            if trends_data_found == False:
                 st.info("No hay suficientes datos de tendencia disponibles para generar el gráfico.")

        # 4.2 Palabras Clave y Temas Relacionados
        related_data = pytrends.related_queries()
        
        # Chequeo si existe data o si el diccionario está vacío
        if related_data and query in related_data and related_data[query] and (related_data[query]['top'] is not None or related_data[query]['rising'] is not None):
            col_top, col_rising = st.columns(2)
            
            trends_data_found = True # Confirmar que se encontró data relacionada
            
            # Consultas Populares (TOP)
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

            # Temas Emergentes (RISING)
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
        elif trends_data_found == False:
             st.warning("No se encontraron datos relacionados o tendencia en Google Trends para esta búsqueda.")


    except Exception as e:
        # Esto captura errores no relacionados con "no results" de pytrends
        st.error(f"Ocurrió un error general al procesar Google Trends. Intenta reintentar o cambiar la palabra clave.")


    # --- Sección 5: Clasificación Final (Combinada) y Descarga CSV ---
    st.markdown("---")
    st.header("🔎 Clasificación de Intención (Palabras Clave Totales)")
    st.caption("Esta clasificación aplica patrones de texto a todas las sugerencias de Google, YouTube y la Expansión Semántica.")

    sugerencias_unicas = sorted(set(sugerencias_totales))

    # DataFrame final para clasificación y descarga (CSV)
    df_clasificacion_final = pd.DataFrame({
        'Palabra Clave': sugerencias_unicas,
        'Intención': [clasificar_intencion(s) for s in sugerencias_unicas]
    })
    
    if not df_clasificacion_final.empty:
        # DESCARGA CSV (NUEVA FUNCIONALIDAD)
        csv_data = df_clasificacion_final.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Descargar CSV con Clasificación Completa",
            data=csv_data,
            file_name=f'keyword_ideas_{query}_{gl}.csv',
            mime='text/csv',
        )

        # Mostrar la clasificación agrupada
        for intencion, grupo in df_clasificacion_final.groupby('Intención'):
            st.subheader(f"Categoría: {intencion} ({len(grupo)} resultados)")
            st.dataframe(grupo['Palabra Clave'].reset_index(drop=True), use_container_width=True, hide_index=True)
    else:
        st.warning("No se encontraron palabras clave para clasificar.")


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
