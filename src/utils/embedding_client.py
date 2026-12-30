import hashlib
import random
from typing import List
import os
from openai import OpenAI
from dotenv import load_dotenv

from src.utils.api_settings import request_timeout_seconds
from src.utils.demo_mode import is_demo_mode

EMBEDDING_MODEL_ENV = "EMBEDDING_MODEL_NAME"
EMBEDDING_DIMENSION_ENV = "EMBEDDING_DIMENSION"
OPENAI_EMBEDDING_PROVIDER = "openai"
EMBEDDING_MAX_RETRIES = 2


class MockEmbeddingClient:
    """
    Deterministic mock embedding client for testing the retrieval pipeline.

    This does not produce meaningful semantic embeddings.
    It only ensures that the same text always maps to the same vector.
    """

    def __init__(self, dimension: int = 64):
        self.dimension = dimension
        self.provider = "mock"
        self.model_name = "mock"

    def embed_text(self, text: str) -> list[float]:
        seed = int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % (2**32)
        rng = random.Random(seed)

        return [rng.uniform(-1.0, 1.0) for _ in range(self.dimension)]

class OpenAIEmbeddingClient:
    """
    OpenAI embedding client for semantic retrieval.
    """

    def __init__(self):
        load_dotenv()

        # Demo mode must not call a paid embedding API. The mock vectors have a different
        # size from the real ones, so switching silently would corrupt saved indexes.
        if is_demo_mode():
            raise ValueError(
                "Real embeddings are turned off in demo mode. Keep 'Use mock embedding client' ticked."
            )

        api_key = os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("BASE_URL")
        if not api_key:
            raise ValueError("OPENAI_API_KEY is missing. Please set it in your .env file.")
        if not base_url:
            raise ValueError("BASE_URL is missing. Please set it in your .env file.")

        self.model_name = _required_setting(EMBEDDING_MODEL_ENV).strip()
        self.dimension = _positive_int_setting(EMBEDDING_DIMENSION_ENV)
        self.provider = OPENAI_EMBEDDING_PROVIDER
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=request_timeout_seconds(),
            max_retries=EMBEDDING_MAX_RETRIES,
        )

    def embed_text(self, text: str) -> list[float]:
        """
        Convert input text into an embedding vector.
        """
        text = text.strip()
        if not text:
            raise ValueError("Input text for embedding cannot be empty.")

        response = self.client.embeddings.create(
            model= self.model_name,
            input= text,
            encoding_format="float"
        )
        vector = response.data[0].embedding
        # A vector of another size would not match the saved index, so refuse it here.
        if len(vector) != self.dimension:
            raise ValueError(
                f"The embedding model returned {len(vector)} numbers, but {EMBEDDING_DIMENSION_ENV} is {self.dimension}."
            )
        return vector


def _required_setting(name: str) -> str:
    value = (os.getenv(name) or "").strip()
    if not value:
        raise ValueError(
            f"{name} is missing. Set it in your .env file to an embedding model name, "
            "for example the one your provider lists for embeddings."
        )
    return value


def _positive_int_setting(name: str) -> int:
    value = _required_setting(name)
    if not value.isdigit() or int(value) <= 0:
        raise ValueError(f"{name} must be a positive whole number, the size of the embedding vector.")
    return int(value)