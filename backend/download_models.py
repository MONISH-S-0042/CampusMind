import os
from huggingface_hub import snapshot_download

for key in ("EMBEDDING_MODEL", "RERANK_MODEL"):
    snapshot_download(os.environ[key])