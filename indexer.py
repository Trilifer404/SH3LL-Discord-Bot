import argparse
import sys
from pathlib import Path

from langchain_community.document_loaders import WikipediaLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document

import config
from modules.common import ToolError
from modules.pdf import extrair_texto_dados

# -------------------------------------------------------------------
# Configurações (fonte única em config.py)
PASTA_CHROMA = config.PASTA_CHROMA
NOME_COLECAO = config.NOME_COLECAO
MODELO_EMBEDDING = config.MODELO_EMBEDDING

# Lista de temas para indexar
TEMAS = [
    # --- História do Brasil: Colônia e Império ---
    "Brasil Colônia",
    "Povos indígenas do Brasil",
    "Capitanias hereditárias",
    "Escravidão no Brasil",
    "Quilombo dos Palmares",
    "Zumbi dos Palmares",
    "Inconfidência Mineira",
    "Tiradentes",
    "Independência do Brasil",
    "Dom Pedro I",
    "Período regencial",
    "Guerra dos Farrapos",
    "Dom Pedro II",
    "Guerra do Paraguai",
    "Lei Áurea",

    # --- História do Brasil: República ---
    "Proclamação da República",
    "República Velha",
    "Coronelismo",
    "Guerra de Canudos",
    "Era Vargas",
    "Getúlio Vargas",
    "Estado Novo (Brasil)",
    "Ditadura Militar Brasileira",
    "Golpe de 1964",
    "AI-5",
    "João Figueiredo",

    # --- História do Brasil: Contemporâneo ---
    "2023 no Brasil",
    "2024 no Brasil",
    "2025 no Brasil",
    "2026 no Brasil",
    "Ataques de 8 de janeiro",
    "Operação Lesa Pátria",
    "Enchentes no Rio Grande do Sul em 2024",
    "Eleições municipais no Brasil em 2024",

    # --- História Mundial ---
    "Idade Média",
    "Renascimento",
    "Império Romano",
    "Revolução Industrial",
    "Primeira Guerra Mundial",
    "Segunda Guerra Mundial",
    "Revolução Francesa",

    # --- Filosofia ---
    "Filosofia estoica",
    "Sêneca",
    "Marco Aurélio",
    "Epicteto",
    "Karl Marx",
    "Ética",
    "Metafísica",
    "Epistemologia",
    "Lógica",
    "Filosofia política",
    "Filosofia da mente",
    "Filosofia da linguagem",
    "Filosofia da ciência",
    "Existencialismo",
    "Racionalismo",
    "Empirismo",
    "Idealismo alemão",
    "Utilitarismo",
    "Pragmatismo",
    "Platão",
    "Aristóteles",
    "Sócrates",
    "René Descartes",
    "Immanuel Kant",
    "Friedrich Nietzsche",
    "Jean-Paul Sartre",
    "Simone de Beauvoir",
    "Hannah Arendt",
    "Confúcio",
    "Filosofia africana",
    "Filosofia brasileira",

    # --- Religiões ---
    "Religião",
    "Cristianismo",
    "Catolicismo",
    "Protestantismo",
    "Igreja Ortodoxa",
    "Judaísmo",
    "Islamismo",
    "Hinduísmo",
    "Budismo",
    "Sikhismo",
    "Taoismo",
    "Confucionismo",
    "Xintoísmo",
    "Espiritismo",
    "Umbanda",
    "Candomblé",
    "Religiões indígenas",
    "Religiões afro-brasileiras",
    "Religiões abraâmicas",
    "Religiões dhármicas",
    "Mitologia grega",
    "Mitologia nórdica",

    # --- Teologia ---
    "Teologia",
    "Teologia cristã",
    "Teologia bíblica",
    "Teologia sistemática",
    "Teologia moral",
    "Teologia da libertação",
    "Teologia natural",
    "Filosofia da religião",
    "Estudos religiosos",
    "Exegese bíblica",
    "Hermenêutica bíblica",
    "História das religiões",
    "Sagradas Escrituras",
    "Bíblia",
    "Alcorão",
    "Torá",
    "Vedas",

    # --- Ciência e Tecnologia ---
    "Física Quântica",
    "Inteligência artificial",

    # --- Instituições e Política Brasileira ---
    "Organização do Estado Brasileiro",
    "Constituição brasileira de 1988",
    "Poder Legislativo do Brasil",
    "Poder Executivo do Brasil",
    "Poder Judiciário do Brasil",
    "Sistema tributário do Brasil",
    "Federalismo no Brasil",
    "Eleições no Brasil",
    "Partidos políticos no Brasil",
    "Administração Pública Federal (Brasil)",
    "Ministério Público (Brasil)",

    # --- Química, Medicina e Substâncias ---
    "Química orgânica",
    "Funções orgânicas",
    "Farmacologia",
    "Fármacos",
    "Toxicologia",
    "Dependência química",
    "Sistema Único de Saúde",
    "Saúde pública no Brasil",
    "Drogas psicoativas",
    "Política de drogas no Brasil",
    "Legislação sobre drogas no Brasil",
    "Substâncias controladas no Brasil",
    "ANVISA",
    "Cannabis no Brasil",
    "Cannabis medicinal"
]



