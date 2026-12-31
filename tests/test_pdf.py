import base64

import pytest

from modules import pdf
from modules.common import ToolError


def test_nega_caminho_fora_da_allowlist(tmp_path, monkeypatch):
    permitida = tmp_path / "permitida"
    permitida.mkdir()
    alvo = tmp_path / "fora.pdf"
    alvo.write_bytes(b"%PDF-1.4 falso")

    monkeypatch.setattr(pdf, "PASTAS_PERMITIDAS", (permitida,))

    with pytest.raises(ToolError, match="acesso negado"):
        pdf.extrair_texto_arquivo(str(alvo))


def test_aceita_caminho_dentro_da_allowlist(tmp_path, monkeypatch):
    permitida = tmp_path / "permitida"
    permitida.mkdir()
    alvo = permitida / "dentro.pdf"
    alvo.write_bytes(b"%PDF-1.4 falso")

    monkeypatch.setattr(pdf, "PASTAS_PERMITIDAS", (permitida,))

    # Passa pela allowlist e falha só na leitura do PDF inválido.
    with pytest.raises(ToolError, match="Não foi possível ler o PDF"):
        pdf.extrair_texto_arquivo(str(alvo))


def test_allowlist_vazia_nao_restringe(tmp_path, monkeypatch):
    """Sem SH3LL_PDF_PASTAS o comportamento é irrestrito (compatível com o anterior)."""
    alvo = tmp_path / "doc.pdf"
    alvo.write_bytes(b"conteudo que nao e um pdf")
    monkeypatch.setattr(pdf, "PASTAS_PERMITIDAS", ())

    with pytest.raises(ToolError, match="Não foi possível ler o PDF"):
        pdf.extrair_texto_arquivo(str(alvo))


def test_rejeita_extensao_nao_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "PASTAS_PERMITIDAS", ())
    alvo = tmp_path / "notas.txt"
    alvo.write_text("texto simples", encoding="utf-8")

    with pytest.raises(ToolError, match="não é um PDF"):
        pdf.extrair_texto_arquivo(str(alvo))


def test_rejeita_arquivo_inexistente(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "PASTAS_PERMITIDAS", ())

    with pytest.raises(ToolError, match="Arquivo não encontrado"):
        pdf.extrair_texto_arquivo(str(tmp_path / "fantasma.pdf"))


def test_rejeita_base64_invalido():
    with pytest.raises(ToolError, match="base64 inválidos"):
        pdf.executar(dados_base64="isso não é base64!")


def test_rejeita_chamada_sem_argumentos():
    with pytest.raises(ToolError, match="Forneça"):
        pdf.executar()


def test_rejeita_pdf_acima_do_limite_de_bytes(monkeypatch):
    import config

    monkeypatch.setattr(config, "MAX_PDF_BYTES", 16)
    payload = base64.b64encode(b"%PDF-1.4" + b"0" * 1024).decode("ascii")

    with pytest.raises(ToolError, match="muito grande"):
        pdf.executar(dados_base64=payload)


def test_truncamento_aplica_limite_de_caracteres(monkeypatch):
    """PDFs longos são cortados para caber em num_ctx; truncar=False preserva tudo."""
    import config

    texto = "linha de conteudo do pdf\n" * 4000
    monkeypatch.setattr(config, "MAX_CHARS_PDF", 500)

    class PaginaFalsa:
        def extract_text(self):
            return texto

    class LeitorFalso:
        def __init__(self, *args, **kwargs):
            self.pages = [PaginaFalsa()]

    monkeypatch.setattr(pdf, "PdfReader", LeitorFalso)
    dados = b"%PDF-1.4 falso"

    truncado = pdf.extrair_texto_dados(dados)
    assert "[conteúdo truncado" in truncado
    assert len(truncado) < len(texto)

    inteiro = pdf.extrair_texto_dados(dados, truncar=False)
    assert "[conteúdo truncado" not in inteiro
    assert len(inteiro) == len(texto.strip())
