from datetime import datetime
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime,
    Boolean,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DATABASE_URL = "sqlite:///clipping.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Client(Base):
    """Represents a client/case being monitored by the team."""
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False)
    search_keywords = Column(String(500), nullable=False)  # e.g. '"Nombre Cliente" OR "Empresa"'
    assigned_worker = Column(String(100), default="General")
    created_at = Column(DateTime, default=datetime.utcnow)

    articles = relationship("Article", back_populates="client", cascade="all, delete-orphan")


class MediaGlossary(Base):
    """Organic glossary mapping domains/brands to Medio de comunicación, Marca, País, and TIER."""
    __tablename__ = "media_glossary"

    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String(255), unique=True, nullable=False, index=True)  # e.g. cincodias.elpais.com
    media_outlet = Column(String(255), nullable=False)  # e.g. El País
    brand = Column(String(255), nullable=False)         # e.g. Cinco Días (or same as media_outlet if no sub-brand)
    country = Column(String(100), nullable=False)       # In Spanish, e.g. España
    tier = Column(Integer, nullable=False, default=2)   # 1, 2, or 3
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Article(Base):
    """Individual clipped publication matching Ballesteros's exact Spanish schema."""
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("client_id", "url", name="uq_client_article_url"),
    )

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)

    # Exact spreadsheet fields (exported in Spanish)
    year = Column(Integer, nullable=False)                     # Año
    pub_date = Column(Date, nullable=False)                    # Fecha (DD/MM/YYYY on export)
    media_outlet = Column(String(255), nullable=False)         # Medio de comunicación
    brand = Column(String(255), nullable=False)                # Marca
    country = Column(String(100), nullable=False)              # País de origen del medio
    tier = Column(Integer, nullable=False)                     # TIER (1, 2, or 3)
    headline = Column(Text, nullable=False)                    # Titular (in Spanish)
    url = Column(Text, nullable=False)                         # Hyperlink target for Titular
    journalist = Column(String(255), nullable=False)           # Periodista (name, agency, "IA", or "Redacción")
    relevance = Column(String(50), nullable=False)             # "Objeto de la noticia" or "Tangencial"

    # Metadata for internal filtering & AI reports
    original_language = Column(String(50), default="es")
    snippet = Column(Text, default="")
    is_opinion = Column(Boolean, default=False)                # True = excluded from clipping export
    created_at = Column(DateTime, default=datetime.utcnow)

    client = relationship("Client", back_populates="articles")


def init_db():
    """Creates all tables if they don't exist yet."""
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully: clipping.db")