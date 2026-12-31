# Fonte única de configuração do SH3LL.
# Modelos, caminhos e limites que antes viviam duplicados em llm.py, indexer.py,
# consult.py e modules/conhecimento.py moram aqui. Tudo dá pra sobrescrever pelo .env.

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ_PROJETO = Path(__file__).resolve().parent

load_dotenv(dotenv_path=RAIZ_PROJETO / ".env")

# ---------------------------------------------------------------- Discord

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
LIMITE_MENSAGEM_DISCORD = 2000


# Lê os IDs do dono. Se não vier nada do ambiente, devolve tupla vazia
# (e o $reload simplesmente fica indisponível, sem quebrar o boot).
def parse_owner_ids() -> tuple[int, ...]:
    ids: list[int] = []
    for pedaco in os.getenv("OWNER_IDS", "").split(","):
        pedaco = pedaco.strip()
        if not pedaco:
            continue
        try:
            ids.append(int(pedaco))
        except ValueError:
            continue
    return tuple(ids)


OWNER_IDS = parse_owner_ids()

# ---------------------------------------------------------------- Ollama

OLLAMA_URL = os.getenv("SH3LL_OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
# O projeto não embute nome de modelo: quem instala escolhe o seu.
# Por isso estes dois começam vazios e são obrigatórios — ver exigir().
OLLAMA_MODEL = os.getenv("SH3LL_MODEL", "").strip()
OLLAMA_TIMEOUT = (3.0, float(os.getenv("SH3LL_TIMEOUT_LEITURA", "180")))
OLLAMA_MAX_RETRIES = 3
OLLAMA_BACKOFF_FACTOR = 0.5

# Modelo do harness de teste do RAG. Segue o modelo principal se não for definido.
MODELO_GERACAO = os.getenv("SH3LL_RAG_MODEL", OLLAMA_MODEL)

# ---------------------------------------------------------------- Inferência
#
# Ajustes pensados para placa de 6 GB. Para conferir o efeito real, rode
# `ollama ps` depois de uma mensagem: a coluna PROCESSOR mostra a divisão
# entre CPU e placa, e SIZE mostra o consumo total.
#
# Depende de duas variáveis do servidor Ollama (não do bot):
#   OLLAMA_FLASH_ATTENTION=1
#   OLLAMA_KV_CACHE_TYPE=q8_0
# Sem attention flash, o cache quantizado não é aplicado.

OLLAMA_NUM_CTX = int(os.getenv("SH3LL_NUM_CTX", "16384"))
OLLAMA_NUM_PREDICT = int(os.getenv("SH3LL_NUM_PREDICT", "900"))
OLLAMA_TEMPERATURE = float(os.getenv("SH3LL_TEMPERATURE", "0.65"))
OLLAMA_TOP_P = float(os.getenv("SH3LL_TOP_P", "0.9"))
OLLAMA_REPEAT_PENALTY = float(os.getenv("SH3LL_REPEAT_PENALTY", "1.05"))
OLLAMA_KEEP_ALIVE = os.getenv("SH3LL_KEEP_ALIVE", "10m")

# Quantas camadas vão para a placa. Vazio significa "deixa o Ollama decidir",
# que é o certo: ele mede a VRAM livre e descarrega o máximo que couber.
# O valor fixo que estava aqui (15 de ~36 camadas) era o que prendia 58% do
# modelo na CPU. Só preencha se estiver medindo o efeito.
_camadas = os.getenv("SH3LL_NUM_GPU", "").strip()
OLLAMA_NUM_GPU = int(_camadas) if _camadas else None

# Modo de raciocínio. Quando ligado, o prefixo /no_think some do prompt de
# sistema — antes os dois se contradiziam.
OLLAMA_THINK = os.getenv("SH3LL_THINK", "1").strip().lower() in ("1", "true", "sim", "yes")


# Monta o bloco de opções da requisição, omitindo o que não foi configurado.
def opcoes_inferencia() -> dict:
    opcoes = {
        "temperature": OLLAMA_TEMPERATURE,
        "num_predict": OLLAMA_NUM_PREDICT,
        "num_ctx": OLLAMA_NUM_CTX,
        "top_p": OLLAMA_TOP_P,
        "repeat_penalty": OLLAMA_REPEAT_PENALTY,
    }
    if OLLAMA_NUM_GPU is not None:
        opcoes["num_gpu"] = OLLAMA_NUM_GPU
    return opcoes

# ---------------------------------------------------------------- RAG

PASTA_CHROMA = str(RAIZ_PROJETO / "chroma_db")
NOME_COLECAO = os.getenv("SH3LL_COLECAO", "wikipedia_subset")
MODELO_EMBEDDING = os.getenv("SH3LL_EMBEDDING_MODEL", "").strip()

CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200

# ---------------------------------------------------------------- PDF

MAX_PDF_BYTES = 10_000_000  # 10 MB, o mesmo teto de anexo do Discord

# Um PDF inteiro quase nunca cabe na janela de contexto. 24k caracteres dão uns
# 6-8k tokens, que somados ao prompt de sistema, aos esquemas  oito ferramentas
# e ao histórico é o que sobra de folga em 16k tokens.
MAX_CHARS_PDF = int(os.getenv("SH3LL_MAX_CHARS_PDF", "24000"))

# ---------------------------------------------------------------- Anexos de texto

EXTENSOES_TEXTO = (".txt", ".md", ".log", ".csv", ".py", ".json")
EXTENSOES_PDF = (".pdf",)
MAX_ANEXO_TEXTO_BYTES = 200_000

# ---------------------------------------------------------------- Validação

_OBRIGATORIAS = {
    "DISCORD_TOKEN": lambda: DISCORD_TOKEN,
    "SH3LL_MODEL": lambda: OLLAMA_MODEL,
    "SH3LL_EMBEDDING_MODEL": lambda: MODELO_EMBEDDING,
}


# Confere o que é obrigatório antes de subir. Sem isso a ausência de um modelo só
# apareceria como um erro incompreensível vindo de dentro do Ollama.
def exigir(*nomes: str) -> None:
    desconhecidas = [n for n in nomes if n not in _OBRIGATORIAS]
    if desconhecidas:
        raise KeyError(f"Variáveis desconhecidas: {', '.join(desconhecidas)}")

    ausentes = [nome for nome in nomes if not _OBRIGATORIAS[nome]()]
    if not ausentes:
        return

    raise SystemExit(
        "Faltam variáveis obrigatórias no .env: "
        + ", ".join(ausentes)
        + f"\nCopie {RAIZ_PROJETO / '.env.example'} para .env e preencha."
    )
