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

# --- Configuración de la Página ---
st.set_page_config(page_title="Keyword Explorer Educativo (completo)", layout="wide") 
st.title("🔍 Flor de Research - Un Keyword Explorer Educativo (Modo Dual)")
st.write("Selecciona el modo de investigación: 1) Explorar un término inicial, o 2) Analizar un sitio web.")

# Definir las cabeceras para solicitudes web (CORRECCIÓN 403 Wikipedia)
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# Descargar recursos de NLTK (Necesario para el análisis de texto)
try:
    nltk.data.find('corpora/stopwords')
except nltk.downloader.DownloadError:
    nltk.download('stopwords')
    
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
gl = pais_cod.get(pais, "AR") # Para Google Suggest
geo = pais_cod.get(pais, "AR") # Para PyTrends
hl = idioma 

# --- Funciones de Utilidad ---

def clasificar_intencion(palabra):
    # ... (Tu función de clasificación de intención, sin cambios)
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
