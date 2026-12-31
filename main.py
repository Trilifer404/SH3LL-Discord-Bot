import asyncio
import logging
from datetime import datetime
from pathlib import Path

import discord

import config
import modules
import storage
from logging_config import configure_logging
from llm import get_response, reset_historico, reload_modules, verificar_ollama
from modules.common import ToolError
from modules import pdf

# config carrega o .env; precisa vir antes de configure_logging ler SH3LL_LOG_LEVEL.
configure_logging()

logger = logging.getLogger("sh3ll.main")

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

# Cada mensagem dispara uma inferência local. Sem este teto, N usuários simultâneos
# abririam N threads contra um Ollama que só consegue processar uma por vez.
SEMAFORO_INFERENCIA = asyncio.Semaphore(2)


def dividir_mensagem(texto: str, limite: int = config.LIMITE_MENSAGEM_DISCORD) -> list[str]:
    if len(texto) <= limite:
        return [texto]

    partes = []
    while len(texto) > limite:
        corte = texto.rfind("\n\n", 0, limite)
        if corte == -1:
            corte = texto.rfind("\n", 0, limite)
        if corte == -1:
            corte = texto.rfind(" ", 0, limite)
        # corte <= 0 (texto já começa com quebra) emitiria uma parte vazia, que o
        # Discord rejeita com HTTPException; cai no corte duro para garantir progresso.
        if corte <= 0:
            corte = limite

        partes.append(texto[:corte].rstrip())
        texto = texto[corte:].lstrip()

    if texto:
        partes.append(texto)

    return partes


async def extract_asset(attachments) -> str:
    for anexo in attachments:
        nome = anexo.filename.lower()
        if not nome.endswith(config.EXTENSOES_TEXTO):
            continue

        if anexo.size > config.MAX_ANEXO_TEXTO_BYTES:
            logger.warning(
                "Anexo muito grande: %s (%d bytes)", anexo.filename, anexo.size
            )
            continue

        try:
            conteudo = await anexo.read()
            try:
                return conteudo.decode("utf-8").strip()
            except UnicodeDecodeError:
                return conteudo.decode("latin-1").strip()
        except Exception as e:
            logger.warning("Falha ao ler anexo %s: %s", anexo.filename, e)

    return ""


# Devolve (bytes_do_pdf, nome) ou (b"", "") quando não há PDF aproveitável.
# Anexos acima do limite são ignorados com aviso, não derrubam a mensagem.
async def extract_pdf_attachment(attachments) -> tuple[bytes, str]:
    for anexo in attachments:
        nome = anexo.filename.lower()
        if not nome.endswith(config.EXTENSOES_PDF):
            continue

        if anexo.size > config.MAX_PDF_BYTES:
            logger.warning(
                "PDF muito grande: %s (%d bytes)", anexo.filename, anexo.size
            )
            continue

        try:
            dados = await anexo.read()
            logger.info(
                "PDF detectado | arquivo=%s | tamanho=%d bytes", anexo.filename, anexo.size
            )
            return dados, anexo.filename
        except Exception as e:
            logger.warning("Falha ao ler PDF %s: %s", anexo.filename, e)

    return b"", ""



@client.event
async def on_ready():
    await client.change_presence(
        activity=discord.Streaming(
            name="Modular e preciso.",
            url="https://www.twitch.tv/trilifer"))

    llm_ok = await asyncio.to_thread(verificar_ollama)
    base_chroma = Path(config.PASTA_CHROMA)
    base_ok = base_chroma.is_dir() and any(base_chroma.iterdir())

    def linha(rotulo: str, ok: bool, detalhe: str) -> str:
        marca = "OK " if ok else "!! "
        return f"      [{marca}] {rotulo:<20} ......... {detalhe}"

    print(r"""
      ┌──────────────────────────────────────────────┐
      │  S H 3 L L   ::   I N I T I A L I Z I N G    │
      └──────────────────────────────────────────────┘""")
    print(linha("LLM local", llm_ok, config.OLLAMA_MODEL if llm_ok else "OFFLINE"))
    camadas = "auto" if config.OLLAMA_NUM_GPU is None else str(config.OLLAMA_NUM_GPU)
    raciocinio = "ligado" if config.OLLAMA_THINK else "desligado"
    print(linha(
        "Inferência",
        True,
        f"ctx={config.OLLAMA_NUM_CTX} | camadas={camadas} | raciocínio={raciocinio}",
    ))
    print(linha("Módulos", True, f"{len(modules.FERRAMENTAS)} registrados"))
    print(linha("Base vetorial", base_ok, "presente" if base_ok else "ausente (rode indexer.py)"))
    print(linha("Gateway Discord", True, "online"))
    print("      ──────────────────────────────────────────────")
    print(f"  Sessão iniciada em {datetime.now().strftime('%d/%m/%Y às %H:%M:%S')}")
    print(f"  Conectado como {client.user}")
    print(f"  Servidores: {len(client.guilds)}")
    if not config.OWNER_IDS:
        print("  Aviso: OWNER_IDS não configurado — $reload ficará indisponível.")
    print()


