"""CLI entry point for AIRAVAT-SURAKSHA host runtime and maintenance tools."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import ConfigError, load_config  # noqa: E402
from runtime import AiravatRuntime, configure_logging, install_signal_handlers  # noqa: E402
from database import EventStorage  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AIRAVAT-SURAKSHA Host Runtime")
    parser.add_argument("--config", required=True, help="Path to JSON configuration file")
    parser.add_argument("--mode", choices=["simulation", "hardware"], help="Override config mode")
    parser.add_argument("--validate-only", action="store_true", help="Validate config and exit")
    parser.add_argument("--integrity-check", action="store_true", help="Run SQLite integrity check and exit")
    parser.add_argument("--backup", metavar="DEST", help="Create a verified SQLite backup and exit")
    parser.add_argument("--restore", metavar="SRC", help="Restore SQLite database from backup and exit")
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
        if args.mode:
            cfg.mode = args.mode
            from config import validate_config

            validate_config(cfg)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    if args.validate_only:
        print(f"Config valid: mode={cfg.mode} node_id={cfg.node_id}")
        return 0

    configure_logging(cfg)

    if args.integrity_check:
        store = EventStorage(cfg.database.path)
        ok, msg = store.integrity_check()
        store.close()
        print(f"integrity_check: {msg}")
        return 0 if ok else 1

    if args.backup:
        store = EventStorage(cfg.database.path)
        dest = store.backup(args.backup)
        store.close()
        print(f"Backup written to: {dest}")
        return 0

    if args.restore:
        EventStorage.restore(args.restore, cfg.database.path)
        print(f"Restored {cfg.database.path} from {args.restore}")
        return 0

    runtime = AiravatRuntime(cfg)
    install_signal_handlers(runtime)
    runtime.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
