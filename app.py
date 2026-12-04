import hmac
import re
import time
import unicodedata
import urllib.parse

import pandas as pd
import requests
import streamlit as st

import dataforseo as dfs

# --- Configuración de la página ---
st.set_page_config(page_title="Keyword Explorer (Semilla)", page_icon="🔍", layout="wide")
st.title("🔍 Explorador de Ideas de Palabras Clave (Modo Semilla)")
st.write(
    "Introducí una palabra clave inicial para generar variaciones, preguntas, "
    "temas relacionados y analizar su popularidad."
)

# Navegador "real" para Google; UA identificable para Wikipedia (su política lo pide
# y con un UA de navegador genérico suele devolver 403).
HEADERS_BROWSER = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )
}
HEADERS_WIKI = {"User-Agent": "CrawlaKeywordExplorer/2.0 (https://crawla.agency)"}
CACHE_TTL = 60 * 60  # 1 hora
DFS_CACHE_TTL = 24 * 60 * 60  # los datos de DataForSEO son mensuales: 24 h de caché


def _secret(nombre, defecto=None):
    """Lee st.secrets sin romper si no hay archivo de secrets."""
    try:
        return st.secrets.get(nombre, defecto)
    except Exception:
        return defecto


PAISES = {
    "Argentina": "AR",
    "España": "ES",
    "México": "MX",
    "Chile": "CL",
    "Colombia": "CO",
    "Perú": "PE",
    "Uruguay": "UY",
    "Estados Unidos": "US",
    "Brasil": "BR",
    "Global": "",
}
IDIOMAS = {"Español": "es", "Inglés": "en", "Portugués": "pt"}

MODIFICADORES_PREGUNTA = {
    "es": ["qué", "cómo", "por qué", "para qué", "cuál", "dónde", "cuándo", "cuánto"],
    "en": ["what", "how", "why", "which", "where", "when", "can", "is"],
    "pt": ["o que", "como", "por que", "qual", "onde", "quando", "quanto"],
}

# --- Sidebar ---
st.sidebar.header("🌎 Región e idioma")
pais = st.sidebar.selectbox("País/región:", list(PAISES.keys()))
idioma_label = st.sidebar.selectbox("Idioma:", list(IDIOMAS.keys()))
gl = PAISES[pais]
hl = IDIOMAS[idioma_label]

st.sidebar.header("⚙️ Módulos")
usar_preguntas = st.sidebar.checkbox("Preguntas frecuentes", value=True)
usar_expansion = st.sidebar.checkbox("Expansión semántica", value=True)

# --- DataForSEO: credenciales y acceso ---
st.sidebar.header("📊 Métricas (DataForSEO)")
DFS_LOGIN = _secret("DATAFORSEO_LOGIN")
DFS_PASSWORD = _secret("DATAFORSEO_PASSWORD")
CODIGO_ACCESO = _secret("APP_ACCESS_CODE")
MAX_BUSQUEDAS_DFS = int(_secret("DFS_MAX_BUSQUEDAS_POR_SESION", 10))
hay_credenciales_app = bool(DFS_LOGIN and DFS_PASSWORD)

dfs_auth = None          # (login, password) a usar en esta sesión
dfs_propias = False      # True si la persona cargó sus propias credenciales
usar_dfs = st.sidebar.toggle(
    "Volumen y dificultad",
    value=hay_credenciales_app and not CODIGO_ACCESO,
    help="Usa la API de DataForSEO (de pago) para sumar volumen de búsqueda, dificultad, CPC "
    "e intención.",
)
if usar_dfs:
    if hay_credenciales_app:
        if CODIGO_ACCESO:
            codigo = st.sidebar.text_input("Código de acceso", type="password")
            if codigo and hmac.compare_digest(codigo, str(CODIGO_ACCESO)):
                dfs_auth = (DFS_LOGIN, DFS_PASSWORD)
            elif codigo:
                st.sidebar.error("Código incorrecto.")
        else:
            dfs_auth = (DFS_LOGIN, DFS_PASSWORD)

    with st.sidebar.expander("Usar mis propias credenciales", expanded=not hay_credenciales_app):
        st.caption("Las encontrás en app.dataforseo.com → API Access. No se guardan.")
        login_propio = st.text_input("API login", key="dfs_login")
        pass_propio = st.text_input("API password", type="password", key="dfs_pass")
        if login_propio and pass_propio:
            dfs_auth = (login_propio.strip(), pass_propio.strip())
            dfs_propias = True

    if dfs_auth:
        dfs_ideas = st.sidebar.checkbox("Ideas con volumen", value=True)
        dfs_metricas = st.sidebar.checkbox(
            "Métricas para toda la lista", value=True,
            help="Una consulta extra para medir lo que encontraron las secciones gratuitas. "
            "Desactivala para gastar menos.",
        )
        if not dfs_propias:
            st.sidebar.caption(f"Límite: {MAX_BUSQUEDAS_DFS} búsquedas con métricas por sesión.")
    else:
        st.sidebar.info("Ingresá el código de acceso o tus credenciales para ver métricas.")
