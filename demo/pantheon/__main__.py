import argparse

from .server import serve
from .tour import run


def main() -> None:
    args = argparse.ArgumentParser(prog="pantheon", description="A runnable model of the agent platform. Scripted models, invented data, no keys.")
    args.add_argument("--tour", action="store_true", help="six short scenes in the terminal, instead of the web page")
    args.add_argument("--port", type=int, default=8700)
    chosen = args.parse_args()
    if chosen.tour:
        run()
    else:
        serve(chosen.port)


if __name__ == "__main__":
    main()