@client.event
async def on_message(message):
    if message.author == client.user:
        return

    if message.author.bot:
        return

    channel_id = message.channel.id if message.guild is not None else None



    # Verifica se há PDF anexado na mensagem
    pdf_bytes, pdf_nome = await extract_pdf_attachment(message.attachments)

    if message.guild is None:
        prompt = message.content.strip()
    elif client.user.mentioned_in(message):
        prompt = message.content.replace(f'<@{client.user.id}>', '').strip()

        if message.reference and any(
            g in prompt.lower()
            for g in ("resuma", "resumir", "resumo", "sumarize", "nemly nemlerey", "mucho texto")
        ):
            try:
                original = await message.channel.fetch_message(message.reference.message_id)

                texto_original = original.content.strip()

                if not texto_original and original.attachments:
                    texto_original = await extract_asset(original.attachments)

                if texto_original:
                    prompt = (
                        f"Resuma o texto a seguir em no máximo 4 frases, "
                        f"mantendo o tom formal e conciso de SH3LL:\n\n"
                        f"{texto_original}"
                    )
                    logger.info(
                        "Resumo solicitado | autor original=%s | tamanho=%d chars",
                        original.author,
                        len(texto_original),
                    )
                else:
                    await message.channel.send("A mensagem respondida não tem um texto para resumir.")
                    return

            except Exception as e:
                logger.warning("Falha ao buscar mensagem referenciada: %s", e)
    else:
        return

    # Se há PDF anexado, extrai o texto e injeta no prompt
    if pdf_bytes:
        try:
            pdf_texto = await asyncio.to_thread(pdf.extrair_texto_dados, pdf_bytes)
        except ToolError as e:
            logger.info("PDF rejeitado | arquivo=%s | motivo=%s", pdf_nome, e)
            await message.channel.send(f"Não foi possível ler o PDF '{pdf_nome}': {e}")
            return
        except Exception as e:
            logger.exception("Falha inesperada ao extrair texto do PDF %s", pdf_nome)
            await message.channel.send(f"Não foi possível ler o PDF '{pdf_nome}': {e}")
            return

        logger.info(
            "PDF extraído | arquivo=%s | usuário=%s | texto=%d chars",
            pdf_nome, message.author.id, len(pdf_texto)
        )

        prompt = (
            f"O usuário enviou um PDF chamado '{pdf_nome}'. "
            f"O conteúdo extraído do PDF é:\n\n"
            f"--- INÍCIO DO PDF ---\n"
            f"{pdf_texto}\n"
            f"--- FIM DO PDF ---\n\n"
            f"Com base no conteúdo do PDF acima, responda à solicitação do usuário.\n\n"
            f"Solicitação: {prompt}"
        )

    if not prompt:
        return

    comando = prompt.lower().strip().split()

    if comando and comando[0] in ("$reset", "reset"):
        reset_historico(message.author.id, channel_id)
        logger.info("Histórico resetado | usuário=%s (%s) | channel=%s", message.author, message.author.id, channel_id)
        await message.channel.send("Histórico reiniciado.")
        return

    if comando and comando[0] in ("$reload", "reload"):
        if message.author.id not in config.OWNER_IDS:
            await message.channel.send("Comando restrito ao proprietário.")
            return
        result = reload_modules()
        await message.channel.send(result)
        return

    async with message.channel.typing(), SEMAFORO_INFERENCIA:
        logger.info(
            "Enviando prompt ao modelo | usuário=%s | canal=%s | caracteres=%d",
            message.author.id,
            channel_id if channel_id is not None else "DM",
            len(prompt),
        )
        resposta = await asyncio.to_thread(get_response, message.author.id, channel_id, prompt)
        if not resposta or not resposta.strip():
            resposta = "Não consegui gerar uma resposta. Tente novamente."
        for parte in dividir_mensagem(resposta):
            try:
                await message.channel.send(parte)
            except discord.HTTPException as e:
                logger.error("Falha ao enviar parte da resposta: %s", e)
                break


if __name__ == "__main__":
    config.exigir("DISCORD_TOKEN", "SH3LL_MODEL")
    storage.start_db()
    client.run(config.DISCORD_TOKEN)
