# Extração de texto de PDF. Implementação única, usada pelo Discord, pelo indexer
# e pela ferramenta ler_pdf — antes cada um desses três tinha a sua própria cópia.

import base64
import io
import logging
import os
from pathlib import Path

from pypdf import PdfReader

import config
from .common import ToolError

logger = logging.getLogger("sh3ll.tools.pdf")


# ler_pdf dá ao modelo acesso de leitura ao disco. Sem esta lista ele lê qualquer
# PDF da máquina, inclusive se um usuário de servidor público pedir por prompt
# injection. Lista vazia desliga a restrição. Separe as pastas com ";" no Windows.
def pastas_permitidas() -> tuple[Path, ...]:
    return tuple(
        Path(p).resolve()
        for p in os.getenv("SH3LL_PDF_PASTAS", "").split(os.pathsep)
        if p.strip()
    )


PASTAS_PERMITIDAS = pastas_permitidas()


# truncar=False preserva o documento inteiro. É o que o indexer precisa: cortar o
# texto na indexação perderia conteúdo sem avisar ninguém.
def extrair_texto_dados(dados_bytes: bytes, *, truncar: bool = True) -> str:
    if len(dados_bytes) > config.MAX_PDF_BYTES:
        raise ToolError(
            f"PDF muito grande ({len(dados_bytes) / 1_000_000:.1f} MB). "
            f"O limite é {config.MAX_PDF_BYTES / 1_000_000:.0f} MB."
        )

    try:
        leitor = PdfReader(io.BytesIO(dados_bytes))
    except Exception as e:
        raise ToolError(f"Não foi possível ler o PDF: {e}")

    paginas = leitor.pages
    if not paginas:
        raise ToolError("O PDF parece estar vazio ou corrompido.")

    partes = []
    for i, pagina in enumerate(paginas):
        try:
            texto = pagina.extract_text()
            if texto:
                partes.append(texto)
        except Exception as e:
            logger.warning("Falha ao extrair texto da página %d: %s", i + 1, e)

    texto_completo = "\n".join(partes)

    if not texto_completo.strip():
        raise ToolError(
            "Não foi possível extrair texto legível do PDF. Ele pode conter apenas imagens."
        )

    if truncar and len(texto_completo) > config.MAX_CHARS_PDF:
        texto_completo = (
            texto_completo[: config.MAX_CHARS_PDF]
            + "\n\n... [conteúdo truncado, o PDF é muito longo]"
        )

    return texto_completo.strip()


# Lê um PDF do disco. Confere extensão e allowlist antes de abrir o arquivo.
def extrair_texto_arquivo(caminho: str, *, truncar: bool = True) -> str:
    caminho_path = Path(caminho)

    if caminho_path.suffix.lower() != ".pdf":
        raise ToolError(f"O arquivo não é um PDF: {caminho}")

    resolvido = caminho_path.resolve()
    if PASTAS_PERMITIDAS and not any(
        resolvido == pasta or pasta in resolvido.parents for pasta in PASTAS_PERMITIDAS
    ):
        logger.warning("Acesso negado a PDF fora das pastas permitidas | caminho=%s", resolvido)
        raise ToolError("acesso negado: este PDF está fora das pastas permitidas.")

    if not resolvido.exists():
        raise ToolError(f"Arquivo não encontrado: {caminho}")

    return extrair_texto_dados(resolvido.read_bytes(), truncar=truncar)


# Porta de entrada da ferramenta. Aceita bytes em base64 (anexos do Discord)
# ou um caminho no disco (indexação local). Um dos dois é obrigatório.
def executar(dados_base64: str | None = None, caminho: str | None = None) -> str:
    if dados_base64:
        try:
            dados_bytes = base64.b64decode(dados_base64, validate=True)
        except Exception as e:
            raise ToolError(f"Dados base64 inválidos: {e}")
        return extrair_texto_dados(dados_bytes)

    if caminho:
        return extrair_texto_arquivo(caminho)

    raise ToolError("Forneça 'dados_base64' ou 'caminho' para extrair o PDF.")


SCHEMA = {
    "type": "function",
    "function": {
        "name": "ler_pdf",
        "description": (
            "Lê o conteúdo de um arquivo PDF no disco e extrai o texto. "
            "Use esta ferramenta quando for necessário ler um PDF do disco local para resumir, analisar ou responder perguntas. "
            "Nota: quando o usuário envia um PDF pelo Discord, o texto já é extraído automaticamente — "
            "não é preciso usar esta ferramenta nesse caso. "
            "Aceita um caminho de arquivo (caminho) ou bytes codificados em base64 (dados_base64). "
            "Retorna o texto extraído do PDF."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "dados_base64": {
                    "type": "string",
                    "description": "Bytes do PDF codificados em base64.",
                },
                "caminho": {
                    "type": "string",
                    "description": "Caminho absoluto de um arquivo PDF no disco.",
                },
            },
        },
    },
}