if not dfs_auth:
    dfs_ideas = dfs_metricas = False

query = st.text_input("🔡 Ingresá una palabra clave o tema:", placeholder="Ej: compostaje urbano").strip()


# --- Utilidades ---

def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: la gente busca 'que es' tanto como 'qué es'."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _patron(palabras):
    alternativas = "|".join(re.escape(normalizar(p)) for p in palabras)
    return re.compile(rf"(?<!\w)(?:{alternativas})(?!\w)")


PATRON_INFO_INICIO = re.compile(
    r"^(que|como|por que|para que|quien|cuando|donde|cual|cuanto|"
    r"what|how|why|who|when|where|which|"
    r"o que|qual|onde|quando|quanto)\b"
)
PATRON_TRANSACCIONAL = _patron([
    "comprar", "compra", "precio", "precios", "oferta", "ofertas", "descuento", "cupón",
    "cupon", "envío", "barato", "barata", "baratos", "reserva", "reservar", "contratar",
    "suscripción", "cuotas", "venta", "en venta", "presupuesto", "cotización", "delivery",
    "buy", "price", "cheap", "deal", "coupon", "order", "preço", "promoção", "frete",
])
PATRON_COMERCIAL = _patron([
    "mejor", "mejores", "vs", "versus", "comparativa", "comparación", "opiniones", "reseña",
    "reseñas", "review", "reviews", "alternativas", "ranking", "top", "recomendado",
    "recomendaciones", "best", "alternatives", "melhor", "melhores", "avaliação",
])
PATRON_NAVEGACIONAL = _patron([
    "facebook", "instagram", "youtube", "mercadolibre", "mercado libre", "wikipedia", "amazon",
    "tiktok", "linkedin", "whatsapp", "gmail", "netflix", "login", "iniciar sesión",
    "oficial", "portal", "sitio web", "página oficial", "app", "teléfono", "sucursal",
])
PATRON_DOMINIO = re.compile(r"\.(com|ar|mx|es|cl|co|pe|org|net|gob)\b")


def clasificar_intencion(keyword: str) -> str:
    k = normalizar(keyword)
    if PATRON_INFO_INICIO.search(k):
        return "📘 Informacional"
    if PATRON_TRANSACCIONAL.search(k):
        return "💳 Transaccional"
    if PATRON_COMERCIAL.search(k):
        return "🛒 Comercial (investigación)"
    if PATRON_NAVEGACIONAL.search(k) or PATRON_DOMINIO.search(k):
        return "🧭 Navegacional"
    return "📘 Informacional"


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_suggestions(q: str, language: str, region: str, youtube: bool = False) -> list[str]:
    params = {"client": "firefox", "q": q, "hl": language}
    if region:
        params["gl"] = region
    if youtube:
        params["ds"] = "yt"
    try:
        r = requests.get(
            "https://suggestqueries.google.com/complete/search",
            params=params, headers=HEADERS_BROWSER, timeout=6,
        )
        r.raise_for_status()
        return [s for s in r.json()[1] if s.strip()]
    except Exception:
        return []


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_wikipedia(q: str, language: str) -> tuple[list[dict], str | None]:
    try:
        r = requests.get(
            f"https://{language}.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json", "list": "search",
                    "srsearch": q, "srlimit": 8},
            headers=HEADERS_WIKI, timeout=6,
        )
        r.raise_for_status()
        resultados = r.json().get("query", {}).get("search", [])
        return [
            {
                "titulo": res["title"],
                "url": f"https://{language}.wikipedia.org/wiki/"
                       + urllib.parse.quote(res["title"].replace(" ", "_")),
            }
            for res in resultados
        ], None
    except Exception as e:
        return [], str(e)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_preguntas(q: str, language: str, region: str) -> list[str]:
    preguntas = []
    for mod in MODIFICADORES_PREGUNTA.get(language, []):
        preguntas.extend(get_suggestions(f"{mod} {q}", language, region))
        time.sleep(0.2)
    return list(dict.fromkeys(preguntas))  # sin duplicados, conservando orden


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def get_expansion(q: str, semillas: tuple[str, ...], language: str, region: str) -> list[str]:
    q_norm = normalizar(q)
    temas = []
    for seed in semillas:
        for item in get_suggestions(seed, language, region):
            if q_norm not in normalizar(item) and len(item.split()) > 1:
                temas.append(item)
        time.sleep(0.3)
    return list(dict.fromkeys(temas))