def obter_vectorstore() -> Chroma:
    embeddings = OllamaEmbeddings(model=MODELO_EMBEDDING)
    return Chroma(
        collection_name=NOME_COLECAO,
        embedding_function=embeddings,
        persist_directory=PASTA_CHROMA,
    )

# Confere se o tema já tem pelo menos um pedaço na base. É o que torna a
# indexação incremental: rodar duas vezes não duplica nada.
def alr_index(vectorstore: Chroma, tema: str) -> bool:
    resultado = vectorstore.get(where={"tema": tema}, limit=1)
    return len(resultado["ids"]) > 0


# Apaga todos os pedaços de um tema e devolve quantos eram.
def remover_tema(vectorstore: Chroma, tema: str) -> int:
    resultado = vectorstore.get(where={"tema": tema})
    ids = resultado["ids"]
    if ids:
        vectorstore.delete(ids=ids)
    return len(ids)

# Conta os trechos sem usar atributo privado do Chroma.
# include=[] pede só os ids, senão viria documento e metadata de tudo.
def contar_trechos(vectorstore: Chroma) -> int:
    return len(vectorstore.get(include=[])["ids"])


def obter_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
    )


def indexar_pdf(
    caminho: Path,
    vectorstore: Chroma,
    tema: str | None = None,
    forcar: bool = False,
) -> int:
    # Indexa um PDF e devolve quantos chunks entraram. Sem --forcar, um tema que
    # já está na base é pulado (a Wikipedia tem essa guarda; o PDF não tinha).
    if tema is None:
        tema = caminho.stem

    print(f"\nProcessando: {caminho.name}")

    if not forcar and alr_index(vectorstore, tema):
        print(f"  Pulado (tema '{tema}' já indexado). Use --forcar para reindexar.")
        return 0

    try:
        texto = extrair_texto_dados(caminho.read_bytes(), truncar=False)
    except (ToolError, OSError) as e:
        print(f"  Erro: {e}")
        return 0

    print(f"  Texto extraído: {len(texto)} caracteres")

    chunks = obter_splitter().split_documents(
        [Document(page_content=texto, metadata={"tema": tema, "fonte": str(caminho)})]
    )

    print(f"  Dividido em {len(chunks)} chunks")

    vectorstore.add_documents(chunks)

    print(f"  Indexado com sucesso (tema: '{tema}')")
    return len(chunks)


