import hmac
import re
import time
import unicodedata
import urllib.parse

import pandas as pd
import requests
import streamlit as st

import dataforseo as dfs
import ui

# --- Configuración de la página ---
st.set_page_config(page_title="Keyword Explorer · Crawla Co.lab", page_icon="🔍", layout="wide")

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
LINKEDIN = "https://www.linkedin.com/in/festevez3005/"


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


def etiqueta_kd(kd) -> str | None:
    if kd is None or pd.isna(kd):
        return None
    if kd < 30:
        return "Fácil"
    if kd < 50:
        return "Media"
    if kd < 70:
        return "Difícil"
    return "Muy difícil"


def formato_numero(n) -> str:
    return "—" if n is None or pd.isna(n) else f"{int(n):,}".replace(",", ".")


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-") or "keyword"


# --- Fuentes de datos ---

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
    "Palabras": st.column_config.NumberColumn("Palabras", help="Cantidad de palabras: más palabras = más long tail"),
}


# --- Barra lateral: ajustes y acceso a DataForSEO ---

with st.sidebar:
    st.markdown("### ⚙️ Ajustes")
    usar_preguntas = st.toggle("Buscar preguntas", value=True,
                               help="Autocompletado con qué, cómo, por qué, etc.")
    usar_expansion = st.toggle("Buscar temas relacionados", value=True,
                               help="Usa las primeras sugerencias como nuevas semillas.")

    st.divider()
    st.markdown("### 📊 Métricas (DataForSEO)")
    DFS_LOGIN = _secret("DATAFORSEO_LOGIN")
    DFS_PASSWORD = _secret("DATAFORSEO_PASSWORD")
    CODIGO_ACCESO = _secret("APP_ACCESS_CODE")
    MAX_BUSQUEDAS_DFS = int(_secret("DFS_MAX_BUSQUEDAS_POR_SESION", 10))
    hay_credenciales_app = bool(DFS_LOGIN and DFS_PASSWORD)

    dfs_auth = None          # (login, password) a usar en esta sesión
    dfs_propias = False      # True si la persona cargó sus propias credenciales
    usar_dfs = st.toggle(
        "Volumen y dificultad",
        value=hay_credenciales_app and not CODIGO_ACCESO,
        help="Usa la API de DataForSEO (de pago) para sumar volumen de búsqueda, dificultad, CPC "
        "e intención.",
    )
    if usar_dfs:
        if hay_credenciales_app:
            if CODIGO_ACCESO:
                codigo = st.text_input("Código de acceso", type="password")
                if codigo and hmac.compare_digest(codigo, str(CODIGO_ACCESO)):
                    dfs_auth = (DFS_LOGIN, DFS_PASSWORD)
                    st.success("Métricas activadas")
                elif codigo:
                    st.error("Código incorrecto.")
            else:
                dfs_auth = (DFS_LOGIN, DFS_PASSWORD)

        with st.expander("Usar mis propias credenciales", expanded=not hay_credenciales_app):
            st.caption("Las encontrás en app.dataforseo.com → API Access. No se guardan.")
            login_propio = st.text_input("API login", key="dfs_login")
            pass_propio = st.text_input("API password", type="password", key="dfs_pass")
            if login_propio and pass_propio:
                dfs_auth = (login_propio.strip(), pass_propio.strip())
                dfs_propias = True

        if dfs_auth:
            dfs_ideas = st.checkbox("Ideas con volumen", value=True)
            dfs_metricas = st.checkbox(
                "Métricas para toda la lista", value=True,
                help="Una consulta extra para medir lo que encontraron las secciones gratuitas. "
                "Desactivala para gastar menos.",
            )
            if not dfs_propias:
                st.caption(f"Límite: {MAX_BUSQUEDAS_DFS} búsquedas con métricas por sesión.")
        else:
            st.info("Ingresá el código de acceso o tus credenciales para ver métricas.")
    if not dfs_auth:
        dfs_ideas = dfs_metricas = False


# --- Encabezado y buscador ---

ui.hero()