@st.cache_data(ttl=DFS_CACHE_TTL, show_spinner=False)
def dfs_suggestions(q: str, region: str, language: str, _auth) -> dict:
    return dfs.keyword_suggestions(q, region, language, _auth)


@st.cache_data(ttl=DFS_CACHE_TTL, show_spinner=False)
def dfs_overview(keywords: tuple[str, ...], region: str, language: str, _auth) -> dict:
    return dfs.keyword_overview(list(keywords), region, language, _auth)


COLUMN_CONFIG = {
    "Volumen": st.column_config.NumberColumn("Volumen", help="Búsquedas mensuales promedio", format="%d"),
    "KD": st.column_config.ProgressColumn(
        "KD", help="Dificultad de 0 a 100 (escala logarítmica)", min_value=0, max_value=100, format="%d"
    ),
    "CPC (USD)": st.column_config.NumberColumn("CPC (USD)", format="$%.2f"),
    "Tendencia 12m": st.column_config.LineChartColumn("Tendencia 12m", width="small"),
}


def formato_numero(n) -> str:
    return "—" if n is None or pd.isna(n) else f"{int(n):,}".replace(",", ".")


def lista_markdown(items, vacio="No se encontraron sugerencias."):
    if items:
        st.markdown("\n".join(f"- {s}" for s in items))
    else:
        st.info(vacio)


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-") or "keyword"


# --- Ejecución ---

