from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

import config
from .common import ToolError

_vectorstore = None


# Cria a conexão com o Chroma uma vez só e reaproveita.
# Sem isso cada consulta da ferramenta abriria uma conexão nova.
def obter_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        embeddings = OllamaEmbeddings(model=config.MODELO_EMBEDDING, keep_alive=1800)
        _vectorstore = Chroma(
            collection_name=config.NOME_COLECAO,
            embedding_function=embeddings,
            persist_directory=config.PASTA_CHROMA,
        )
    return _vectorstore


def executar(pergunta: str) -> str:
    if not isinstance(pergunta, str) or not pergunta.strip() or len(pergunta.strip()) > 2000:
        raise ToolError("informe uma pergunta com até 2000 caracteres.")

    vectorstore = obter_vectorstore()
    retriever = vectorstore.as_retriever(
        search_type="mmr",
        search_kwargs={"k": 8, "fetch_k": 20, "lambda_mult": 0.5},
    )
    docs = retriever.invoke(pergunta.strip())

    if not docs:
        return "Nenhum trecho relevante encontrado na base de conhecimento."

    trechos = [
        f"[{i}] {doc.page_content}"
        for i, doc in enumerate(docs, start=1)
    ]
    return "\n\n".join(trechos)


SCHEMA = {
    "type": "function",
    "function": {
        "name": "consultar_conhecimento",
        "description": (
            "Consulta a base de conhecimento local do SH3LL. "
            "Contém artigos detalhados sobre história do Brasil, história mundial, filosofia, "
            "química, medicina, substâncias, e a organização política e institucional do Brasil, "
            "além de PDFs indexados pelo usuário. "
            "Use esta ferramenta SEMPRE que a pergunta mencionar temas que podem estar na base. "
            "NUNCA responda sobre temas da base de memória — consulte primeiro. "
            "Se a informação não estiver na base, a ferramenta avisa, e aí você pode "
            "recorrer a consultar_wikipedia ou buscar_web. "
            "Ao consultar, use termos específicos da pergunta (títulos, autores, conceitos), "
            "NUNCA nomes genéricos como 'artigo1', 'texto2', ou 'os artigos'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "pergunta": {
                    "type": "string",
                    "description": (
                        "A pergunta ou tópico a ser consultado na base. "
                        "Use termos específicos e concretos: títulos, autores, conceitos-chave. "
                        "NUNCA use nomes genéricos como 'artigo1', 'texto2', 'os artigos'."
                    ),
                },
            },
            "required": ["pergunta"],
        },
    },
}
