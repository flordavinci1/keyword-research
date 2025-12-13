import streamlit as st
import requests
import urllib.parse
import re
import pandas as pd
from pytrends.request import TrendReq 
import time 
from bs4 import BeautifulSoup
from collections import Counter
import nltk
from nltk.corpus import stopwords
# Importación CRÍTICA corregida
from nltk.downloader import DownloadError 

# --- Configuración de la Página ---
st.set_page_config(page_title="Keyword Explorer Educativo (completo)", layout="wide") 
st.title("🔍 Flor de Research - Un Keyword Explorer Educativo (Modo Dual)")
st.write("Selecciona el modo de investigación: 1) Explorar un término inicial, o 2) Analizar un sitio web.")

# Definir las cabeceras para solicitudes web (Robuster)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- Descarga de NLTK (MÁS ROBUSTO para Streamlit Cloud) ---
@st.cache_resource
def download_nltk_resources():
    try:
        nltk.data.find('corpora/stopwords')
    except DownloadError:
        nltk.download('stopwords')
    
    # Devolvemos un indicador de que el proceso se ejecutó
    return "NLTK Ready"

download_nltk_resources() # Ejecutar la descarga/verificación al inicio

# --- Configuración del Modo de Operación ---
st.sidebar.header("🛠️ Configuración de Modo")
modo = st.sidebar.radio("Selecciona el Modo:", ("Exploración por Palabra Clave", "Análisis de Sitio Web"))

# --- Selección de país e idioma (Aplicable a ambos modos) ---
st.sidebar.header("🌎 Configuración de Región/Idioma")
pais = st.sidebar.selectbox("Seleccioná un país/región:", ["Argentina", "España", "México", "Chile", "Colombia", "Estados Unidos", "Global"])
idioma = st.sidebar.selectbox("Seleccioná un idioma:", ["es", "en", "pt"])

# Mapeo simple para códigos de país
pais_cod = {
    "Argentina": "AR", "España": "ES", "México": "MX", "Chile": "CL", 
    "Colombia": "CO", "Estados Unidos": "US", "Global": "" 
}
gl = pais_cod.get(pais, "AR") 
geo = pais_cod.get(pais, "AR") 
hl = idioma 

# --- Funciones de Utilidad (Sin Cambios) ---

def clasificar_intencion(palabra):
    # ... (Tu función de clasificación de intención)
    palabra_lower = palabra.lower()
    patrones_info = [r"^(qué|cómo|por qué|para qué|quién|cuándo|dónde|significado de|tipos de|beneficios de|ejemplo de|tutorial|guía|explicación|definición|historia de)"]
    if any(re.match(p, palabra_lower) for p in patrones_info):
        return "📘 Informacional"
    keywords_comercial = ["comprar", "precio", "mejor", "oferta", "descuento", "envío", "suscripción", "opiniones", "reseña", "reserva", "cupon", "promoción", "barato", "barata", "servicio"]
    if any(k in palabra_lower for k in keywords_comercial):
        return "🛒 Comercial / Transaccional"
    keywords_navegacional = ["facebook", "instagram", "youtube", "mercadolibre", "wikipedia", ".com", ".ar", "login", "oficial", "portal"]
    if any(k in palabra_lower for k in keywords_navegacional):
        return "🧭 Navegacional"
    return "📘 Informacional"

def get_google_suggestions(q, language, region):
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote(q)}&hl={language}&gl={region}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=5)
        r.raise_for_status()
        return r.json()[1]
    except Exception:
        return []
    
# --- FUNCIONES DE ANÁLISIS WEB (Modo 2) ---

