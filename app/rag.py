"""Indexação do PDF e recuperação vetorial no Qdrant."""

import hashlib
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse
from app.config import RAIZ, ler

COLECAO = "biblioteca_pdf"


def recuperar(pergunta):
    pdf = Path(ler("FAQ_PDF_PATH", "material/informacoes_biblioteca.pdf"))
    if not pdf.is_absolute():
        pdf = RAIZ / pdf
    conteudo = pdf.read_bytes()
    fingerprint = hashlib.sha256(conteudo).hexdigest()
    url = ler("QDRANT_URL")
    porta = urlsplit(url).port
    if porta is None and urlsplit(url).scheme == "https":
        porta = 443
    cliente = QdrantClient(url=url, port=porta or 6333, api_key=ler("QDRANT_API_KEY"),
                           timeout=10, check_compatibility=False)
    if not cliente.collection_exists(COLECAO):
        try:
            cliente.create_collection(
                collection_name=COLECAO,
                vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE),
            )
        except UnexpectedResponse:
            # Outra chamada pode ter criado a coleção simultaneamente.
            if not cliente.collection_exists(COLECAO):
                raise
    info = cliente.get_collection(COLECAO)
    vetores_existentes = info.config.params.vectors
    if not isinstance(vetores_existentes, models.VectorParams) or vetores_existentes.size != 768 or vetores_existentes.distance != models.Distance.COSINE:
        raise ValueError("A coleção biblioteca_pdf já existe com configuração vetorial incompatível; não foi modificada.")
    if "pdf_hash" not in (info.payload_schema or {}):
        cliente.create_payload_index(collection_name=COLECAO, field_name="pdf_hash",
                                     field_schema=models.PayloadSchemaType.KEYWORD, wait=True)
    embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-2-preview", google_api_key=ler("GEMINI_API_KEY")
    )
    filtro = models.Filter(must=[models.FieldCondition(key="pdf_hash", match=models.MatchValue(value=fingerprint))])
    if cliente.count(collection_name=COLECAO, count_filter=filtro, exact=True).count == 0:
        texto = "\n".join(p.extract_text() or "" for p in PdfReader(pdf).pages)
        trechos = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=100).split_text(texto)
        if not trechos:
            raise ValueError("O PDF não contém texto extraível.")
        vetores = embeddings.embed_documents(trechos, output_dimensionality=768)
        pontos = [models.PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{fingerprint}:{i}")),
            vector=vetor, payload={"texto": trecho, "pdf_hash": fingerprint},
        ) for i, (trecho, vetor) in enumerate(zip(trechos, vetores))]
        cliente.upsert(collection_name=COLECAO, points=pontos, wait=True)
    vetor = embeddings.embed_query(pergunta, output_dimensionality=768)
    resultado = cliente.query_points(collection_name=COLECAO, query=vetor, query_filter=filtro,
                                    limit=3, with_payload=True)
    return [p.payload["texto"] for p in resultado.points if p.payload and "texto" in p.payload]
