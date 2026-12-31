import re
import pytest
import storage
import llm


@pytest.fixture
def db_temporario(tmp_path, monkeypatch):
    caminho = tmp_path / "teste.db"
    monkeypatch.setattr(storage, "CAMINHO_DB", caminho)
    storage.start_db()
    return caminho


def test_check_datetime_inclui_data_atual(db_temporario):
    prompt = llm.check_datetime()
    assert re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", prompt)


# O prefixo /no_think desliga o raciocínio pelo lado do prompt. Se ele ficar fixo,
# contradiz a flag enviada na requisição — os dois precisam andar juntos.
def test_prompt_omite_no_think_quando_raciocinio_ligado(db_temporario, monkeypatch):
    monkeypatch.setattr(llm.config, "OLLAMA_THINK", True)

    assert "/no_think" not in llm.check_datetime()


def test_prompt_inclui_no_think_quando_raciocinio_desligado(db_temporario, monkeypatch):
    monkeypatch.setattr(llm.config, "OLLAMA_THINK", False)

    assert llm.check_datetime().startswith("/no_think\n")


def test_get_history_cria_system_para_usuario_novo(db_temporario):
    hist = llm.get_history(1)
    assert len(hist) == 1
    assert hist[0]["role"] == "system"
    assert len(hist[0]["content"]) > 0


def test_get_history_carrega_do_banco(db_temporario):
    storage.save_history(1, [
        {"role": "system", "content": "SH3LL"},
        {"role": "user", "content": "olá"},
    ])
    hist = llm.get_history(1)
    assert len(hist) == 2
    assert hist[1]["content"] == "olá"


def test_reset_historico_apaga(db_temporario):
    storage.save_history(1, [{"role": "user", "content": "olá"}])
    llm.reset_historico(1)
    assert storage.load_history(1) == []


def test_limitar_historico_abaixo_do_limite(db_temporario):
    hist = [
        {"role": "system", "content": "SH3LL"},
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "b"},
    ]
    resultado = llm.limitar_historico(hist)
    assert resultado == hist


def historico_longo(trocas: int) -> list:
    hist = [{"role": "system", "content": "SH3LL"}]
    for i in range(trocas):
        hist.append({"role": "user", "content": f"u{i}"})
        hist.append({"role": "assistant", "content": f"a{i}"})
    return hist


def test_limitar_historico_acima_do_limite(db_temporario):
    trocas = llm.MAX_HISTORICO + 5
    resultado = llm.limitar_historico(historico_longo(trocas))
    assert resultado[0]["role"] == "system"
    assert len(resultado) == 1 + llm.MAX_HISTORICO * 2


def test_limitar_historico_preserva_ultimas_trocas(db_temporario):
    trocas = llm.MAX_HISTORICO + 5
    resultado = llm.limitar_historico(historico_longo(trocas))
    assert resultado[-1]["content"] == f"a{trocas - 1}"


def test_limitar_historico_descarta_tool_orfa_na_borda_do_corte(db_temporario):
    trocas = llm.MAX_HISTORICO + 5
    hist = historico_longo(trocas)
    borda = len(hist) - llm.MAX_HISTORICO * 2
    hist[borda] = {"role": "tool", "content": "12:00", "tool_name": "obter_hora"}

    resultado = llm.limitar_historico(hist)

    assert resultado[0]["role"] == "system"
    assert resultado[1]["role"] != "tool"
    assert len(resultado) == llm.MAX_HISTORICO * 2


def test_limitar_historico_descarta_assistant_com_tool_calls_orfaos(db_temporario):
    trocas = llm.MAX_HISTORICO + 5
    hist = historico_longo(trocas)
    borda = len(hist) - llm.MAX_HISTORICO * 2
    hist[borda] = {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": "obter_hora", "arguments": {}}}],
    }

    resultado = llm.limitar_historico(hist)

    assert resultado[0]["role"] == "system"
    assert not resultado[1].get("tool_calls")