@st.cache_data(show_spinner="Extrayendo y limpiando contenido...")
def obtener_contenido_y_analizar(url):
    """Extrae texto de la URL y limpia el contenido."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status() 
        soup = BeautifulSoup(response.content, 'lxml')
        for script_or_style in soup(['script', 'style']):
            script_or_style.decompose()
        text = soup.get_text()
        text = re.sub(r'[\n\r\t]+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text
        
    except requests.exceptions.RequestException as e:
        st.error(f"Error al acceder a la URL: {e}. Asegúrate de usar 'http://' o 'https://'.")
        return None
    except Exception as e:
        st.error(f"Ocurrió un error inesperado durante el scraping: {e}")
        return None

def extraer_frases_clave(text, min_freq, top_n, language='spanish'):
    """Identifica n-gramas (frases) clave basadas en la frecuencia."""
    stop_words = set(stopwords.words(language))
    words = re.findall(r'\b\w+\b', text.lower())
    filtered_words = [word for word in words if word not in stop_words and len(word) > 2]
    
    bigrams = list(nltk.ngrams(filtered_words, 2))
    bigram_phrases = [" ".join(gram) for gram in bigrams]
    trigrams = list(nltk.ngrams(filtered_words, 3))
    trigram_phrases = [" ".join(gram) for gram in trigrams]
    
    all_phrases = bigram_phrases + trigram_phrases
    phrase_counts = Counter(all_phrases)
    
    top_phrases = [phrase for phrase, count in phrase_counts.items() if count >= min_freq]
    top_phrases_sorted = sorted(top_phrases, key=lambda p: phrase_counts[p], reverse=True)[:top_n]
    
    df = pd.DataFrame({
        'Palabra Clave': top_phrases_sorted,
        'Frecuencia Local': [phrase_counts[p] for p in top_phrases_sorted]
    })
    return df

# --- Bloque principal condicional ---

if modo == "Exploración por Palabra Clave":
    
    query = st.text_input("🔡 Ingresá una palabra clave o tema:", placeholder="Ej: compostaje urbano")

    if query:
        st.markdown(f"## Resultados para: **{query}**")
        sugerencias_totales = []

        # 1. Google, YouTube, Wikipedia
        col1, col2, col3 = st.columns(3)

        with col1:
            st.subheader("📚 Sugerencias desde Google")
            google_suggestions = get_google_suggestions(query, hl, gl)
            sugerencias_totales.extend(google_suggestions)
            if google_suggestions:
                for s in google_suggestions: st.markdown(f"- {s}")
            else: st.info("No se encontraron sugerencias.")

        with col2:
            st.subheader("🎥 Sugerencias desde YouTube")
            try:
                yt_url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q={urllib.parse.quote(query)}&hl={hl}&gl={gl}"
                r = requests.get(yt_url, headers=HEADERS, timeout=5)
                r.raise_for_status()
                yt_suggestions = r.json()[1]
                sugerencias_totales.extend(yt_suggestions)
                if yt_suggestions:
                    for s in yt_suggestions: st.markdown(f"- {s}")
                else: st.info("No se encontraron sugerencias en YouTube.")
            except Exception as e: st.error(f"Error al obtener sugerencias de YouTube: {e}")

        with col3:
            st.subheader("📖 Temas y Entidades (Wikipedia)")
            try:
                wiki_api = "https://es.wikipedia.org/w/api.php"
                params = {"action": "query", "format": "json", "list": "search", "srsearch": query, "srlimit": 5}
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
                    else: st.info("No se encontraron temas en Wikipedia.")
                else: st.info("No se pudo obtener la estructura de datos de Wikipedia.")
            except requests.exceptions.HTTPError as e: st.error(f"Error HTTP al consultar Wikipedia (403 probable): {e}")
            except Exception as e: st.error(f"Error inesperado al consultar Wikipedia: {e}")

        # 2. Expansión Temática
        st.markdown("---")
        st.header("🔗 Expansión Semántica (Temas Relacionados)")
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
            else: st.warning("No se encontraron temas de segundo nivel.")

        # 3. Google Trends y Descarga CSV
        st.markdown("---")
        st.header("📈 Análisis de Popularidad (Google Trends)")
        st.info("Volumen Relativo (0-100): Popularidad a lo largo del tiempo.")
        
        trends_data_found = False
        
        try:
            # Inicialización dentro del bloque de uso (MÁS SEGURO)
            pytrends = TrendReq(hl=hl, tz=360) 
            kw_list = [query]
            pytrends.build_payload(kw_list, cat=0, timeframe='today 12-m', geo=geo)
            
            try:
                interest_over_time_df = pytrends.interest_over_time()
            except Exception:
                st.warning(f"Google Trends: No hay resultados de tendencia para '{query}' en esta región.")
                interest_over_time_df = pd.DataFrame() 

            if not interest_over_time_df.empty and query in interest_over_time_df.columns:
                st.subheader(f"Tendencia de Búsqueda de '{query}' ({pais})")
                st.line_chart(interest_over_time_df[[query]])
                trends_data_found = True
            
            related_data = pytrends.related_queries()
            
            if related_data and query in related_data and related_data[query] and (related_data[query]['top'] is not None or related_data[query]['rising'] is not None):
                col_top, col_rising = st.columns(2)
                trends_data_found = True 
                
                with col_top:
                    st.markdown("**1. Consultas Populares (TOP)**")
                    df_top = related_data[query]['top']
                    if df_top is not None:
                        df_top['Intención'] = df_top['query'].apply(clasificar_intencion)
                        st.dataframe(df_top[['query', 'value', 'Intención']].rename(columns={'query': 'Palabra Clave', 'value': 'Índice'}), use_container_width=True)
                    else: st.info("No hay consultas populares disponibles.")

                with col_rising:
                    st.markdown("**2. Temas Emergentes (RISING)**")
                    df_rising = related_data[query]['rising']
                    if df_rising is not None:
                        df_rising['Intención'] = df_rising['query'].apply(clasificar_intencion)
                        st.dataframe(df_rising[['query', 'value', 'Intención']].rename(columns={'query': 'Palabra Clave', 'value': 'Potencial'}), use_container_width=True)
                    else: st.info("No hay temas emergentes disponibles.")
            elif trends_data_found == False:
                 st.warning("No se encontraron datos relacionados o tendencia en Google Trends para esta búsqueda.")

        except Exception:
            st.error(f"Ocurrió un error general al procesar Google Trends. Intenta reintentar o cambiar la palabra clave.")

        # 4. Clasificación Final y CSV
        st.markdown("---")
        st.header("🔎 Clasificación de Intención (Palabras Clave Totales)")
        sugerencias_unicas = sorted(set(sugerencias_totales))
        df_clasificacion_final = pd.DataFrame({
            'Palabra Clave': sugerencias_unicas,
            'Intención': [clasificar_intencion(s) for s in sugerencias_unicas]
        })
        
        if not df_clasificacion_final.empty:
            csv_data = df_clasificacion_final.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="Descargar CSV con Clasificación Completa",
                data=csv_data,
                file_name=f'keyword_ideas_{query}_{gl}.csv',
                mime='text/csv',
            )

            for intencion, grupo in df_clasificacion_final.groupby('Intención'):
                st.subheader(f"Categoría: {intencion} ({len(grupo)} resultados)")
                st.dataframe(grupo['Palabra Clave'].reset_index(drop=True), use_container_width=True, hide_index=True)
        else:
            st.warning("No se encontraron palabras clave para clasificar.")

# --- MODO 2: ANÁLISIS DE SITIO WEB ---

elif modo == "Análisis de Sitio Web":
    
    st.sidebar.markdown("---")
    st.sidebar.header("⚙️ Opciones de Análisis Web")
    min_frecuencia = st.sidebar.slider("Frecuencia Mínima de la palabra clave:", 1, 10, 2)
    num_keywords = st.sidebar.slider("Número de Palabras Clave a Analizar:", 5, 20, 10)
    
    url_input = st.text_input("🔗 Introduce la URL del sitio a analizar:", placeholder="https://ejemplo.com")

    if url_input and requests.utils.urlparse(url_input).scheme:
        
        # 1. Extraer y Limpiar Contenido
        content = obtener_contenido_y_analizar(url_input)
        
        if content:
            st.success("Contenido extraído exitosamente. Analizando frases clave...")
            
            # 2. Extraer Frases Clave
            language = 'spanish' if hl == 'es' else 'english'
            df_keywords = extraer_frases_clave(content, min_frecuencia, num_keywords, language)
            
            if not df_keywords.empty:
                st.header(f"🔑 Top {len(df_keywords)} Frases Clave del Sitio")
                st.write("Frases de 2-3 palabras más frecuentes, excluyendo palabras comunes (*stop words*).")
                st.dataframe(df_keywords, use_container_width=True)
                
                # 3. Chequeo de Volumen (Popularidad Relativa)
                st.markdown("---")
                st.header("📈 Popularidad en Google Trends (Volumen Relativo)")
                st.info(f"Chequeando el índice de popularidad (0-100) para las palabras clave detectadas en la región: {pais}.")
                
                keywords_list = df_keywords['Palabra Clave'].tolist()
                chunks = [keywords_list[i:i + 5] for i in range(0, len(keywords_list), 5)]
                trends_results = []
                
                # Inicialización dentro del bloque de uso (MÁS SEGURO)
                pytrends = TrendReq(hl=hl, tz=360) 

                with st.spinner("Consultando Google Trends..."):
                    for i, chunk in enumerate(chunks):
                        time.sleep(1) 
                        try:
                            pytrends.build_payload(chunk, cat=0, timeframe='today 1-m', geo=geo)
                            df_trend = pytrends.interest_by_region(resolution='COUNTRY')
                            df_trend = df_trend.iloc[:, :-1].transpose().reset_index()
                            df_trend.columns = ['Palabra Clave', 'Popularidad Relativa (0-100)']
                            trends_results.append(df_trend)
                            
                        except Exception:
                            st.warning(f"Error al consultar Trends para el grupo {i+1}. Algunos datos pueden faltar.")
                    
                if trends_results:
                    df_trends_combined = pd.concat(trends_results, ignore_index=True)
                    df_final = pd.merge(df_keywords, df_trends_combined, on='Palabra Clave', how='left')
                    
                    st.subheader("Frecuencia en el Sitio vs. Popularidad en Google")
                    st.dataframe(df_final.sort_values(by='Popularidad Relativa (0-100)', ascending=False), use_container_width=True)
                    
                    # 4. Descarga CSV
                    csv_data = df_final.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="Descargar CSV con Análisis Web Completo",
                        data=csv_data,
                        file_name=f'analisis_web_{url_input.split("//")[-1].split("/")[0]}_{geo}.csv',
                        mime='text/csv',
                    )
                else:
                    st.warning("No se pudieron obtener datos de Google Trends para ninguna de las palabras clave.")
            else:
                st.info(f"No se pudieron encontrar frases clave relevantes con una frecuencia mínima de {min_frecuencia}.")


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
