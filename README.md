# 🔍 Keyword Explorer Educativo

Esta herramienta está pensada para ayudar a estudiantes de SEO a investigar palabras clave y tópicos de forma didáctica y accesible. La parte básica es gratuita; con una cuenta de [DataForSEO](https://dataforseo.com) suma volumen de búsqueda, dificultad, CPC e intención.

---

## ¿Qué permite hacer?

**Gratis (sin configurar nada):**

- Obtener **sugerencias de búsqueda** desde el autocompletado de Google y YouTube.
- Descubrir **preguntas** reales alrededor de un tema (qué, cómo, por qué, para qué...).
- Ver **temas y entidades** relacionadas desde Wikipedia, en el idioma elegido.
- Hacer una **expansión semántica**: temas vecinos que ya no contienen la palabra semilla.
- **Clasificar por intención** (informacional, comercial, transaccional, navegacional) con reglas simples.
- Descargar todo en un **CSV** con la fuente de cada palabra clave.

**Con DataForSEO:**

- **Métricas de la palabra semilla**: volumen mensual, dificultad (KD), CPC, competencia e intención.
- **Ideas con volumen**: las 50 variaciones long tail con más volumen, con tendencia de 12 meses.
- **Métricas para toda la lista**: volumen, KD e intención para lo que encontraron las secciones gratuitas.

---

## Cómo usar

1. Cloná este repositorio.
2. Instalá las dependencias:

   ```bash
   pip install -r requirements.txt
   ```

3. (Opcional) Configurá DataForSEO: copiá `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml` y completá tus credenciales de API.
4. Corré la app:

   ```bash
   streamlit run app.py
   ```

5. Elegí país e idioma en la barra lateral, escribí una palabra clave y presioná Enter.

### Publicarla en Streamlit Community Cloud

Pegá el contenido de `secrets.toml.example` (con tus datos) en **Settings → Secrets** de la app. No subas `secrets.toml` al repo: ya está en `.gitignore`.

---

## Costos y control de uso de DataForSEO

DataForSEO cobra por consulta (US$ 0,012) más un pequeño monto por resultado (US$ 0,00012), con los precios de diciembre de 2026. Cada búsqueda hace como máximo dos consultas:

| Consulta | Costo aproximado |
|---|---|
| Ideas con volumen (50 resultados) | ~US$ 0,018 |
| Métricas para toda la lista (solo lo que no se midió antes) | ~US$ 0,015 |
| **Búsqueda completa** | **~US$ 0,03** |

Desactivando "Métricas para toda la lista" en la barra lateral, una búsqueda cuesta ~US$ 0,018. La app muestra al final de cada búsqueda el costo real que informa la API.

Para que una app pública no consuma tu saldo:

- **`APP_ACCESS_CODE`**: si está configurado, las métricas solo se activan con ese código (por ejemplo, para compartirlo con tus alumnos).
- **`DFS_MAX_BUSQUEDAS_POR_SESION`**: limita cuántas búsquedas con métricas puede hacer cada sesión (10 por defecto).
- **Caché de 24 h**: si alguien repite una búsqueda (mismo país e idioma), no se vuelve a cobrar.
- Cualquiera puede usar **sus propias credenciales** desde la barra lateral; en ese caso no aplica el límite y el costo va a su cuenta.

---

## Limitaciones a tener en cuenta

- DataForSEO no tiene datos de todas las palabras clave, sobre todo las muy long tail. En esos casos la intención se estima con **reglas simples**: es un punto de partida, y la forma correcta de confirmarla es mirar qué tipo de páginas rankean.
- Las métricas de la lista necesitan un país: con "Global" solo funcionan las ideas con volumen.
