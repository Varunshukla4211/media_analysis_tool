import streamlit as st
import pandas as pd
from model import init_db, SessionLocal, Client, Article, MediaGlossary
from collector import fetch_google_news_rss
from categorizer import process_and_save_articles
from exporter import build_clipping_excel, generate_spanish_report

st.set_page_config(
    page_title="Ballesteros | Media Clipping Tool",
    page_icon="📰",
    layout="wide",
)

# Make sure database tables exist on startup
# Run DB initialization only ONCE per app startup (prevents race condition)
@st.cache_resource
def setup_database():
    init_db()

setup_database()

st.title("📰 Ballesteros Comunicación de Litigios — Clipping Tool")
st.caption("Automatización de clipping diario, glosario de medios y generación de informes en español.")

db = SessionLocal()

# ---------------- SIDEBAR: Client & Worker Management ----------------
st.sidebar.header("Gestión de Clientes")

with st.sidebar.expander("➕ Añadir nuevo cliente / caso", expanded=False):
    new_name = st.text_input("Nombre del cliente")
    new_keywords = st.text_input("Palabras clave de búsqueda", placeholder='Ej: "Nombre Cliente" OR "Empresa"')
    new_worker = st.text_input("Trabajador asignado", value="Equipo")
    if st.button("Guardar cliente"):
        if new_name.strip() and new_keywords.strip():
            exists = db.query(Client).filter(Client.name == new_name.strip()).first()
            if exists:
                st.warning("Este cliente ya existe.")
            else:
                db.add(Client(
                    name=new_name.strip(),
                    search_keywords=new_keywords.strip(),
                    assigned_worker=new_worker.strip() or "Equipo",
                ))
                db.commit()
                st.success(f"Cliente '{new_name.strip()}' añadido.")
                st.rerun()
        else:
            st.error("Introduce el nombre y las palabras clave.")

clients = db.query(Client).order_by(Client.name.asc()).all()

if not clients:
    st.info("👈 Añade tu primer cliente en la barra lateral para empezar a recopilar publicaciones.")
    db.close()
    st.stop()

client_options = {f"{c.name} ({c.assigned_worker})": c for c in clients}
selected_label = st.sidebar.selectbox("Selecciona un cliente", list(client_options.keys()))
selected_client = client_options[selected_label]

st.sidebar.markdown("---")
st.sidebar.write(f"**Búsqueda:** `{selected_client.search_keywords}`")

# ---------------- MAIN TABS ----------------
tab_clipping, tab_report, tab_glossary = st.tabs([
    "📋 Clipping Diario y Exportación",
    "📊 Informe en Español",
    "🗂️ Glosario de Medios",
])

with tab_clipping:
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
    with col1:
        st.subheader(f"Caso: {selected_client.name}")
    with col2:
        search_lang = st.selectbox("Idioma RSS", ["es", "en", "fr"], index=0)
    with col3:
        search_country = st.selectbox("País RSS", ["ES", "GB", "US", "FR"], index=0)
    with col4:
        max_items = st.number_input("Máx. artículos", min_value=5, max_value=50, value=15, step=5)

    if st.button("🚀 Ejecutar Clipping Diario", type="primary"):
        with st.spinner("Buscando noticias públicas y analizando con Gemini AI..."):
            try:
                raw_articles = fetch_google_news_rss(
                    query=selected_client.search_keywords,
                    language=search_lang,
                    country=search_country,
                    max_results=int(max_items),
                )
                saved, skipped = process_and_save_articles(selected_client.id, raw_articles)
                st.success(f"¡Listo! {saved} nuevas publicaciones guardadas ({skipped} duplicadas omitidas).")
                st.rerun()
            except Exception as e:
                st.error(f"Error al ejecutar el clipping: {e}")

    # Load informative articles chronologically
    articles = (
        db.query(Article)
        .filter(Article.client_id == selected_client.id, Article.is_opinion == False)
        .order_by(Article.pub_date.asc(), Article.id.asc())
        .all()
    )

    if articles:
        rows = [
            {
                "Año": a.year,
                "Fecha": a.pub_date.strftime("%d/%m/%Y"),
                "Medio de comunicación": a.media_outlet,
                "Marca": a.brand,
                "País de origen del medio": a.country,
                "TIER": a.tier,
                "Titular": a.headline,
                "Periodista": a.journalist,
                "Objeto de la noticia/Tangencial": a.relevance,
                "Enlace": a.url,
            }
            for a in articles
        ]
        df = pd.DataFrame(rows)

        st.dataframe(
            df,
            use_container_width=True,
            column_config={
                "Enlace": st.column_config.LinkColumn("Enlace", display_text="Abrir noticia"),
            },
        )

        # Download Excel ready for Google Sheets
        excel_bytes, filename = build_clipping_excel(selected_client.id)
        st.download_button(
            label="📥 Descargar Excel (.xlsx) para Google Sheets",
            data=excel_bytes,
            file_name=filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        st.info("No hay publicaciones informativas guardadas para este cliente aún.")

with tab_report:
    st.subheader("Generador Automático de Informes (Español)")
    if st.button("📝 Generar Informe de Cobertura"):
        with st.spinner("Redacting informe en español con Gemini..."):
            try:
                report_md = generate_spanish_report(selected_client.id)
                st.session_state[f"report_{selected_client.id}"] = report_md
            except Exception as e:
                st.error(f"Error al generar el informe: {e}")

    report_key = f"report_{selected_client.id}"
    if report_key in st.session_state:
        st.markdown(st.session_state[report_key])
        st.download_button(
            label="📥 Descargar Informe (.md)",
            data=st.session_state[report_key].encode("utf-8"),
            file_name=f"informe_{selected_client.name.replace(' ', '_')}.md",
            mime="text/markdown",
        )

with tab_glossary:
    st.subheader("Glosario Orgánico de Medios")
    glossary_items = db.query(MediaGlossary).order_by(MediaGlossary.media_outlet.asc()).all()
    if glossary_items:
        g_rows = [
            {
                "Dominio": g.domain,
                "Medio de comunicación": g.media_outlet,
                "Marca": g.brand,
                "País": g.country,
                "TIER": g.tier,
            }
            for g in glossary_items
        ]
        st.dataframe(pd.DataFrame(g_rows), use_container_width=True)
    else:
        st.info("El glosario crecerá automáticamente a medida que ejecutes el clipping.")

db.close()