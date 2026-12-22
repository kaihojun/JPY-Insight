"""Check that a running Chroma server exposes another process's writes immediately.

Run after starting the local server. Uses an isolated temporary collection,
no production news, and no Gemini requests.
"""
import argparse
import subprocess
import sys
from uuid import uuid4

import chromadb
from chromadb.config import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    client = chromadb.HttpClient(
        host="127.0.0.1", port=args.port,
        settings=Settings(anonymized_telemetry=False),
    )
    name = f"jpy_rag_http_check_{uuid4().hex}"
    index = client.create_collection(
        name=name, embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )
    try:
        index.upsert(ids=["old"], embeddings=[[0.0, 1.0]], documents=["old"])
        before = index.query(query_embeddings=[[1.0, 0.0]], n_results=1)["ids"][0]
        if before != ["old"]:
            raise AssertionError(f"Unexpected initial result: {before}")
        # A different Python interpreter (like the management command) writes.
        writer = """
import sys
import chromadb
from chromadb.config import Settings
client = chromadb.HttpClient(host="127.0.0.1", port=int(sys.argv[1]),
                            settings=Settings(anonymized_telemetry=False))
index = client.get_collection(sys.argv[2], embedding_function=None)
index.upsert(ids=["new"], embeddings=[[1.0, 0.0]], documents=["new"])
"""
        subprocess.run(
            [sys.executable, "-c", writer, str(args.port), name],
            check=True, timeout=30,
        )
        # Keep the original reader alive; do not reconnect or restart it.
        after = index.query(query_embeddings=[[1.0, 0.0]], n_results=1)["ids"][0]
        if index.count() != 2 or after != ["new"]:
            raise AssertionError(f"New document not visible: {after}")
        print("PASS: cross-process write is searchable without a reader restart.")
    finally:
        client.delete_collection(name)


if __name__ == "__main__":
    main()