# La búsqueda vive en la URL (?q=...&pais=AR&idioma=es) para poder compartir links
codigos_pais = {v: k for k, v in PAISES.items()}
codigos_idioma = {v: k for k, v in IDIOMAS.items()}
if "busqueda" not in st.session_state:
    qp = st.query_params
    pais_qp = qp.get("pais", "AR").upper()
    st.session_state.busqueda = {
        "q": qp.get("q", "").strip(),
        "pais": "Global" if pais_qp == "GLOBAL" else codigos_pais.get(pais_qp, "Argentina"),
        "idioma": codigos_idioma.get(qp.get("idioma", "es").lower(), "Español"),
    }
    st.session_state.q_input = st.session_state.busqueda["q"]
    st.session_state.pais_input = st.session_state.busqueda["pais"]
    st.session_state.idioma_input = st.session_state.busqueda["idioma"]
b = st.session_state.busqueda

with st.form("buscador", border=False):
    c1, c2, c3, c4 = st.columns([5, 2, 2, 1.6], vertical_alignment="bottom")
    q_input = c1.text_input("Palabra clave o tema", key="q_input", placeholder="Ej: compostaje urbano")
    pais_input = c2.selectbox("País", list(PAISES), key="pais_input")
    idioma_input = c3.selectbox("Idioma", list(IDIOMAS), key="idioma_input")
    enviado = c4.form_submit_button("🔍 Explorar", type="primary", width="stretch")

if enviado:
    st.session_state.busqueda = b = {"q": q_input.strip(), "pais": pais_input, "idioma": idioma_input}
    if b["q"]:
        st.query_params.update({"q": b["q"], "pais": PAISES[b["pais"]] or "global",
                                "idioma": IDIOMAS[b["idioma"]]})
    else:
        st.query_params.clear()

query, pais = b["q"], b["pais"]
gl, hl = PAISES[pais], IDIOMAS[b["idioma"]]


# --- Resultados ---

if not query:
    ui.bienvenida()
