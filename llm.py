from datetime import datetime
from pathlib import Path
import importlib
import json
import logging
import time
import requests
import config
import modules
import storage

OLLAMA_URL = config.OLLAMA_URL
OLLAMA_MODEL = config.OLLAMA_MODEL
OLLAMA_TIMEOUT = config.OLLAMA_TIMEOUT
OLLAMA_MAX_RETRIES = config.OLLAMA_MAX_RETRIES
OLLAMA_BACKOFF_FACTOR = config.OLLAMA_BACKOFF_FACTOR

MAX_HISTORICO = 20
MAX_ITER_TOOL = 4

logger = logging.getLogger("sh3ll.llm")

# Retry só acontece no loop de request_ollama. Antes a session também montava um
# HTTPAdapter com urllib3.Retry, e os dois se multiplicavam: 4 x 4 = até 16
# requisições de 180 s, ou quase uma hora preso numa mensagem só.
session = requests.Session()

STATUS_TENTAVEIS = frozenset({429, 500, 502, 503, 504})

_cache_prompt: tuple[float, str] | None = None


# Guarda o prompt.txt em memória e só relê do disco quando o arquivo muda.
# Assim editar o prompt com o bot rodando ainda funciona, sem pagar I/O por mensagem.
def load_prompt() -> str:
    global _cache_prompt
    caminho = Path(__file__).parent / "prompt.txt"
    try:
        mtime = caminho.stat().st_mtime
        if _cache_prompt is None or _cache_prompt[0] != mtime:
            _cache_prompt = (mtime, caminho.read_text(encoding="utf-8"))
    except OSError as e:
        logger.error("Não foi possível ler prompt.txt: %s", e)
        return ""
    return _cache_prompt[1]


def check_datetime() -> str:
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")
    # /no_think desliga o raciocínio pelo lado do prompt. Se ele ficar fixo aqui,
    # contradiz a flag enviada na requisição quando o modo é religado.
    prefixo = "" if config.OLLAMA_THINK else "/no_think\n"
    return (
        prefixo
        + load_prompt()
        + f"\n\nData e hora atuais: {agora}. São aproximadas; para precisão, use a ferramenta obter_hora."
    )


# Só confere se o Ollama responde, pro banner de boot não mentir.
def verificar_ollama(timeout: float = 5.0) -> bool:
    base = OLLAMA_URL.rsplit("/api/", 1)[0]
    try:
        return session.get(f"{base}/api/tags", timeout=timeout).status_code == 200
    except requests.RequestException:
        return False


# Lê /api/ps e devolve quanto do modelo está de fato na placa.
# Sem isso não dá pra saber se os ajustes de VRAM surtiram efeito: o número que
# importa é size_vram / size, o mesmo que aparece na coluna PROCESSOR do `ollama ps`.
def estado_modelo_carregado(timeout: float = 5.0) -> str:
    base = OLLAMA_URL.rsplit("/api/", 1)[0]
    try:
        resposta = session.get(f"{base}/api/ps", timeout=timeout)
        resposta.raise_for_status()
        modelos = resposta.json().get("models") or []
    except (requests.RequestException, ValueError) as e:
        logger.debug("Não foi possível consultar /api/ps: %s", e)
        return "desconhecido"

    if not modelos:
        return "nenhum modelo carregado"

    resumos = []
    for modelo in modelos:
        nome = modelo.get("name", "?")
        total = modelo.get("size") or 0
        na_placa = modelo.get("size_vram") or 0
        if not total:
            resumos.append(nome)
            continue
        percentual = 100 * na_placa / total
        resumos.append(f"{nome}: {percentual:.0f}% na placa, {total / 1e9:.1f} GB")

    return " | ".join(resumos)


def get_history(user_id: int, channel_id: int | None = None) -> list:
    hist = storage.load_history(user_id, channel_id)
    # Sempre regenerar a system message com o prompt.txt atual
    system_fresco = {"role": "system", "content": check_datetime()}
    if not hist:
        return [system_fresco]
    # Substituir a system message salva (primeira mensagem) pela versão atual
    if hist[0].get("role") == "system":
        hist[0] = system_fresco
    else:
        hist.insert(0, system_fresco)
    return hist


# Diz se dá pra começar a janela de contexto nesta mensagem sem quebrar tool calling.
def inicio_seguro(mensagem: dict) -> bool:
    papel = mensagem.get("role")
    if papel == "tool":
        return False
    return not (papel == "assistant" and mensagem.get("tool_calls"))


# Corta as trocas mais antigas e mantém a system message.
# O corte não pode cair numa mensagem 'tool' nem num 'assistant' com tool_calls:
# a API rejeita tool_calls órfãos, e o corte antigo separava esses pares.
def limitar_historico(hist: list) -> list:
    if len(hist) <= 1 + MAX_HISTORICO * 2:
        return hist

    cauda = hist[-(MAX_HISTORICO * 2):]
    while cauda and not inicio_seguro(cauda[0]):
        cauda = cauda[1:]

    return [hist[0]] + cauda


def reset_historico(user_id: int, channel_id: int | None = None) -> None:
    storage.clean_history(user_id, channel_id)

def reload_modules() -> str:
    try:
        for nome_modulo in list(modules.FERRAMENTAS.keys()):
            modulo = modules.FERRAMENTAS[nome_modulo]
            importlib.reload(modulo)

        importlib.reload(modules)

        return f"Módulos recarregados: {', '.join(list(modules.FERRAMENTAS.keys()))}."
    except Exception as e:
        return f"Erro ao recarregar módulos: {e}"


