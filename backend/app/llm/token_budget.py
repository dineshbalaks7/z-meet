"""Compact schemas and local GPT-OSS token accounting; no model requests."""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import tiktoken

from app.core.config import BACKEND_DIR


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@lru_cache(maxsize=1)
def _encoding():
    directory = os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(BACKEND_DIR / "data" / "tokenizers"))
    url = "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
    # Never start a tokenizer download inside a meeting-processing request.
    if not (Path(directory) / hashlib.sha1(url.encode()).hexdigest()).is_file():
        return None
    try:
        return tiktoken.get_encoding("o200k_harmony")
    except Exception:
        return None


def count_tokens(text):
    encoding = _encoding()
    if encoding is None:
        # UTF-8 bytes are a conservative bound when no tokenizer has been cached.
        return len(text.encode("utf-8"))
    return len(encoding.encode(text, disallowed_special=()))


@lru_cache(maxsize=32)
def compact_schema(schema):
    def compact(node):
        if isinstance(node, list):
            return [compact(value) for value in node]
        if not isinstance(node, dict):
            return node
        result = {}
        for key, value in node.items():
            if key in ("title", "description", "default", "examples",
                       "minLength", "maxLength", "pattern", "format", "minimum", "maximum",
                       "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems", "maxItems",
                       "uniqueItems", "minProperties", "maxProperties"):
                continue
            if key == "const":
                # Groq documents enum in its schema subset. Preserve the same
                # single allowed value without relying on the const keyword.
                result["enum"] = [value]
                continue
            if key in ("properties", "$defs", "definitions"):
                # Property names such as title/description are DATA, not schema
                # annotations; preserve them while compacting each child schema.
                result[key] = {
                    name: compact(child) for name, child in value.items()
                    if not (key == "properties" and (
                        name == "validation_notes" or (name == "verification_status" and "default" in child)
                    ))
                }
            else:
                result[key] = compact(value)
        if "properties" in result:
            result["required"] = list(result["properties"])
            result["additionalProperties"] = False
        return result
    # Pydantic still validates the COMPLETE original schema after generation,
    # including constraints omitted from the provider's smaller schema subset.
    return compact(schema.model_json_schema())


if __name__ == "__main__":
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", str(BACKEND_DIR / "data" / "tokenizers"))
    tokenizer = tiktoken.get_encoding("o200k_harmony")
    print(f"Cached {tokenizer.name} locally; no model requests were made.")
