"""Запуск FastAPI-приложения TulSU NGChat.

Использование:
    python run.py
    python run.py --reload
    python run.py --host 0.0.0.0 --port 8080 --reload
"""
from __future__ import annotations

import argparse
import os
import sys

import uvicorn

port = 8081

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Запуск TulSU NGChat (FastAPI + uvicorn)")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"), help="Хост (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")), help="Порт (default: 8000)")
    parser.add_argument("--reload", action="store_true", default=os.getenv("RELOAD", "0") == "1", help="Автоперезагрузка (dev)")
    parser.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")), help="Количество воркеров")
    parser.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "info"), help="Уровень логов")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.reload and args.workers > 1:
        print("⚠️  --reload несовместим с --workers > 1, принудительно workers=1", file=sys.stderr)
        args.workers = 1

    print(f"🚀 Запуск TulSU NGChat Frontend на http://{args.host}:{port} (reload={args.reload}, workers={args.workers})")

    uvicorn.run(
        "init_Fast_API:app",
        host=args.host,
        port=port,
        reload=args.reload,
        workers=args.workers,
        log_level=args.log_level,
    )


if __name__ == "__main__":
    main()