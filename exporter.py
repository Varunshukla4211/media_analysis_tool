import io
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from dotenv import load_dotenv
from google import genai
from model import SessionLocal, Client, Article

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
client_ai = genai.Client(api_key=api_key) if api_key else None
MODEL_NAME = "gemini-3.8-flash"

# Exact required Spanish column headers from Ballesteros's PDF
HEADERS = [
    "Año",
    "Fecha",
    "Medio de comunicación",
    "Marca",
    "País de origen del medio",
    "TIER",
    "Titular",
    "Periodista",
    "Objeto de la noticia/Tangencial",
]


def build_clipping_excel(client_id: int) -> tuple[bytes, str]:
    """
    Exports all informative (non-opinion) articles for a client into an Excel (.xlsx) file
    ordered chronologically (oldest at top, newest at bottom), with clickable hyperlinks on Titular.
    Returns (file_bytes, filename).
    """
    db = SessionLocal()
    try:
        db_client = db.query(Client).filter(Client.id == client_id).first()
        if not db_client:
            raise ValueError(f"Client ID {client_id} not found.")

        # Chronological order: oldest first, most recent last
        articles = (
            db.query(Article)
            .filter(Article.client_id == client_id, Article.is_opinion == False)
            .order_by(Article.pub_date.asc(), Article.id.asc())
            .all()
        )

        wb = Workbook()
        ws = wb.active
        ws.title = "Clipping"

        # Header styling
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        ws.append(HEADERS)
        for col_idx in range(1, len(HEADERS) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # Write rows
        link_font = Font(color="0563C1", underline="single")
        for row_idx, art in enumerate(articles, start=2):
            ws.cell(row=row_idx, column=1, value=art.year)
            ws.cell(row=row_idx, column=2, value=art.pub_date.strftime("%d/%m/%Y"))
            ws.cell(row=row_idx, column=3, value=art.media_outlet)
            ws.cell(row=row_idx, column=4, value=art.brand)
            ws.cell(row=row_idx, column=5, value=art.country)
            ws.cell(row=row_idx, column=6, value=art.tier)

            # Clickable hyperlink on Titular
            headline_cell = ws.cell(row=row_idx, column=7, value=art.headline)
            if art.url:
                headline_cell.hyperlink = art.url
                headline_cell.font = link_font

            ws.cell(row=row_idx, column=8, value=art.journalist)
            ws.cell(row=row_idx, column=9, value=art.relevance)

        # Auto-adjust column widths for readability
        column_widths = [8, 13, 24, 20, 22, 8, 60, 24, 26]
        for idx, width in enumerate(column_widths, start=1):
            col_letter = ws.cell(row=1, column=idx).column_letter
            ws.column_dimensions[col_letter].width = width

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        safe_name = db_client.name.replace(" ", "_")
        return buffer.getvalue(), f"clipping_{safe_name}.xlsx"
    finally:
        db.close()


def generate_spanish_report(client_id: int) -> str:
    """
    Uses Gemini to write an analytical media coverage report in Spanish
    based on all informative clippings stored for a client.
    """
    if not client_ai:
        raise ValueError("GEMINI_API_KEY is missing. Check your .env file.")

    db = SessionLocal()
    try:
        db_client = db.query(Client).filter(Client.id == client_id).first()
        if not db_client:
            raise ValueError(f"Client ID {client_id} not found.")

        articles = (
            db.query(Article)
            .filter(Article.client_id == client_id, Article.is_opinion == False)
            .order_by(Article.pub_date.asc())
            .all()
        )

        if not articles:
            return "No hay publicaciones informativas registradas para este cliente todavía."

        # Build concise summary table for Gemini
        lines = []
        for a in articles:
            lines.append(
                f"- [{a.pub_date.strftime('%d/%m/%Y')}] {a.media_outlet} ({a.brand}, {a.country}, TIER {a.tier}) | "
                f"Periodista: {a.journalist} | Relevancia: {a.relevance} | Titular: {a.headline}"
            )
        clipping_text = "\n".join(lines)

        prompt = f"""
Eres analista senior de Ballesteros Comunicación de Litigios.
Redacta un INFORME EJECUTIVO DE COBERTURA MEDIÁTICA en español para el cliente: "{db_client.name}".

Datos del clipping (ordenados cronológicamente, solo piezas informativas):
{clipping_text}

Estructura el informe con las siguientes secciones claras:
1. **Resumen Ejecutivo** (volumen total, rango de fechas y valoración general de la cobertura).
2. **Distribución por TIER y Países** (peso de los medios TIER 1, 2 y 3; cobertura nacional en España vs. internacional).
3. **Protagonismo del Cliente** (proporción de noticias donde el cliente es "Objeto de la noticia" frente a "Tangencial").
4. **Principales Medios y Periodistas Clave** (quiénes publican más sobre el caso, presencia de agencias como EFE/Europa Press, Redacción o IA).
5. **Evolución Cronológica y Conclusiones** (tendencias clave y recomendaciones de seguimiento para el equipo).

Redacta en un tono profesional, objetivo y preciso, en español.
"""

        response = client_ai.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
        )
        return response.text
    finally:
        db.close()