def request_ollama(payload: dict, *, timeout: tuple[float, float] = OLLAMA_TIMEOUT) -> dict:
    last_error: Exception | None = None

    for tentativa in range(OLLAMA_MAX_RETRIES + 1):
        try:
            resposta = session.post(OLLAMA_URL, json=payload, timeout=timeout)
        except requests.exceptions.ReadTimeout:
            # O modelo está genuinamente lento; repetir só multiplicaria a espera.
            raise
        except requests.RequestException as exc:
            last_error = exc
        else:
            if resposta.status_code == 200:
                try:
                    dados = resposta.json()
                except ValueError as exc:
                    raise ValueError("Resposta do Ollama não era JSON válido.") from exc
                if not isinstance(dados, dict):
                    raise ValueError("Resposta do Ollama não era um objeto JSON válido.")

                tokens = dados.get("eval_count") or 0
                duracao_ns = dados.get("eval_duration") or 0
                logger.debug(
                    "OLLAMA | eval_count=%s | eval_duration=%s | tokens/s=%.1f",
                    dados.get("eval_count"),
                    duracao_ns,
                    tokens / (duracao_ns / 1e9) if duracao_ns else 0.0,
                )
                return dados

            last_error = requests.HTTPError(
                f"Ollama respondeu com status HTTP {resposta.status_code}: {resposta.text[:200]}"
            )

            if resposta.status_code not in STATUS_TENTAVEIS:
                resposta.raise_for_status()

        if tentativa < OLLAMA_MAX_RETRIES:
            atraso = OLLAMA_BACKOFF_FACTOR * (2 ** tentativa)
            logger.warning(
                "Tentativa de rede com Ollama falhou (%s/%s). Repetindo em %.1fs.",
                tentativa + 1,
                OLLAMA_MAX_RETRIES + 1,
                atraso,
            )
            time.sleep(atraso)
            continue

        raise last_error if last_error is not None else RuntimeError("Falha desconhecida ao acessar o Ollama.")

    raise RuntimeError("Falha desconhecida ao acessar o Ollama.")


def qwen_call(mensagens: list, first = False) -> dict:
    mensagens_envio = list(mensagens)
    if first:
        mensagens_envio[0] = {
            "role": "system",
            "content": (
                    "[INSTRUÇÃO PRIORITÁRIA]\n"
                    "Esta é a primeira mensagem deste usuário. "
                    "Comece a resposta com a frase exata: 'Olá, eu sou SH3LL.' "
                    "Em seguida, execute o fluxo normal (ferramentas quando necessário).\n\n"
                    + mensagens_envio[0]["content"]
            ),
        }

    payload = {
        "model": OLLAMA_MODEL,
        "messages": mensagens_envio,
        "tools": modules.schemas(),
        "stream": False,
        "keep_alive": config.OLLAMA_KEEP_ALIVE,
        "think": config.OLLAMA_THINK,
        "options": config.opcoes_inferencia(),
    }

    return request_ollama(payload)


_estado_registrado = False


def registrar_estado_do_modelo() -> None:
    # Registra a divisão CPU/placa uma única vez por processo, depois da primeira
    # inferência — antes disso o modelo ainda não foi carregado e não há o que medir.
    global _estado_registrado
    if _estado_registrado:
        return
    _estado_registrado = True
    logger.info("Estado do modelo | %s", estado_modelo_carregado())


def get_response(user_id: int, channel_id: int | None, prompt: str) -> str:
    hist = get_history(user_id, channel_id)
    primeira = len(hist) == 1
    hist.append({"role": "user", "content": prompt})

    try:
        for i in range(MAX_ITER_TOOL):
            try:
                dados = qwen_call(hist, first=(primeira and i == 0))
            except requests.exceptions.Timeout:
                hist.append({"role": "assistant", "content": "Estou com atrasos de processamento interno..."})
                return "A resposta demorou demais. Tente novamente."
            except requests.exceptions.ConnectionError:
                hist.append({"role": "assistant", "content": "Não consegui me conectar ao servidor interno para processar sua solicitação."})
                return "Erro: não consegui conectar ao Ollama."
            except Exception as e:
                hist.append({"role": "assistant", "content": "Não consegui processar a solicitação."})
                return f"Erro inesperado: {e}"

            registrar_estado_do_modelo()

            msg = dados.get("message", {})
            tool_calls = msg.get("tool_calls")

            # Caso 1: o modelo quer chamar uma ferramenta
            if tool_calls:

                hist.append({
                    "role": "assistant",
                    "content": msg.get("content", "") or "",
                    "tool_calls": tool_calls,
                })

                for call in tool_calls:
                    nome = call["function"]["name"]
                    args = call["function"]["arguments"]

                    logger.info("Modelo solicitou ferramenta | nome=%s", nome)

                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {}

                    resultado = modules.executar(nome, args)
                    hist.append({
                        "role": "tool",
                        "content": str(resultado),
                        "tool_name": nome,
                    })
                continue

            # Caso 2: o modelo respondeu diretamente
            conteudo = (msg.get("content") or "").strip()
            logger.debug("Resposta final gerada (%d chars)", len(conteudo))
            if not conteudo:
                hist.append({"role": "assistant", "content": "Não consegui formular uma resposta."})
                return "Não consegui formular uma resposta. Tente reformular."
            hist.append({"role": "assistant", "content": conteudo})
            return conteudo

        hist.append({"role": "assistant", "content": "Tive de chamar a ferramenta muitas vezes, algo mais simples é necessário."})
        return "A operação exigiu muitas chamadas de ferramenta. Tente algo mais simples."
    finally:
        storage.save_history(user_id, limitar_historico(hist), channel_id)