else:
    encontradas: list[tuple[str, str]] = []  # (palabra clave, fuente)
    costo_dfs = 0.0
    errores_dfs: list[str] = []
    aviso_limite = False

    # Tope de búsquedas con las credenciales de la app (no aplica a credenciales propias)
    if dfs_auth and not dfs_propias:
        usadas = st.session_state.setdefault("dfs_busquedas", set())
        clave_busqueda = (normalizar(query), gl, hl)
        if clave_busqueda not in usadas:
            if len(usadas) >= MAX_BUSQUEDAS_DFS:
                aviso_limite = True
                dfs_ideas = dfs_metricas = False
            else:
                usadas.add(clave_busqueda)

    # 1. Recolectar todo
    ideas_dfs = None
    preguntas, temas = [], []
    progreso = st.empty()
    with progreso.status("Explorando búsquedas...", expanded=False) as estado:
        if dfs_ideas:
            estado.update(label="Consultando volumen y dificultad...")
            try:
                ideas_dfs = dfs_suggestions(query, gl, hl, dfs_auth)
                costo_dfs += ideas_dfs["costo"]
            except dfs.DataForSEOError as e:
                errores_dfs.append(str(e))

        estado.update(label="Consultando Google, YouTube y Wikipedia...")
        google_sug = get_suggestions(query, hl, gl)
        yt_sug = get_suggestions(query, hl, gl, youtube=True)
        wiki, wiki_error = get_wikipedia(query, hl)
        encontradas += [(s, "Google") for s in google_sug]
        encontradas += [(s, "YouTube") for s in yt_sug]

        if ideas_dfs is not None and not ideas_dfs["ideas"].empty:
            encontradas += [(k, "DataForSEO") for k in ideas_dfs["ideas"]["Palabra clave"]]

        if usar_preguntas:
            estado.update(label="Buscando preguntas...")
            preguntas = get_preguntas(query, hl, gl)
            encontradas += [(p, "Preguntas") for p in preguntas]

        semillas = tuple(google_sug[:5])
        if usar_expansion and semillas:
            estado.update(label="Expandiendo temas relacionados...")
            temas = get_expansion(query, semillas, hl, gl)
            encontradas += [(t, "Temas relacionados") for t in temas]

        # Tabla final: deduplicar y medir
        df_final = pd.DataFrame(columns=["Palabra clave"])
        hay_metricas = False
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

            # Métricas: reutilizamos las de "ideas" y pedimos solo las que faltan
            partes = []
            if ideas_dfs is not None and not ideas_dfs["ideas"].empty:
                partes.append(ideas_dfs["ideas"])
            if dfs_metricas:
                ya_medidas = set(partes[0]["Palabra clave"].map(normalizar)) if partes else set()
                faltantes = tuple(k for k, n in zip(df_final["Palabra clave"], df_final["clave_norm"])
                                  if n not in ya_medidas)
                if faltantes:
                    estado.update(label=f"Midiendo {len(faltantes)} palabras clave...")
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
                for col in ["Volumen", "KD", "CPC (USD)"]:
                    df_final[col] = pd.to_numeric(df_final[col], errors="coerce")
                df_final["Competencia"] = df_final["Competencia"].fillna("")
                hay_metricas = True

            columnas = ["Palabra clave", "Intención", "Intención según", "Fuente", "Palabras"]
            if hay_metricas:
                columnas = (["Palabra clave", "Volumen", "KD", "CPC (USD)", "Competencia", "Tendencia 12m"]
                            + columnas[1:])
                df_final = df_final[columnas].sort_values(["Volumen", "Palabra clave"],
                                                          ascending=[False, True], na_position="last")
            else:
                df_final = df_final[columnas].sort_values(["Intención", "Palabra clave"])
        estado.update(label="¡Listo!", state="complete")
    progreso.empty()

    # 2. Encabezado + tarjetas
    semilla = ideas_dfs["semilla"] if ideas_dfs else None
    ui.encabezado_resultados(query, pais, b["idioma"], hay_metricas,
                             intencion=semilla["Intención"] if semilla else None)
    if aviso_limite:
        st.warning(f"Llegaste al límite de {MAX_BUSQUEDAS_DFS} búsquedas con métricas en esta sesión. "
                   "Las secciones gratuitas siguen funcionando.")

    if semilla:
        cpc, kd = semilla["CPC (USD)"], semilla["KD"]
        competencia = {"LOW": "Baja", "MEDIUM": "Media", "HIGH": "Alta"}.get(semilla["Competencia"], "—")
        ui.tarjetas_kpi([
            ("Volumen mensual", formato_numero(semilla["Volumen"]), "Búsquedas mensuales promedio"),
            ("Dificultad (KD)",
             formato_numero(kd) + (f" · {etiqueta_kd(kd)}" if etiqueta_kd(kd) else ""),
             "De 0 a 100: Fácil (<30), Media (30-49), Difícil (50-69), Muy difícil (70+)"),
            ("CPC", "—" if cpc is None or pd.isna(cpc) else f"US$ {cpc:.2f}", "Costo por clic en Google Ads"),
            ("Competencia Ads", competencia, "Cuántos anunciantes pujan por esta palabra"),
        ])
    elif ideas_dfs is not None:
        st.info("DataForSEO no tiene métricas para esta palabra clave exacta en este país e idioma.")

    ui.tarjetas_kpi([
        ("Palabras clave", formato_numero(len(df_final)), "Únicas, de todas las fuentes"),
        ("Preguntas", formato_numero(len(preguntas)), "Para FAQs y H2"),
        ("Temas relacionados", formato_numero(len(temas)), "Para pensar clusters"),
        ("Long tail", formato_numero((df_final["Palabras"] >= 4).sum() if len(df_final) else 0),
         "Búsquedas de 4 palabras o más"),
    ])

    if len(df_final):
        ui.barra_intencion(df_final["Intención"].value_counts().to_dict())

    if not usar_dfs:
        st.caption("📊 Activá **Volumen y dificultad** en la barra lateral para sumar volumen de búsqueda, "
                   "dificultad, CPC e intención.")

    # 3. Pestañas
    nombres = ["📋 Todas las palabras clave"]
    if ideas_dfs is not None:
        nombres.append("💡 Ideas con volumen")
    nombres += ["🔤 Autocompletado", "❓ Preguntas", "🔗 Temas y entidades"]
    tabs = dict(zip(nombres, st.tabs(nombres)))

    with tabs["📋 Todas las palabras clave"]:
        if len(df_final):
            f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
            intenciones = [i for i in ui.COLORES_INTENCION if i in set(df_final["Intención"])]
            filtro = f1.pills("Intención", intenciones, selection_mode="multi", default=intenciones)
            texto = f2.text_input("Contiene", placeholder="Filtrar por palabra...")
            vista = df_final[df_final["Intención"].isin(filtro or [])]
            if texto:
                vista = vista[vista["Palabra clave"].map(normalizar).str.contains(normalizar(texto), regex=False)]
            tabla, config = vista, COLUMN_CONFIG
            if hay_metricas:  # celdas sin datos de DataForSEO: "—" en vez de "None"
                tabla = vista.style.format(
                    {"Volumen": lambda v: f"{v:,.0f}".replace(",", "."), "CPC (USD)": "US$ {:.2f}"},
                    na_rep="—",
                )
                config = {**COLUMN_CONFIG,
                          "Volumen": st.column_config.Column("Volumen", help="Búsquedas mensuales promedio"),
                          "CPC (USD)": st.column_config.Column("CPC (USD)")}
            st.dataframe(tabla, width="stretch", hide_index=True, column_config=config,
                         height=min(560, 38 + 35 * max(len(vista), 1)))
            d1, d2 = st.columns([1, 3], vertical_alignment="center")
            d1.download_button(
                label="⬇️ Descargar CSV",
                # utf-8-sig para que Excel muestre bien tildes y eñes
                data=df_final.drop(columns=["Tendencia 12m"], errors="ignore")
                .to_csv(index=False).encode("utf-8-sig"),
                file_name=f"keywords_{slug(query)}_{gl or 'global'}_{hl}.csv",
                mime="text/csv", type="primary",
            )
            d2.caption(f"{len(vista)} de {len(df_final)} palabras clave. Cuando no hay datos de DataForSEO, "
                       "la intención se estima con reglas simples: confirmala mirando qué rankea en Google.")
        else:
            st.warning("No se encontraron palabras clave. Probá con un término más amplio.")

    if "💡 Ideas con volumen" in tabs:
        with tabs["💡 Ideas con volumen"]:
            ui.titulo_seccion("Variaciones con más búsquedas",
                              "Long tail que contiene tu palabra clave. KD bajo + volumen razonable = "
                              "buenas oportunidades para empezar.")
            df_ideas = ideas_dfs["ideas"]
            if not df_ideas.empty:
                df_ideas = df_ideas.copy()
                df_ideas["Intención"] = df_ideas["Intención"].fillna(
                    df_ideas["Palabra clave"].map(clasificar_intencion))
                st.dataframe(df_ideas, width="stretch", hide_index=True, column_config=COLUMN_CONFIG)
            else:
                st.info("DataForSEO no encontró ideas para esta palabra clave en este país e idioma.")

    with tabs["🔤 Autocompletado"]:
        a1, a2 = st.columns(2, gap="large")
        with a1:
            ui.titulo_seccion("Google", "Lo que sugiere el buscador mientras se escribe.")
            ui.chips(google_sug, clasificar_intencion, "Google no devolvió sugerencias.")
        with a2:
            ui.titulo_seccion("YouTube", "Ideal para detectar demanda de contenido en video.")
            ui.chips(yt_sug, clasificar_intencion, "YouTube no devolvió sugerencias.")

    with tabs["❓ Preguntas"]:
        ui.titulo_seccion("Preguntas que hace la gente",
                          "Autocompletado anteponiendo qué, cómo, por qué... Usalas para FAQs, H2 o artículos.")
        if usar_preguntas:
            ui.chips(preguntas, vacio="No se encontraron preguntas.")
        else:
            st.caption("Activá «Buscar preguntas» en la barra lateral.")

    with tabs["🔗 Temas y entidades"]:
        t1, t2 = st.columns([3, 2], gap="large")
        with t1:
            ui.titulo_seccion("Temas relacionados",
                              "Búsquedas vecinas que ya no contienen tu palabra clave: ideas para clusters.")
            if usar_expansion:
                ui.chips(temas, clasificar_intencion, "No se encontraron temas de segundo nivel.")
            else:
                st.caption("Activá «Buscar temas relacionados» en la barra lateral.")
        with t2:
            ui.titulo_seccion("Entidades en Wikipedia",
                              "Conceptos que Google entiende como «cosas»: sirven para dar contexto semántico.")
            if wiki_error:
                st.caption(f"No se pudo consultar Wikipedia: {wiki_error}")
            elif wiki:
                ui.chips_links(wiki)
            else:
                st.caption("No se encontraron temas en Wikipedia.")

    for err in dict.fromkeys(errores_dfs):
        st.warning(err)
    if costo_dfs:
        st.caption(f"💲 Costo informado por DataForSEO para esta búsqueda: US$ {costo_dfs:.3f}. "
                   "Si se repite dentro de las 24 h sale de la caché y no se vuelve a cobrar.")

ui.footer(_secret("CONTACT_EMAIL"), LINKEDIN)
