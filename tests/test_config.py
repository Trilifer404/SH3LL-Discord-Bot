import pytest

import config


def test_exigir_rejeita_nome_desconhecido():
    with pytest.raises(KeyError, match="desconhecidas"):
        config.exigir("NAO_EXISTE")


def test_exigir_bloqueia_quando_falta_modelo(monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_MODEL", "")

    with pytest.raises(SystemExit) as erro:
        config.exigir("SH3LL_MODEL")

    mensagem = str(erro.value)
    assert "SH3LL_MODEL" in mensagem
    assert ".env.example" in mensagem


def test_exigir_lista_todas_as_ausentes_de_uma_vez(monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_MODEL", "")
    monkeypatch.setattr(config, "MODELO_EMBEDDING", "")

    with pytest.raises(SystemExit) as erro:
        config.exigir("SH3LL_MODEL", "SH3LL_EMBEDDING_MODEL")

    mensagem = str(erro.value)
    assert "SH3LL_MODEL" in mensagem
    assert "SH3LL_EMBEDDING_MODEL" in mensagem


def test_exigir_libera_quando_tudo_preenchido(monkeypatch):
    monkeypatch.setattr(config, "DISCORD_TOKEN", "x")
    monkeypatch.setattr(config, "OLLAMA_MODEL", "y")
    monkeypatch.setattr(config, "MODELO_EMBEDDING", "z")

    config.exigir("DISCORD_TOKEN", "SH3LL_MODEL", "SH3LL_EMBEDDING_MODEL")


def test_opcoes_omitem_num_gpu_quando_nao_configurado(monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_NUM_GPU", None)

    assert "num_gpu" not in config.opcoes_inferencia()


def test_opcoes_incluem_num_gpu_quando_fixado(monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_NUM_GPU", 15)

    assert config.opcoes_inferencia()["num_gpu"] == 15


def test_opcoes_sempre_traem_os_parametros_de_amostragem():
    opcoes = config.opcoes_inferencia()

    for chave in ("temperature", "num_predict", "num_ctx", "top_p", "repeat_penalty"):
        assert chave in opcoes
