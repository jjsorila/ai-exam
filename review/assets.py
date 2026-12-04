"""Validate offline cache contents without invoking the model or a registry."""
import json
import os
import re
from pathlib import Path


def verify(model_root, cache, model):
    name, separator, tag = model.rpartition(":")
    if not separator:
        name, tag = model, "latest"
    parts = name.split("/")
    if not all(re.fullmatch(r"[\w.-]+", p) and p not in (".", "..") for p in [*parts, tag]):
        raise ValueError("Invalid local model name")
    if len(parts) == 1:
        parts.insert(0, "library")
    if len(parts) == 2:
        parts.insert(0, "registry.ollama.ai")
    manifest = json.loads((model_root / "manifests").joinpath(*parts, tag).read_bytes())
    if not manifest["layers"]:
        raise ValueError("No Ollama model layers")
    for layer in [manifest["config"], *manifest["layers"]]:
        digest = layer["digest"]
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("Invalid model digest")
        blob = model_root / "blobs" / digest.replace(":", "-")
        if blob.stat().st_size != layer["size"]:
            raise ValueError("Incomplete Ollama blob")
    if (cache / "db/trivy.db").stat().st_size == 0 or not json.loads((cache / "db/metadata.json").read_bytes())["Version"]:
        raise ValueError("Incomplete Trivy database")


if __name__ == "__main__":
    try:
        verify(Path("/models-root/models"), Path("/cache"), os.environ["EXAM_MODEL"])
    except (OSError, KeyError, TypeError, ValueError):
        raise SystemExit("Offline assets are incomplete; provision the model and scanner cache.")