# Baixa cada tema de TEMAS da Wikipédia em português e grava os embeddings.
def indexar_wikipedia():
    vectorstore = obter_vectorstore()
    splitter = obter_splitter()

    adicionados = 0
    pulados = 0

    for tema in TEMAS:
        if alr_index(vectorstore, tema):
            print(f"Pulado (já indexado): {tema}")
            pulados += 1
            continue

        try:
            documentos = WikipediaLoader(
                query=tema,
                lang="pt",
                load_max_docs=1,
            ).load()
        except Exception as e:
            print(f"Erro ao carregar '{tema}': {e}")
            continue

        if not documentos:
            print(f"Sem conteúdo retornado para '{tema}'. Pulando.")
            continue

        pedacos = splitter.split_documents(documentos)
        for pedaco in pedacos:
            pedaco.metadata["tema"] = tema

        vectorstore.add_documents(pedacos)
        adicionados += 1
        print(f"Indexado: {tema} ({len(pedacos)} pedaços)")

    print("\nResumo:")
    print(f"  Temas adicionados: {adicionados}")
    print(f"  Temas pulados:     {pulados}")
    print(f"  Total na base:     {contar_trechos(vectorstore)}")
    print(f"\nBase salva em: {PASTA_CHROMA}")


# Mostra os temas únicos que existem na base e o total de trechos.
def listar_temas():
    vectorstore = obter_vectorstore()
    resultado = vectorstore.get()

    if not resultado or not resultado.get("metadatas"):
        print("Base de conhecimento vazia.")
        return

    temas = set()
    for meta in resultado["metadatas"]:
        if "tema" in meta:
            temas.add(meta["tema"])

    total = len(resultado["ids"])
    print(f"\nBase de conhecimento: {total} trechos indexados")
    print(f"Temas ({len(temas)}):\n")
    for tema in sorted(temas):
        print(f"  - {tema}")


def main():
    config.exigir("SH3LL_EMBEDDING_MODEL")

    parser = argparse.ArgumentParser(
        description="Indexa conteúdo na base ChromaDB para RAG."
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        help="Caminho de um arquivo PDF ou pasta com PDFs. Se omitido, indexa Wikipedia.",
    )
    parser.add_argument(
        "--tema",
        help="Nome do tema para indexação de PDF (padrão: nome do arquivo).",
    )
    parser.add_argument(
        "--remover",
        help="Remove um tema da base de conhecimento.",
    )
    parser.add_argument(
        "--listar",
        action="store_true",
        help="Lista os temas indexados na base.",
    )
    parser.add_argument(
        "--forcar",
        action="store_true",
        help="Reindexa um PDF mesmo que o tema já exista na base.",
    )

    args = parser.parse_args()

    if args.listar:
        listar_temas()
        return

    if args.remover:
        vectorstore = obter_vectorstore()
        removidos = remover_tema(vectorstore, args.remover)
        if removidos:
            print(f"\n{removidos} trechos removidos.")
        else:
            print(f"Tema '{args.remover}' não encontrado na base.")
        return

    # Se um arquivo/pasta foi informado, indexa PDF(s)
    if args.arquivo:
        caminho = Path(args.arquivo)
        total_chunks = 0
        vectorstore = obter_vectorstore()

        if caminho.is_file():
            if not caminho.suffix.lower() == ".pdf":
                print(f"Erro: {caminho.name} não é um PDF.")
                sys.exit(1)
            total_chunks = indexar_pdf(caminho, vectorstore, args.tema, args.forcar)

        elif caminho.is_dir():
            pdfs = sorted(caminho.glob("*.pdf"))
            if not pdfs:
                print(f"Nenhum PDF encontrado em {caminho}/")
                return
            print(f"Encontrados {len(pdfs)} PDF(s) em {caminho}/")

            for arquivo in pdfs:
                total_chunks += indexar_pdf(arquivo, vectorstore, None, args.forcar)

        else:
            print(f"Caminho não encontrado: {args.arquivo}")
            sys.exit(1)

        print(f"\n{'=' * 50}")
        print(f"Total de chunks adicionados: {total_chunks}")
        print(f"Total na base: {contar_trechos(vectorstore)}")
        print(f"Base salva em: {PASTA_CHROMA}")
        return

    # Sem argumento: indexa Wikipedia (comportamento padrão)
    indexar_wikipedia()


if __name__ == "__main__":
    main()
