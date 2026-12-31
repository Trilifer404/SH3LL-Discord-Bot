<div align="center">

# SH3LL

**Modular e Preciso.**

[![tests](https://github.com/trilifer404/sh3lldiscordbot/actions/workflows/tests.yml/badge.svg)](https://github.com/trilifer404/sh3lldiscordbot/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Ollama](https://img.shields.io/badge/Ollama-Local-000000?logo=ollama&logoColor=white)](https://ollama.com/)
[![RAG](https://img.shields.io/badge/RAG-ChromaDB-cyan)](https://www.trychroma.com/)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-orange)](LICENSE)
[![Discord](https://img.shields.io/badge/Discord-Bot-5865F2?logo=discord&logoColor=white)](https://discord.com/oauth2/authorize?client_id=1547749970403270676&permissions=68608&integration_type=0&scope=bot+applications.commands)

</div>
---

## 📖 Sobre

SH3LL é um bot de Discord que roda uma LLM localmente via Ollama. O modelo e o histórico ficam locais; ferramentas de clima, câmbio, geolocalização e pesquisa fazem requisições a serviços externos. Combina tool calling sob demanda, memória persistente por usuário e canal em SQLite e uma base vetorial (RAG) com temas indexados da Wikipédia.
<br>Com uma arquitetura modular, cada ferramenta é um arquivo independente em `modules/`, e toda a configuração — modelo, caminhos, limites — fica centralizada em `config.py`, sobrescrita por variáveis de ambiente no `.env`.


---

## ✨ Funcionalidades

- 🧠 **LLM local** — Inferência via Ollama na máquina do usuário.
- 🛠️ **Tool calling** — Ferramentas de câmbio, localização, busca na web (via DuckDuckGo) e na Wikipédia.
- 📄 **Leitura de PDF** — envie um PDF como anexo e o texto é extraído e injetado no contexto.
- 💾 **Banco de dados local** — Histórico de conversação por usuário e canal, armazenado em SQLite.
- 📚 **RAG em subconjunto** — base vetorial com temas de história, filosofia e ciência, indexada com o modelo de embeddings que você configurar.
- 🌍 **Multilíngue** — Responde na língua que o usuário enviar.
- 💻 **CLI de teste** — converse com o modelo pelo terminal via `cli.py`, sem o limite de 2000 caracteres do Discord.
- 🧪 **Testes automatizados** — Suíte pytest, lint com ruff e CI via GitHub Actions

---

## 🛠️ Ferramentas disponíveis

| Ícone | Ferramenta | Descrição |
| :---: | :--- | :--- |
| 🕐 | `obter_hora` | Data e hora exatas do sistema |
| 🌤️ | `obter_clima` | Condições climáticas atuais |
| 📍 | `geolocate` | Cidade → coordenadas geográficas |
| 💱 | `obter_cambio` | Cotação entre duas moedas |
| 📖 | `consultar_wikipedia` | Resumo factual de artigos |
| 🔍 | `buscar_web` | Busca na web para dados atualizados |
| 🗂️ | `consultar_conhecimento` | Base vetorial local (RAG) |
| 📄 | `ler_pdf` | Extrai texto de um PDF no disco local |

> **Sobre `ler_pdf`:** esta ferramenta dá ao modelo acesso de leitura ao seu disco.
> Se o bot for entrar em servidores públicos, restrinja as pastas permitidas com
> `SH3LL_PDF_PASTAS` no `.env` (veja `.env.example`). Sem essa variável, não há restrição.


## 🚀 Instalação

```bash
git clone https://github.com/trilifer404/sh3lldiscordbot.git
cd sh3lldiscordbot

python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows

pip install -r requirements.txt

# um modelo de conversa com suporte a chamada de ferramentas
ollama pull <modelo-de-conversa>

# um modelo de embeddings para a base vetorial
ollama pull <modelo-de-embeddings>
```

A seção [Modelos](#modelos) explica como escolher, e [Quanto de memória o modelo vai
consumir](#quanto-de-memória-o-modelo-vai-consumir) mostra a conta para saber se ele
cabe na sua placa.

Depois configure as variáveis de ambiente:

```bash
cp .env.example .env   # Linux/macOS
# copy .env.example .env   (Windows)
```

Edite o `.env` e preencha `DISCORD_TOKEN` e `OWNER_IDS`. O arquivo `.env` **não** é
versionado — apenas o `.env.example` vai para o repositório.

## ⚙️ Requisitos

### Infraestrutura

| Requisito | Versão |
| :--- | :--- |
| Python | 3.12+ |
| Ollama | latest |
| RAM | 16 GB|
| GPU | RTX 4050 Laptop com 6 GB de VRAM |

### Modelos

O projeto **não vem com modelo escolhido** — quem instala decide, de acordo com o
equipamento que tem. Nenhum nome de modelo fica fixo no repositório.

Dois requisitos para o modelo de conversa:

1. **Suportar chamada de ferramentas.** O SH3LL tem oito ferramentas com encadeamento
   (`geolocate` → `obter_clima`, por exemplo). Modelos pequenos costumam falhar nisso:
   erram a ferramenta, ignoram o prompt de sistema ou produzem saída incoerente.
   Na prática, **8B é o piso** — vale testar antes de assumir que um 4B dá conta.
2. **Caber na sua memória de vídeo**, considerando o contexto. Veja a conta abaixo.

Para embeddings da base vetorial, qualquer modelo de embeddings serve — é a tarefa
menos exigente do conjunto.

Defina os dois no `.env`:

```dotenv
SH3LL_MODEL=sua-escolha-aqui
SH3LL_EMBEDDING_MODEL=sua-escolha-aqui
```

### Quanto de memória o modelo vai consumir

Essa é a conta que decide se o modelo cabe na sua placa. São duas parcelas:

| Parcela | O que é | Como reduzir |
| :--- | :--- | :--- |
| Pesos | O modelo em si, fixo | Só trocando de modelo ou de quantização |
| Cache de atenção | Cresce com a janela de contexto | Quantizando o cache e reduzindo o contexto |

Para um modelo de 8B quantizado em 4 bits, os pesos ficam em torno de 5,2 GB. O cache
de atenção custa aproximadamente **144 KB por token** de contexto nessa faixa de
tamanho — ou seja, 16384 tokens de contexto são ~2,4 GB.

Some as duas e compare com a memória da sua placa. Se passar, o Ollama descarrega
parte das camadas na CPU e a resposta fica lenta.

### Fazendo caber em 6 GB

Duas variáveis do **servidor Ollama** (não do bot) cortam o cache de atenção pela metade:

```powershell
setx OLLAMA_FLASH_ATTENTION 1
setx OLLAMA_KV_CACHE_TYPE q8_0
```

```bash
# Linux/macOS
export OLLAMA_FLASH_ATTENTION=1
export OLLAMA_KV_CACHE_TYPE=q8_0
```

Depois **reinicie o Ollama por completo** (feche o ícone da bandeja e abra de novo).
O attention flash é pré-requisito: sem ele, o cache quantizado não é aplicado.

> **No Windows, cuidado com isto:** `setx` grava no registro, mas processos que já
> estavam abertos continuam com o ambiente antigo. Se você definir as variáveis e
> abrir o Ollama pelo menu Iniciar, ele pode não enxergá-las. O jeito garantido é
> abrir um **terminal novo** e subir o servidor por ele:
>
> ```powershell
> ollama serve
> ```
>
> Se preferir usar o ícone da bandeja, encerre a sessão do Windows e entre de novo.

| Configuração | Pesos | Cache | Total |
| :--- | :--- | :--- | :--- |
| Padrão, contexto 16k | 5,2 GB | 2,4 GB | **7,6 GB** |
| Cache `q8_0`, contexto 16k | 5,2 GB | 1,2 GB | **6,4 GB** |
| Cache `q8_0`, contexto 8k | 5,2 GB | 0,6 GB | **5,8 GB** |

**Seja honesto com a conta:** numa placa de 6 GB, o sistema operacional e o gerenciador
de janelas já consomem parte dela. Um modelo de 8B em 4 bits tem ~5,2 GB só de pesos —
sobra pouco para o cache. O resultado realista é **descarga parcial**, não total.

### Não fixe `num_gpu`

`SH3LL_NUM_GPU` vem vazio de propósito. Vazio, o Ollama mede a memória livre e
descarrega o máximo de camadas que couber. Fixar um número quase sempre piora: um valor
manual desatualizado prende parte do modelo na CPU mesmo havendo memória disponível.

### Como medir o resultado

Depois de enviar uma mensagem ao bot, rode:

```bash
ollama ps
```

A coluna `PROCESSOR` mostra a divisão entre CPU e placa, e `SIZE` o consumo total. O
bot também registra isso uma vez por sessão, no log, como `Estado do modelo`.

Se a divisão mostrar a maior parte na CPU, o modelo não cabe — reduza o contexto ou
troque de modelo.

> **Atenção:** quando o contexto estoura, os tokens mais antigos são descartados em
> silêncio. Isso pode derrubar justamente o prompt de sistema, e o bot passa a ignorar
> a própria personalidade sem dar erro nenhum. Se o comportamento mudar do nada com
> conversas longas ou PDFs grandes, suspeite disso antes de qualquer outra coisa.

> `SH3LL_MAX_CHARS_PDF` controla quanto texto de um PDF entra no contexto (padrão:
> 24000 caracteres ≈ 6-8k tokens). Valores altos estouram a janela definida em
> `SH3LL_NUM_CTX`.

Todas as configurações ficam centralizadas em `config.py` e podem ser sobrescritas por
variáveis de ambiente — veja `.env.example` para a lista completa. Não é necessário
editar os módulos.

### Bibliotecas Python

Instaladas automaticamente com `pip install -r requirements.txt`. As versões são
**fixadas** no arquivo — `langchain-*` e `chromadb` mudam de API entre releases menores,
e sem pin o CI poderia quebrar a qualquer momento.

| Biblioteca | Uso |
| :--- | :--- |
| `discord.py` | Cliente do Discord |
| `requests` | Chamadas HTTP ao Ollama e a serviços externos |
| `python-dotenv` | Leitura do `.env` |
| `ddgs` | Busca web via DuckDuckGo |
| `pypdf` | Extração de texto de PDFs |
| `langchain-ollama` | Integração com Ollama |
| `langchain-chroma` | Banco vetorial |
| `langchain-community` | Loaders de documentos (`WikipediaLoader`) |
| `langchain-core` | Base do LangChain |
| `langchain-text-splitters` | Divisão de textos em chunks |
| `chromadb` | Banco vetorial |
| `wikipedia` | Dependência do `WikipediaLoader` |
| `pytest` | Testes |
| `ruff` | Lint (instalado à parte; ver `ruff.toml`) |

# Configuração

Toda a configuração vive no `.env`. Copie `.env.example` e preencha:

```dotenv
DISCORD_TOKEN=seu_token_aqui
OWNER_IDS=123456789012345678
SH3LL_LOG_LEVEL=INFO
```

| Variável | Obrigatória | Descrição |
| :--- | :---: | :--- |
| `DISCORD_TOKEN` | ✅ | Token do bot, obtido no [Developer Portal](https://discord.com/developers/applications) |
| `OWNER_IDS` | ✅ para `$reload` | IDs separados por vírgula. Sem ela, `$reload` fica indisponível |
| `SH3LL_LOG_LEVEL` | — | `DEBUG` para diagnóstico detalhado; padrão `INFO` |

Para descobrir seu `OWNER_IDS`: ative **Modo Desenvolvedor** no Discord
(Configurações → Avançado) e use "Copiar ID" no seu próprio perfil.

> ⚠️ **Message Content Intent** — habilite em *Bot → Privileged Gateway Intents* no
> Developer Portal. Sem isso o bot conecta normalmente mas **não enxerga o texto de
> nenhuma mensagem** e não responde a nada.

> 🔒 **Nunca commite o `.env`.** Ele está no `.gitignore` e não é rastreado. Se um token
> for exposto num repositório público, revogue-o imediatamente no Developer Portal —
> remover o arquivo do histórico **não** invalida um token já vazado.

# ▶️ Uso
Com o Ollama ativo e os modelos baixados, inicie o bot pela raiz do projeto:
```bash
python main.py
```
No Discord, mencione o bot para obter uma resposta. As ferramentas online dependem de conexão com a internet.

O banner de inicialização reflete o estado real: ele consulta o Ollama antes de
declarar a LLM como conectada e verifica se a pasta `chroma_db/` existe antes de
declarar a base vetorial como presente.

## 💻 Promptador CLI

Para testar o modelo sem o Discord — e sem o limite de 2000 caracteres por mensagem:

```bash
python cli.py
```

O histórico do CLI é isolado do histórico do Discord. Comandos disponíveis dentro
do promptador: `/reset`, `/purge` (apaga **todo** o histórico do banco), `/reload`,
`/exit`. Blocos multi-linha podem ser colados entre `"""`.

## 📄 Enviando PDFs

Anexe um PDF à mensagem e o texto é extraído automaticamente e injetado no contexto.
Não é preciso pedir nada especial — descreva o que você quer ("resuma", "quais são as
conclusões", etc.).

Limites: 10 MB por arquivo e `SH3LL_MAX_CHARS_PDF` caracteres de texto (padrão 24000).
PDFs que são apenas imagens digitalizadas não têm texto extraível; nesses casos o bot
avisa em vez de inventar conteúdo.

# Comandos inclusos:

| Comando | Uso |
| :--- | :--- |
| `$reset` | Apaga o seu histórico com o Bot, comando livre.|
| `$reload` | Recarrega os módulos. Restrito aos IDs em `OWNER_IDS`. |

Ambos exigem mencionar o bot em servidores; em DM funcionam direto.

## 🏗️ Arquitetura
Essa é a arquitetura-base do projeto SH3LL Discord.

```mermaid
    mindmap
  root((SH3LL))
    config.py
        fonte única de configuração
        modelos, caminhos, limites
        sobrescrita por .env
    main.py
        boot discord
        comandos
        message receiver
        prompt-sending
        extração de anexos
    cli.py
        promptador de terminal
        histórico isolado
    llm.py
        Ollama API Call
        Load prompt.txt
        payload
        Gerencia tool-calling
        janela de histórico
    RAG (Retrieval-Augmented Generation)
        modelo de embeddings
        indexer.py
            indexa Wikipedia
            indexa PDFs
            chromedb
        consult.py
            testa a consulta do RAG
    modules (Ferramentas)
        conhecimento
        geolocate
        hora
        websearch
        wikisearch
        clima
        exchanger
        pdf
```

## 📚 Como funciona o RAG

Retrieval-Augmented Generation é uma técnica de Inteligência Artificial que conecta LLMs a dados externos produzidos por humanos ou por outros datasets.
Neste projeto, usamos o modelo de embeddings definido em `SH3LL_EMBEDDING_MODEL` para gerar embeddings dos artigos da Wikipédia e dos PDFs indexados, e armazenamos os vetores no ChromaDB.
<br>O RAG complementa o modelo com trechos recuperados da base local quando o assunto indexado é relevante para a pergunta.
O resultado depende dos temas indexados e do modelo de embeddings; a inferência de respostas é feita pelo modelo configurado no Ollama.


```mermaid
    flowchart LR
        P[Pergunta] --> E[Embedding<br/>modelo configurado]
        E --> V[(ChromaDB<br/>busca vetorial)]
        V --> F[Filtro por score]
        F --> C[Contexto injetado]
        C --> G[Modelo <br/>sintetiza]
        G --> R[Resposta final]
   ```
---

## 🧱 Construindo sua base vetorial

A pasta `chroma_db/` **não acompanha o repositório** — ela está no `.gitignore` porque cada usuário tem seus próprios temas indexados, e a base pode ocupar centenas de megabytes. Antes de rodar o bot pela primeira vez, você precisa construir a sua base.

### 1. Edite a lista de temas

Abra `indexer.py` e edite a lista `TEMAS` com os assuntos que você quer disponibilizar:

```python
TEMAS = [
    "Inconfidência Mineira",
    "Tiradentes",
    "História do Brasil",
    "Filosofia estoica",
    "Física Quântica",
    # adicione seus próprios temas
]
```

Os temas são títulos de artigos da Wikipédia em português. Você pode verificar se um tema existe antes de adicionar abrindo `https://pt.wikipedia.org/wiki/Nome_do_Tema` no navegador.

> O nome do tema é a chave de deduplicação: evite entradas que diferem só por
> maiúsculas (`"Química Orgânica"` e `"Química orgânica"` seriam indexadas duas vezes).

### 2. Rode o indexador

Com o Ollama ligado e o modelo de `SH3LL_EMBEDDING_MODEL` baixado:

```bash
python indexer.py
```

O script percorre cada tema, baixa o artigo da Wikipédia, divide o texto em pedaços e salva os embeddings no ChromaDB. A saída mostra quantos pedaços foram indexados por tema.

O processo é **incremental**: se você rodar de novo depois de adicionar um tema novo, só os temas inéditos serão indexados. Os que já estão na base são pulados.

### 3. Indexando seus próprios PDFs

```bash
python indexer.py caminho/para/arquivo.pdf              # um arquivo
python indexer.py ragpdfs/                              # todos os PDFs da pasta
python indexer.py arquivo.pdf --tema "Meu Assunto"      # com nome de tema próprio
```

Sem `--tema`, o nome do arquivo vira o tema. PDFs também são **incrementais**: rodar
o mesmo comando duas vezes não duplica o conteúdo. Para reindexar de propósito,
use `--forcar` (o conteúdo antigo do tema é mantido, então rode `--remover` antes se
quiser substituir).

### 4. Gerenciando a base

```bash
python indexer.py --listar                  # lista temas e total de trechos
python indexer.py --remover "Nome do Tema"  # apaga todos os trechos de um tema
```

### 5. Teste a base (opcional)

Antes de rodar o bot, você pode testar a recuperação com:

```bash
python consult.py
```

Faça perguntas sobre os temas que você indexou. Se as respostas vierem corretas, a base está pronta.

### 6. Adicionando mais temas depois

Edite `indexer.py`, acrescente os novos temas e rode `python indexer.py` de novo. A base cresce sem perder o que já estava lá.

### Estrutura da pasta

```
chroma_db/          # criada automaticamente pelo indexer.py
└── ...             # arquivos internos do ChromaDB
```

A pasta é criada na primeira execução do `indexer.py`. Se apagar, o bot continua funcionando, mas a ferramenta `consultar_conhecimento` retornará "nenhum trecho relevante" até você rodar o indexador novamente.

## 🧪 Testes e lint

```bash
pytest -q          # suíte de testes
ruff check .       # lint (configuração em ruff.toml)
```

O CI (`.github/workflows/tests.yml`) roda, nesta ordem: `compileall` (garante que
nenhum arquivo tem erro de sintaxe — um módulo quebrado impede a coleta da suíte
inteira), `ruff check` e `pytest`. Nenhum dos três precisa de Ollama nem de rede:
as chamadas externas são simuladas.


## 📜 Licença

Este projeto está licenciado sob a **PolyForm Noncommercial License 1.0.0**.

- ✅ Uso pessoal, educacional e por organizações sem fins lucrativos
- ❌ Uso comercial sem autorização prévia por escrito
- 📎 Atribuição obrigatória em qualquer redistribuição

Para autorização comercial, entre em contato via issue no repositório.
