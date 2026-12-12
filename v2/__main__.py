"""Start a loopback-only workspace from the repository root with python -m v2."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--api-port", type=int, default=8102)
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Download pinned sources and BGE, then build the index and exit.",
    )
    args = parser.parse_args()
    if Path.cwd() != ROOT:
        parser.error("Run at the project root.")
    if args.prepare:
        from huggingface_hub import snapshot_download

        from research.corpus import publish
        from research.index import MODEL, REVISION, VN, build

        publish(VN, download=True)
        snapshot_download(MODEL, revision=REVISION)
        build(VN)
        return
    sys.path.insert(0, str(ROOT / "backend"))
    config_file = args.env_file or ROOT / ".env"
    if args.env_file and not config_file.is_file():
        parser.error("The selected provider configuration does not exist.")
    shared = False
    if not args.env_file and not config_file.exists() and (ROOT / ".git").is_file():
        # In a linked checkout reuse only the original local gateway settings.
        common = Path(
            subprocess.check_output(
                ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                text=True,
            ).strip()
        )
        config_file = common.parent / ".env"
        shared = True
    if config_file.is_file():
        config = dotenv_values(config_file, interpolate=False)
        for key in (
            "NINE_ROUTER_MODEL",
            "NINE_ROUTER_ENDPOINT",
            "NINE_ROUTER_API_KEY",
            "OLLAMA_MODEL",
            "OLLAMA_URL",
            "GROQ_API_KEY",
            "GROQ_MODEL",
        ):
            if config.get(key) and (not shared or key.startswith("NINE_ROUTER_")):
                os.environ.setdefault(key, config[key])
    os.environ.setdefault("DEFAULT_PROVIDER", "9router")
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        OPENBLAS_NUM_THREADS="1",
    )
    import uvicorn
    from fastapi.staticfiles import StaticFiles

    from .api import create_app

    app = create_app()
    if not args.api_only:
        cache = ROOT / "frontend" / ".cache"
        marker = cache / "workspace.txt"
        if not marker.exists():
            parser.error("Run npm run build:v2 inside frontend first")
        web = (cache / marker.read_text("utf8").strip() / "out").resolve()
        if (
            not web.is_relative_to(cache.resolve())
            or not (web / "index.html").is_file()
        ):
            parser.error("Invalid V2 export. Run npm run build:v2 inside frontend")
        app.mount("/", StaticFiles(directory=web, html=True), name="workspace")
    uvicorn.run(app, host="127.0.0.1", port=args.api_port, access_log=False)


if __name__ == "__main__":
    main()
