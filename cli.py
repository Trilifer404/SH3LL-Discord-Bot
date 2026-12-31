import logging
import sys
import time
import config
import llm
import storage

logger = logging.getLogger("sh3ll.cli")

# User/channel fictícios para isolar o histórico CLI do Discord
CLI_USER_ID = 0
CLI_CHANNEL_ID = 0

BANNER = (
    "\n"
    "╔══════════════════════════════════════════════════╗\n"
    "║           SH3LL — Promptador CLI                 ║\n"
    "╚══════════════════════════════════════════════════╝\n"
    "\n"
    "Converse com o SH3LL sem limites de caracteres.\n"
    "O histórico é salvo separadamente do Discord.\n"
    "\n"
    "Prompts multi-linha:\n"
    '  """    — Abre/fecha bloco de texto (cole conteúdo entre aspas).\n'
    "  \\\n"
    "         — Linha continuada (pressione Enter para continuar).\n"
    "\n"
    "Comandos especiais:\n"
    "  /reset    — Limpa o histórico da conversa atual.\n"
    "  /purge    — Limpa TODO o histórico do banco.\n"
    "  /reload   — Recarrega os módulos de ferramenta.\n"
    "  /exit     — Sai do promptador.\n"
    "  /quit     — Sai do promptador.\n"
    "  Ctrl+C    — Sai do promptador.\n"
    "\n"
)


# Três jeitos de digitar um prompt:
#   linha única      — digita e aperta Enter
#   bloco """        — cola texto multi-linha entre aspas triplas
#   continuação \    — termina a linha com backslash e continua na próxima
# Retorna "" quando o usuário desiste no meio do bloco, aí nada é enviado.
def collect_multiline_input(prompt_text: str) -> str:
    line = prompt_text.strip()

    # Modo triple quotes
    if line.startswith('"""'):
        content = []
        rest = line[3:]
        if rest.endswith('"""') and len(rest) > 3:
            # Abriu e fechou na mesma linha
            return rest[:-3]
        if rest:
            content.append(rest)
        while True:
            try:
                block_line = input("... ")
            except (EOFError, KeyboardInterrupt):
                print('\nBloco interrompido; feche com """ para enviar.')
                return ""
            if block_line.endswith('"""'):
                content.append(block_line[:-3])
                break
            content.append(block_line)
        return "\n".join(content)

    # Modo continuação com backslash
    if line.endswith("\\"):
        lines = [line[:-1]]
        while True:
            try:
                next_line = input("... ")
            except (EOFError, KeyboardInterrupt):
                print("\nContinuação interrompida; nada será enviado.")
                return ""
            if next_line.endswith("\\"):
                lines.append(next_line[:-1])
            else:
                lines.append(next_line)
                break
        return "\n".join(lines)

    # Linha única (padrão)
    return line


# Loop principal do promptador.
def cli_loop():
    print(BANNER)
    storage.start_db()

    while True:
        try:
            raw = input("sh3ll> ")
        except (EOFError, KeyboardInterrupt):
            print("\nSaindo...")
            break

        prompt = collect_multiline_input(raw)
        if not prompt:
            continue

        # Comandos especiais
        if prompt.startswith("/"):
            command = prompt.lower()
            if command in ("/exit", "/quit"):
                print("Saindo...")
                break
            elif command == "/reset":
                llm.reset_historico(CLI_USER_ID, CLI_CHANNEL_ID)
                print("Histórico limpo.")
                continue
            elif command == "/purge":
                removidos = storage.purge_hist_db()
                print(f"{removidos} registros removidos do banco.")
                continue
            elif command == "/reload":
                resultado = llm.reload_modules()
                print(resultado)
                continue
            else:
                print(f"Comando desconhecido: {prompt}")
                continue

        # Chama o modelo com indicador de tempo
        import threading
        start_time = time.time()
        stop_flag = {"running": True}

        def animate():
            while stop_flag["running"]:
                elapsed = time.time() - start_time
                mins = int(elapsed) // 60
                secs = int(elapsed) % 60
                if mins > 0:
                    msg = f"Pensando... {mins}m {secs}s"
                else:
                    msg = f"Pensando... {secs}s"
                sys.stdout.write(f"\r\033[K{msg}")
                sys.stdout.flush()
                time.sleep(1)

        indicator = threading.Thread(target=animate, daemon=True)
        indicator.start()

        try:
            resposta = llm.get_response(CLI_USER_ID, CLI_CHANNEL_ID, prompt)
            elapsed = time.time() - start_time
            stop_flag["running"] = False
            indicator.join(timeout=0.5)
            sys.stdout.write("\r\033[K")
            sys.stdout.flush()
            mins = int(elapsed) // 60
            secs = int(elapsed) % 60
            if mins > 0:
                print(f"({mins}m {secs}s) {resposta}")
            else:
                print(f"({secs}s) {resposta}")
        except Exception as e:
            stop_flag["running"] = False
            indicator.join(timeout=0.5)
            sys.stdout.write("\r\033[K")
            sys.stdout.flush()
            logger.exception("Erro ao obter resposta")
            print(f"Erro: {e}")
        print()


def run_cli():
    cli_loop()


if __name__ == "__main__":
    from logging_config import configure_logging
    configure_logging()
    config.exigir("SH3LL_MODEL")
    run_cli()
