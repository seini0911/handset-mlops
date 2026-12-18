"""Command line: handset train | promote | rollback | export | simulate"""

import argparse
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(prog="handset")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("train", help="train, log and register a challenger")
    p.add_argument("--rows", type=int, default=20_000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--drift", action="store_true", help="train on the changed market")

    sub.add_parser("promote", help="run the quality gate; make the challenger champion")
    sub.add_parser("rollback", help="make the previous champion live again")

    p = sub.add_parser("export", help="copy the champion to a folder")
    p.add_argument("--to", type=Path, default=Path("build/model"))

    p = sub.add_parser("simulate", help="send traffic to the API")
    p.add_argument("--url", default="http://127.0.0.1:18000")
    p.add_argument("--count", type=int, default=500)
    p.add_argument("--drift", action="store_true")

    args = parser.parse_args()
    # Imported late so that --help stays fast.
    if args.command == "train":
        from handset.train import train

        train(args.rows, args.seed, args.drift)
    elif args.command == "promote":
        from handset.registry import promote

        sys.exit(0 if promote() else 1)
    elif args.command == "rollback":
        from handset.registry import rollback

        rollback()
    elif args.command == "export":
        from handset.registry import export

        export(args.to)
    elif args.command == "simulate":
        from handset.simulate import simulate

        simulate(args.url, args.count, args.drift)


if __name__ == "__main__":
    main()
