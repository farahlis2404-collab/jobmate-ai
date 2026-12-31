"""Explicit skill vocabulary for the per-job skills breakdown (F2b, decision D4).

Only these canonical skills are classified, and only through these aliases (whole words, case-insensitive).
This is deliberately separate from the matcher's broad alias table in src/agents/profile_matcher.py.
"""

SKILL_VOCABULARY: dict[str, tuple[str, ...]] = {
    "Python": ("python",),
    "Machine Learning": ("machine learning",),
    "Deep Learning": ("deep learning",),
    "Computer Vision": ("computer vision",),
    "Image Processing": ("image processing",),
    "PyTorch": ("pytorch",),
    "OpenCV": ("opencv",),
    "Data Preprocessing": ("data preprocessing", "preprocessing"),
    "OCR": ("ocr",),
    "Document AI": ("document ai",),
    "Multimodal AI": ("multimodal ai", "multimodal"),
    "LLM": ("llm", "llm agents", "large language model"),
    "AI Agents": ("ai agents", "ai agent", "llm agents"),
}
