import streamlit as st
import requests
import re
import pandas as pd
from pytrends.request import TrendReq 
import time 
from bs4 import BeautifulSoup
from collections import Counter
# NLTK ELIMINADO

# --- Configuración de la Página ---
st.set_page_config(page_title="Analizador Web de Keywords", layout="wide") 
st.title("🔗 Analizador de Palabras Clave de la Competencia")
st.write("Introduce una URL para extraer sus frases clave principales, su frecuencia en el sitio y chequear su popularidad relativa en Google Trends.")

# Definir las cabeceras para solicitudes web
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- Lista de Stop Words en Español (Reemplazo de NLTK) ---
# Fuente: Lista común de stop words en español
SPANISH_STOP_WORDS = set([
    'de', 'la', 'que', 'el', 'en', 'y', 'a', 'los', 'del', 'se', 'las', 'por', 'un', 'para', 'con', 'no', 'una', 'su', 
    'al', 'lo', 'como', 'más', 'pero', 'sus', 'le', 'ya', 'o', 'este', 'ha', 'sí', 'porque', 'esta', 'ser', 'sin', 
    'haber', 'es', 'todo', 'esta', 'hacer', 'mi', 'e', 'sobre', 'solo', 'entre', 'otra', 'fue', 'también', 'tan', 
    'además', 'hasta', 'desde', 'muy', 'tal', 'cada', 'solo', 'esos', 'esa', 'estos', 'otras', 'están', 'así', 'son',
    'unos', 'unas', 'les', 'me', 'ante', 'donde', 'si'
])

# --- Configuración de la Región y Análisis ---
st.sidebar.header("🌎 Configuración de Trends")
pais = st.sidebar.selectbox("Región de análisis para Trends:", ["Argentina", "España", "México", "Chile", "Colombia", "Estados Unidos", "Global"])
idioma = st.sidebar.selectbox("Idioma para el análisis:", ["es", "en"])
min_frecuencia = st.sidebar.slider("Frecuencia Mínima de la frase:", 1, 10, 2)
num_keywords = st.sidebar.slider("Número de Frases a Analizar:", 5, 20, 10)

# Mapeo simple para códigos de país
pais_cod = {
    "Argentina": "AR", "España": "ES", "México": "MX", "Chile": "CL", 
    "Colombia": "CO", "Estados Unidos": "US", "Global": "" 
}
geo = pais_cod.get(pais, "AR") 
hl = idioma 

url_input = st.text_input("🔗 Introduce la URL del sitio a analizar:", placeholder="https://ejemplo.com")


# --- FUNCIONES DE ANÁLISIS WEB (SIN NLTK) ---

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

def extraer_frases_clave(text, min_freq, top_n, language):
    """Identifica n-gramas (frases) clave basadas en la frecuencia usando Python puro."""
    
    stop_words_set = SPANISH_STOP_WORDS if language == 'es' else set() # Usar lista predefinida si es español
    
    # 1. Tokenización y limpieza
    words = re.findall(r'\b\w+\b', text.lower())
    
    # 2. Filtrar Stop Words
    filtered_words = [word for word in words if word not in stop_words_set and len(word) > 2]
    
    # 3. Generar N-gramas (Python puro)
    
    # Helper para generar N-gramas (similar a nltk.ngrams)
    def generate_ngrams(tokens, n):
        return [' '.join(tokens[i:i+n]) for i in range(len(tokens) - n + 1)]
    
    bigram_phrases = generate_ngrams(filtered_words, 2)
    trigram_phrases = generate_ngrams(filtered_words, 3)
    
    # Combinar, contar y filtrar
    all_phrases = bigram_phrases + trigram_phrases
    phrase_counts = Counter(all_phrases)
    
    top_phrases = [phrase for phrase, count in phrase_counts.items() if count >= min_freq]
    top_phrases_sorted = sorted(top_phrases, key=lambda p: phrase_counts[p], reverse=True)[:top_n]
    
    df = pd.DataFrame({
        'Palabra Clave': top_phrases_sorted,
        'Frecuencia Local': [phrase_counts[p] for p in top_phrases_sorted]
    })
    return df


# --- Bloque de Ejecución ---

if url_input and requests.utils.urlparse(url_input).scheme:
    
    # 1. Extraer y Limpiar Contenido
    content = obtener_contenido_y_analizar(url_input)
    
    if content:
        st.success("Contenido extraído exitosamente. Analizando frases clave...")
        
        # 2. Extraer Frases Clave
        language = 'es' if hl == 'es' else 'en' # Solo usamos 'es' para la lista de stop words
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
            
            try:
                pytrends = TrendReq(hl=hl, tz=360) 
            except Exception:
                st.error("No se pudo inicializar Google Trends.")
                pytrends = None

            if pytrends:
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
