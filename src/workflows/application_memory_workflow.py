from src.utils.llm_client import MockLLMClient, OpenAIClient
from src.tools.application_retriever import ApplicationRetriever
from src.agents.application_memory_agent import ApplicationMemoryAgent
from src.tools.embedding_application_retriever import EmbeddingApplicationRetriever
from src.tools.owner_paths import embedding_cache_path, owner_key
from src.utils.embedding_cache import CachedEmbeddingClient
from src.utils.embedding_client import MockEmbeddingClient, OpenAIEmbeddingClient
from src.tools.chroma_application_retriever import ChromaApplicationRetriever, build_chroma_collection_name


def _resolve_source(source) -> tuple[list[dict] | None, str]:
    """A path is read by the retrievers. A store supplies its records and a per-owner key.

    The key keeps each account's Chroma collection and embedding cache separate, so one account's
    records are never returned for another account's question.
    """
    if isinstance(source, str):
        return None, ""
    return source.load_all(), owner_key(source.owner_email)


def _cached_openai_embeddings(account_key: str) -> CachedEmbeddingClient:
    """The paid embedding client, wrapped so each account's unchanged records are embedded once."""
    client = OpenAIEmbeddingClient()
    cache_path = embedding_cache_path(account_key, client.provider, client.model_name)
    return CachedEmbeddingClient(client, cache_path)


def run_application_memory_query(
    query: str,
    use_mock_llm: bool = True,
    top_k: int = 3,
    app_tracker_path: str = "data/applications.json",
    retrieval_mode: str = "keyword",
    use_mock_embedding: bool = True,
    verbose: bool = True
):
    records, owner_key = _resolve_source(app_tracker_path)

    if retrieval_mode == 'keyword':
        retriever = ApplicationRetriever()
        retriever.load_records(app_tracker_path, records=records)
        retriever.build_documents()
        retrieved_results = retriever.retrieve(query, top_k)

    elif retrieval_mode == 'embedding':
        embedding_client = MockEmbeddingClient() if use_mock_embedding else _cached_openai_embeddings(owner_key)
        retriever = EmbeddingApplicationRetriever(
            embedding_client=embedding_client,
            app_tracker_path=app_tracker_path,
        )
        retriever.load_records(records)
        retriever.build_documents()
        retriever.build_embedding_index()
        retrieved_results = retriever.retrieve(query, top_k)

    elif retrieval_mode == "chroma":
        if use_mock_embedding:
            embedding_client = MockEmbeddingClient()
        else:
            embedding_client = _cached_openai_embeddings(owner_key)

        base_name = f"appmem_{owner_key}" if owner_key else "application_memory"
        collection_name = build_chroma_collection_name(
            base_name=base_name,
            provider=embedding_client.provider,
            model_name=embedding_client.model_name,
            embedding_dim=embedding_client.dimension,
        )

        retriever = ChromaApplicationRetriever(
            embedding_client=embedding_client,
            app_tracker_path=app_tracker_path,
            collection_name=collection_name
        )

        retriever.load_records(records)
        retriever.build_documents()
        retriever.build_embedding_index()

        retrieved_results = retriever.retrieve(query, top_k)

    else:
        raise ValueError(f"Unsupported retrieval_mode: {retrieval_mode}")

    if not retrieved_results:
        ans = "No relevant application records were found for this query."
        return {
            "query": query,
            "retrieved_results": [],
            "answer": ans,
        }

    if use_mock_llm:
        llm_client = MockLLMClient()
        if verbose:
            print('Using MockLLMClient as api placeholder.')
    else:
        llm_client = OpenAIClient()
        if verbose:
            print('Using real LLM API as backend.')
    
    application_mem_agent = ApplicationMemoryAgent(llm_client)
    ans = application_mem_agent.ask(query, retrieved_results)

    res = {
        "query": query,
        "retrieved_results": retrieved_results,
        "answer": ans,
    }

    return res