if query:
    st.markdown(f"## Resultados para: **{query}**")
    encontradas: list[tuple[str, str]] = []  # (palabra clave, fuente)
    costo_dfs = 0.0
    errores_dfs: list[str] = []

    # Tope de búsquedas con las credenciales de la app (no aplica a credenciales propias)
    if dfs_auth and not dfs_propias:
        usadas = st.session_state.setdefault("dfs_busquedas", set())
        clave_busqueda = (normalizar(query), gl, hl)
        if clave_busqueda not in usadas:
            if len(usadas) >= MAX_BUSQUEDAS_DFS:
                st.warning(f"Llegaste al límite de {MAX_BUSQUEDAS_DFS} búsquedas con métricas en esta "
                           "sesión. Las secciones gratuitas siguen funcionando.")
                dfs_ideas = dfs_metricas = False
            else:
                usadas.add(clave_busqueda)

    # 0. Métricas de la semilla + ideas con volumen (DataForSEO)
    ideas_dfs = None
    if dfs_ideas:
        with st.spinner("Consultando volumen y dificultad en DataForSEO..."):
            try:
                ideas_dfs = dfs_suggestions(query, gl, hl, dfs_auth)
                costo_dfs += ideas_dfs["costo"]
            except dfs.DataForSEOError as e:
                errores_dfs.append(str(e))
        semilla = ideas_dfs["semilla"] if ideas_dfs else None
        if semilla:
            m = st.columns(5)
            m[0].metric("Volumen mensual", formato_numero(semilla["Volumen"]))
            m[1].metric("Dificultad (KD)", formato_numero(semilla["KD"]))
            m[2].metric("CPC", "—" if semilla["CPC (USD)"] is None else f"US$ {semilla['CPC (USD)']:.2f}")
            m[3].metric("Competencia Ads", semilla["Competencia"] or "—")
            m[4].metric("Intención", semilla["Intención"] or "—")
        elif ideas_dfs:
            st.info("DataForSEO no tiene métricas para esta palabra clave exacta en este país e idioma.")
    elif not usar_dfs:
        st.caption("📊 Activá **Volumen y dificultad** en la barra lateral para ver volumen de búsqueda, "
                   "dificultad, CPC e intención.")

    # 1. Google, YouTube, Wikipedia
    with st.spinner("Consultando Google, YouTube y Wikipedia..."):
        google_sug = get_suggestions(query, hl, gl)
        yt_sug = get_suggestions(query, hl, gl, youtube=True)
        wiki, wiki_error = get_wikipedia(query, hl)
    encontradas += [(s, "Google") for s in google_sug]
    encontradas += [(s, "YouTube") for s in yt_sug]

    col1, col2, col3 = st.columns(3)
    with col1:
        st.subheader("📚 Google Autocomplete")
        lista_markdown(google_sug)
    with col2:
        st.subheader("🎥 YouTube Autocomplete")
        lista_markdown(yt_sug)
    with col3:
        st.subheader("📖 Temas y entidades (Wikipedia)")
        if wiki_error:
            st.error(f"No se pudo consultar Wikipedia: {wiki_error}")
        elif wiki:
            st.markdown("\n".join(f"- [{w['titulo']}]({w['url']})" for w in wiki))
        else:
            st.info("No se encontraron temas en Wikipedia.")

    # 1b. Ideas con volumen (DataForSEO)
    if ideas_dfs is not None:
        st.markdown("---")
        st.header("💡 Ideas con volumen (DataForSEO)")
        st.caption("Variaciones long tail que contienen tu palabra clave, ordenadas por volumen. "
                   "KD bajo + volumen razonable = buenas oportunidades para empezar.")
        df_ideas = ideas_dfs["ideas"]
        if not df_ideas.empty:
            df_ideas = df_ideas.copy()
            df_ideas["Intención"] = df_ideas["Intención"].fillna(df_ideas["Palabra clave"].map(clasificar_intencion))
            st.dataframe(df_ideas, width="stretch", hide_index=True, column_config=COLUMN_CONFIG)
            encontradas += [(k, "DataForSEO") for k in df_ideas["Palabra clave"]]
        else:
            st.info("DataForSEO no encontró ideas para esta palabra clave en este país e idioma.")

    # 2. Preguntas
    if usar_preguntas:
        st.markdown("---")
        st.header("❓ Preguntas que hace la gente")
        st.caption("Autocompletado de Google anteponiendo qué, cómo, por qué, etc. "
                   "Ideal para FAQs, H2 y artículos informacionales.")
        with st.spinner("Buscando preguntas..."):
            preguntas = get_preguntas(query, hl, gl)
        encontradas += [(p, "Preguntas") for p in preguntas]
        if preguntas:
            mitad = (len(preguntas) + 1) // 2
            c1, c2 = st.columns(2)
            with c1:
                lista_markdown(preguntas[:mitad])
            with c2:
                lista_markdown(preguntas[mitad:])
        else:
            st.info("No se encontraron preguntas.")

    # 3. Expansión semántica
    if usar_expansion:
        st.markdown("---")
        st.header("🔗 Expansión semántica (temas relacionados)")
        st.caption("Tomamos las primeras sugerencias de Google como nuevas semillas y nos quedamos "
                   "con lo que ya no contiene tu palabra clave: temas vecinos, no variaciones.")
        semillas = tuple(google_sug[:5])
        if semillas:
            st.write("Semillas usadas: " + ", ".join(f"`{s}`" for s in semillas))
            with st.spinner("Expandiendo temas..."):
                temas = get_expansion(query, semillas, hl, gl)
            encontradas += [(t, "Expansión") for t in temas]
            if temas:
                st.dataframe(pd.DataFrame({"Tema relacionado": temas}),
                             width="stretch", hide_index=True)
            else:
                st.warning("No se encontraron temas de segundo nivel.")
        else:
            st.info("Sin sugerencias de Google no hay semillas para expandir.")

    # 4. Clasificación final y CSV
    st.markdown("---")
    st.header("🔎 Clasificación por intención de búsqueda")

    if encontradas:
        df_raw = pd.DataFrame(encontradas, columns=["Palabra clave", "Fuente"])
        df_raw["clave_norm"] = df_raw["Palabra clave"].map(normalizar)
        df_final = (
            df_raw.groupby("clave_norm", sort=False)
            .agg({"Palabra clave": "first",
                  "Fuente": lambda s: ", ".join(dict.fromkeys(s))})
            .reset_index()
        )
        df_final["Intención"] = df_final["Palabra clave"].map(clasificar_intencion)
        df_final["Intención según"] = "Reglas"
        df_final["Palabras"] = df_final["Palabra clave"].str.split().str.len()

        # Métricas de DataForSEO: reutilizamos las de "ideas" y pedimos solo las que faltan
        hay_metricas = False
        if dfs_metricas or ideas_dfs is not None:
            partes = []
            if ideas_dfs is not None and not ideas_dfs["ideas"].empty:
                partes.append(ideas_dfs["ideas"])
            if dfs_metricas:
                ya_medidas = set(partes[0]["Palabra clave"].map(normalizar)) if partes else set()
                faltantes = tuple(k for k, n in zip(df_final["Palabra clave"], df_final["clave_norm"])
                                  if n not in ya_medidas)
                if faltantes:
                    with st.spinner(f"Buscando métricas para {len(faltantes)} palabras clave..."):
                        try:
                            ov = dfs_overview(faltantes, gl, hl, dfs_auth)
                            costo_dfs += ov["costo"]
                            partes.append(ov["metricas"])
                        except dfs.DataForSEOError as e:
                            errores_dfs.append(str(e))
            if partes:
                metricas = pd.concat(partes, ignore_index=True)
                metricas["clave_norm"] = metricas["Palabra clave"].map(normalizar)
                metricas = metricas.drop_duplicates("clave_norm").drop(columns="Palabra clave")
                metricas = metricas.rename(columns={"Intención": "Intención DFS"})
                df_final = df_final.merge(metricas, on="clave_norm", how="left")
                tiene_dfs = df_final["Intención DFS"].notna()
                df_final.loc[tiene_dfs, "Intención"] = df_final.loc[tiene_dfs, "Intención DFS"]
                df_final.loc[tiene_dfs, "Intención según"] = "DataForSEO"
                df_final["Tendencia 12m"] = df_final["Tendencia 12m"].apply(
                    lambda v: v if isinstance(v, list) else [])
                hay_metricas = True

        columnas = ["Palabra clave", "Intención", "Intención según", "Fuente", "Palabras"]
        if hay_metricas:
            columnas = (["Palabra clave", "Volumen", "KD", "CPC (USD)", "Competencia", "Tendencia 12m"]
                        + columnas[1:])
            df_final = df_final[columnas].sort_values(["Volumen", "Palabra clave"],
                                                      ascending=[False, True], na_position="last")
        else:
            df_final = df_final[columnas].sort_values(["Intención", "Palabra clave"])

        conteo = df_final["Intención"].value_counts()
        cols = st.columns(len(conteo) + 1)
        cols[0].metric("Total", len(df_final))
        for c, (intencion, n) in zip(cols[1:], conteo.items()):
            c.metric(intencion, n)

        filtro = st.multiselect("Filtrar por intención:", sorted(conteo.index), default=sorted(conteo.index))
        vista = df_final[df_final["Intención"].isin(filtro)]
        st.dataframe(vista, width="stretch", hide_index=True, column_config=COLUMN_CONFIG)

        df_csv = df_final.drop(columns=["Tendencia 12m"], errors="ignore")
        st.download_button(
            label="⬇️ Descargar CSV completo",
            # utf-8-sig para que Excel muestre bien tildes y eñes
            data=df_csv.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"keywords_{slug(query)}_{gl or 'global'}_{hl}.csv",
            mime="text/csv",
        )
        st.caption("Cuando DataForSEO no tiene datos de una palabra clave, la intención se estima con "
                   "reglas simples: tomala como punto de partida y revisala mirando qué rankea en Google.")
    else:
        st.warning("No se encontraron palabras clave para clasificar.")

    for err in dict.fromkeys(errores_dfs):
        st.warning(err)
    if costo_dfs:
        st.caption(f"💲 Costo informado por DataForSEO para estas consultas: US$ {costo_dfs:.3f}. "
                   "Si repetís la búsqueda dentro de las 24 h sale de la caché y no se vuelve a cobrar.")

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
    unsafe_allow_html=True,
)
