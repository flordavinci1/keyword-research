"""Componentes visuales de la app, solo con elementos nativos de Streamlit.

Los colores generales vienen del tema en .streamlit/config.toml.
"""

from __future__ import annotations

import re

import streamlit as st

# Intención -> color de badge de Streamlit (blue, green, orange, red, violet, gray)
COLORES_INTENCION = {
    "📘 Informacional": "blue",
    "🛒 Comercial (investigación)": "violet",
    "💳 Transaccional": "green",
    "🧭 Navegacional": "orange",
}


def _limpio(texto: str) -> str:
    """Quita caracteres que rompen el markdown de los badges."""
    return re.sub(r"[\[\]\\*_`<>]", "", str(texto))


def hero():
    st.markdown(":violet-badge[Crawla Co.lab · Herramienta gratuita]")
    st.title("🔍 Keyword Explorer")
    st.markdown(
        "Partí de una palabra clave y descubrí cómo busca la gente: variaciones, preguntas, "
        "temas relacionados e intención de búsqueda. Todo en un solo lugar y descargable."
    )


def bienvenida():
    pasos = [
        ("1️⃣", "Escribí una semilla",
         "Un tema amplio funciona mejor: «compostaje», «zapatillas running», «seguro de auto»."),
        ("2️⃣", "Elegí país e idioma", "Las búsquedas cambian mucho entre Argentina, México o España."),
        ("3️⃣", "Explorá y descargá", "Recorré las pestañas, filtrá por intención y bajá todo en CSV."),
    ]
    for col, (icono, titulo, texto) in zip(st.columns(3), pasos):
        with col.container(border=True, height="stretch"):
            st.markdown(f"#### {icono} {titulo}")
            st.caption(texto)

    st.subheader("Qué vas a encontrar")
    que = [
        ("🔤", "Autocompletado", "Lo que Google y YouTube sugieren mientras la gente escribe."),
        ("❓", "Preguntas", "Dudas reales para FAQs, títulos y H2."),
        ("🔗", "Temas relacionados", "Temas vecinos y entidades de Wikipedia para pensar clusters."),
        ("🧭", "Intención", "Si la búsqueda busca aprender, comparar, comprar o ir a un sitio."),
    ]
    for col, (icono, titulo, texto) in zip(st.columns(4), que):
        with col.container(border=True, height="stretch"):
            st.markdown(f"**{icono} {titulo}**")
            st.caption(texto)


def encabezado_resultados(query: str, pais: str, idioma: str, con_metricas: bool,
                          intencion: str | None = None):
    st.subheader(f"Resultados para «{query}»")
    modo = ":green-badge[Con métricas de DataForSEO]" if con_metricas else ":gray-badge[Modo gratuito]"
    badge_intencion = ""
    if intencion in COLORES_INTENCION:
        badge_intencion = f" :{COLORES_INTENCION[intencion]}-badge[Intención: {_limpio(intencion.split(' ', 1)[1])}]"
    st.markdown(f":gray-badge[{_limpio(pais)}] :gray-badge[{_limpio(idioma)}] {modo}{badge_intencion}")


def tarjetas_kpi(items: list[tuple[str, str, str | None]]):
    """items: (etiqueta, valor, ayuda)."""
    for col, (etiqueta, valor, ayuda) in zip(st.columns(len(items)), items):
        col.metric(etiqueta, valor, help=ayuda, border=True)


def barra_intencion(conteo: dict[str, int]):
    total = sum(conteo.values()) or 1
    orden = [k for k in COLORES_INTENCION if conteo.get(k)]
    st.markdown("**Mapa de intención** &nbsp; " + " ".join(
        f":{COLORES_INTENCION[k]}-badge[{_limpio(k.split(' ', 1)[1])}: {conteo[k]} · {conteo[k] / total:.0%}]"
        for k in orden
    ))


def titulo_seccion(titulo: str, subtitulo: str | None = None):
    st.markdown(f"**{titulo}**")
    if subtitulo:
        st.caption(subtitulo)


def chips(items, clasificar=None, vacio="Sin resultados."):
    if not items:
        st.caption(vacio)
        return
    st.markdown(" ".join(
        f":{COLORES_INTENCION.get(clasificar(it), 'gray') if clasificar else 'gray'}-badge[{_limpio(it)}]"
        for it in items
    ))


def chips_links(items: list[dict]):
    st.markdown("\n".join(f"- 📖 [{_limpio(w['titulo'])}]({w['url']})" for w in items))


def footer(email: str | None, linkedin: str):
    st.divider()
    with st.container(horizontal_alignment="center"):
        st.markdown(
            "✨ Esta herramienta fue creada con fines educativos y de asistencia a profesionales "
            "que están comenzando en SEO."
        )
        contacto = f" Escribime a {email}." if email else ""
        st.markdown(
            "💌 ¿Te sirvió? ¿Tenés alguna sugerencia? ¿Querés charlar sobre SEO, comunicación digital "
            f"o IA aplicada?{contacto}"
        )
        st.link_button("🌐 Conectá conmigo en LinkedIn", linkedin, type="primary")
