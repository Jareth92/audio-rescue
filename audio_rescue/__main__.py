"""Audio Rescue command-line interface. No work happens without a subcommand."""
import sys

COMMANDS={
    "inventory":("inventory","Hash and inventory a collection; exact duplicate report"),
    "cache-fill":("cache_maintenance","Plan or backfill missing acoustic fingerprints"),
    "damage-audit":("damage_audit","Inspect MP3 frame chains and local decodability"),
    "plan":("organization","Build a dry-run move manifest from reviewed identities"),
    "move":("move_manifest","Check, explicitly apply, or reverse a manifest"),
    "demo":("demo","Run an offline, synthetic, self-contained move demonstration"),
}


def main(argv=None):
    from importlib import import_module
    args=list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h","--help","help"}:
        print("Audio Rescue — auditable multimedia recovery and organization")
        print("Usage: python -m audio_rescue <command> [options]\n")
        for cmd,(_,description) in COMMANDS.items():
            print(f"  {cmd:<14} {description}")
        print("\nUse <command> --help for options. No audio is uploaded by the CLI.")
        return 0
    if args[0] not in COMMANDS:
        print(f"Unknown command: {args[0]}",file=sys.stderr);return 2
    module=import_module("audio_rescue."+COMMANDS[args[0]][0])
    return module.main(args[1:])


if __name__=="__main__":
    raise SystemExit(main())
