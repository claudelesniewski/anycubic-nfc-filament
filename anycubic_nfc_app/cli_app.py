import argparse
import json
import sys
from typing import Any, Optional

from .nfc_manager.spool_reader import SpoolData

FILAMENT_PRESETS: dict[str, dict[str, Any]] = {
    "PLA": {
        "type": "PLA",
        "range_a": {"nozzle_min": 190, "nozzle_max": 230},
        "bed_min": 50, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PLA+": {
        "type": "PLA+",
        "range_a": {"nozzle_min": 190, "nozzle_max": 230},
        "bed_min": 50, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PLA High Speed": {
        "type": "PLA High Speed",
        "range_a": {"speed_min": 50, "speed_max": 150, "nozzle_min": 190, "nozzle_max": 210},
        "range_b": {"speed_min": 150, "speed_max": 300, "nozzle_min": 210, "nozzle_max": 230},
        "range_c": {"speed_min": 300, "speed_max": 600, "nozzle_min": 230, "nozzle_max": 260},
        "bed_min": 50, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PLA Matte": {
        "type": "PLA Matte",
        "range_a": {"nozzle_min": 210, "nozzle_max": 230},
        "bed_min": 50, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PLA Silk": {
        "type": "PLA Silk",
        "range_a": {"nozzle_min": 215, "nozzle_max": 230},
        "bed_min": 50, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PETG": {
        "type": "PETG",
        "range_a": {"nozzle_min": 220, "nozzle_max": 260},
        "bed_min": 70, "bed_max": 90,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "ASA": {
        "type": "ASA",
        "range_a": {"nozzle_min": 240, "nozzle_max": 280},
        "bed_min": 90, "bed_max": 110,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "ABS": {
        "type": "ABS",
        "range_a": {"nozzle_min": 240, "nozzle_max": 280},
        "bed_min": 80, "bed_max": 100,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "TPU": {
        "type": "TPU",
        "range_a": {"nozzle_min": 210, "nozzle_max": 250},
        "bed_min": 30, "bed_max": 60,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
    "PLA Luminous": {
        "type": "PLA Luminous",
        "range_a": {"nozzle_min": 190, "nozzle_max": 230},
        "bed_min": 35, "bed_max": 45,
        "diameter": 1.75, "length": 330, "weight": 1000,
    },
}

PRESET_LIST = ", ".join(FILAMENT_PRESETS.keys())


def _resolve_preset(name: str) -> Optional[str]:
    """Resolve a filament name to a canonical preset key (case-insensitive)."""
    if name in FILAMENT_PRESETS:
        return name
    for key in FILAMENT_PRESETS:
        if key.lower() == name.lower():
            return key
    return None


def _build_specs(args: argparse.Namespace) -> dict[str, Any]:
    """Build spool specs dict from CLI args, starting from a preset."""
    preset_name = args.preset or args.type or "PLA"
    key = _resolve_preset(preset_name)
    if not key:
        print(f"Error: Unknown filament type '{preset_name}'.", file=sys.stderr)
        print(f"Available presets: {PRESET_LIST}", file=sys.stderr)
        sys.exit(1)

    # Deep-copy the preset so we don't mutate it
    specs: dict[str, Any] = {k: (dict(v) if isinstance(v, dict) else v)
                              for k, v in FILAMENT_PRESETS[key].items()}

    # Per-field overrides
    if args.type:
        specs["type"] = args.type
    if args.color:
        color = args.color if args.color.startswith("#") else f"#{args.color}"
        specs["color"] = color
    if args.nozzle_min is not None:
        specs["range_a"]["nozzle_min"] = args.nozzle_min
    if args.nozzle_max is not None:
        specs["range_a"]["nozzle_max"] = args.nozzle_max
    if args.bed_min is not None:
        specs["bed_min"] = args.bed_min
    if args.bed_max is not None:
        specs["bed_max"] = args.bed_max
    if args.diameter is not None:
        specs["diameter"] = args.diameter
    if args.length is not None:
        specs["length"] = args.length
    if args.weight is not None:
        specs["weight"] = args.weight

    return specs


def _add_filament_args(parser: argparse.ArgumentParser) -> None:
    """Add shared filament configuration arguments to a subparser."""
    parser.add_argument("--preset", type=str, default=None, metavar="TYPE",
                        help=f"Filament preset to load ({PRESET_LIST})")
    parser.add_argument("--type", type=str, default=None, metavar="TYPE",
                        help="Filament type string written to the tag (defaults to preset)")
    parser.add_argument("--color", type=str, default=None, metavar="#RRGGBB",
                        help="Filament color as hex (e.g. #ff6600)")
    parser.add_argument("--nozzle-min", type=int, default=None, dest="nozzle_min",
                        metavar="TEMP", help="Min nozzle temperature (°C)")
    parser.add_argument("--nozzle-max", type=int, default=None, dest="nozzle_max",
                        metavar="TEMP", help="Max nozzle temperature (°C)")
    parser.add_argument("--bed-min", type=int, default=None, dest="bed_min",
                        metavar="TEMP", help="Min bed temperature (°C)")
    parser.add_argument("--bed-max", type=int, default=None, dest="bed_max",
                        metavar="TEMP", help="Max bed temperature (°C)")
    parser.add_argument("--diameter", type=float, default=None, metavar="MM",
                        help="Filament diameter in mm (default 1.75)")
    parser.add_argument("--length", type=int, default=None, metavar="M",
                        help="Filament length in meters (default 330)")
    parser.add_argument("--weight", type=int, default=None, metavar="G",
                        help="Filament weight in grams (default 1000)")


# ---------------------------------------------------------------------------
# Export format generators
# ---------------------------------------------------------------------------

def _to_flipper_nfc(spool_data: SpoolData) -> str:
    """
    Render a Flipper Zero NTAG213 .nfc file from spool page data.

    The Flipper Zero can write this file to any blank NTAG213 sticker via
    NFC > Saved > <file> > Write. Pages 0-3 are left as zeros (management
    pages the tag already has); the printer only cares about pages 4-39.
    """
    lines = [
        "Filetype: Flipper NFC device",
        "Version: 4",
        "# Device type can be ISO14443-3A, ISO14443-3B, ISO14443-4A, ISO14443-4B, ISO15693-3, FeliCa",
        "Device type: ISO14443-3A",
        "# UID is common for all formats",
        "UID: 00 00 00 00 00 00 00",
        "ATQA: 00 44",
        "SAK: 00",
        "# ISO14443-3A specific data",
        "Data format version: 2",
        "# Mifare Ultralight specific data",
        "Signature: " + " ".join(["00"] * 32),
        "Mifare version: 00 04 04 02 01 00 11 03",
        "Counter 0: 0",
        "Tearing 0: BD",
        "Counter 1: 0",
        "Tearing 1: BD",
        "Counter 2: 0",
        "Tearing 2: BD",
        f"Pages total: {len(spool_data.pages)}",
    ]
    for i, page in enumerate(spool_data.pages):
        hex_bytes = " ".join(f"{b:02X}" for b in page)
        lines.append(f"Page {i}: {hex_bytes}")
    lines.append("Failed authentication attempts: 0")
    return "\n".join(lines)


def _to_hex_table(spool_data: SpoolData) -> str:
    """
    Render a human-readable page-by-page hex table.

    Intended for use with NFC Tools Pro > More > Write blocks, or any other
    tool that lets you write raw bytes to individual NTAG213 pages.
    Only pages 4-39 need to be written (skip management pages 0-3 and 40-44).
    """
    header = (
        "Anycubic NFC Tag — Page-by-Page Hex Data\n"
        "=========================================\n"
        "Use with NFC Tools Pro > More > Write blocks\n"
        "Write ONLY pages 4–39. Skip management pages (0–3) and config pages (40–44).\n"
        "\n"
        f"{'Page':<6}  {'Dec':<4}  {'Hex bytes (space-separated)':<24}  ASCII\n"
        f"{'-'*6}  {'-'*4}  {'-'*24}  {'-'*4}"
    )
    rows = []
    for i, page in enumerate(spool_data.pages):
        if 4 <= i <= 39:
            hex_bytes = " ".join(f"{b:02X}" for b in page)
            ascii_repr = "".join(chr(b) if 32 <= b < 127 else "." for b in page)
            rows.append(f"0x{i:02X}   {i:<4}  {hex_bytes:<24}  {ascii_repr}")
    return header + "\n" + "\n".join(rows)


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------

def cmd_generate(args: argparse.Namespace) -> None:
    """Generate an NFC tag data file without any hardware."""
    specs = _build_specs(args)

    spool_data = SpoolData()
    spool_data.set_spool_specs(specs)

    fmt = args.format
    if fmt == "flipper":
        content = _to_flipper_nfc(spool_data)
        default_ext = ".nfc"
    elif fmt == "hex":
        content = _to_hex_table(spool_data)
        default_ext = ".txt"
    elif fmt == "binary":
        raw = b"".join(spool_data.pages)
        slug = specs["type"].lower().replace(" ", "_")
        out_path = args.output or f"anycubic_{slug}.bin"
        with open(out_path, "wb") as f:
            f.write(raw)
        print(f"Binary file written: {out_path}  ({len(raw)} bytes)")
        return
    else:
        print(f"Error: Unknown format '{fmt}'.", file=sys.stderr)
        sys.exit(1)

    slug = specs["type"].lower().replace(" ", "_")
    out_path = args.output or f"anycubic_{slug}{default_ext}"
    with open(out_path, "w") as f:
        f.write(content)

    # Summary
    ra = specs["range_a"]
    color_str = specs.get("color") or "(none)"
    print(f"Generated: {out_path}")
    print(f"  Type    : {specs['type']}")
    print(f"  Color   : {color_str}")
    print(f"  Nozzle  : {ra.get('nozzle_min')}–{ra.get('nozzle_max')} °C")
    print(f"  Bed     : {specs['bed_min']}–{specs['bed_max']} °C")
    if fmt == "flipper":
        print()
        print("To write: copy the .nfc file to your Flipper Zero SD card under /nfc/,")
        print("then use NFC > Saved > <file> > Write.")
    elif fmt == "hex":
        print()
        print("To write: open NFC Tools Pro on your phone, tap More > Write blocks,")
        print("and enter each page's hex bytes as shown in the table (pages 4–39 only).")


def cmd_write(args: argparse.Namespace) -> None:
    """Write filament specs to an NFC tag via a connected PC reader."""
    try:
        from .nfc_manager.spool_reader import SpoolReader
        from .nfc_manager.nfc_reader import NFCReader
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("Install pyscard to use hardware NFC commands.", file=sys.stderr)
        sys.exit(1)

    if args.preferred_reader:
        NFCReader.preferred_reader = args.preferred_reader

    specs = _build_specs(args)
    spool_reader = SpoolReader()

    if not spool_reader.get_connection_state():
        print("Error: No compatible NFC reader detected.", file=sys.stderr)
        print("Supported readers: ACR122U, ACR1252U (PICC), ACR1552U (PICC)", file=sys.stderr)
        print("Tip: use --print-readers to list connected devices.", file=sys.stderr)
        sys.exit(1)

    ra = specs["range_a"]
    print(f"Writing tag: {specs['type']}  nozzle {ra.get('nozzle_min')}–{ra.get('nozzle_max')} °C  "
          f"bed {specs['bed_min']}–{specs['bed_max']} °C")
    print("Place the NFC tag on the reader…")

    success = spool_reader.write_spool(specs)
    if success:
        print("Tag written successfully.")
    else:
        print("Error: Failed to write tag.", file=sys.stderr)
        sys.exit(1)


def cmd_read(args: argparse.Namespace) -> None:
    """Read filament specs from an NFC tag via a connected PC reader."""
    try:
        from .nfc_manager.spool_reader import SpoolReader
        from .nfc_manager.nfc_reader import NFCReader
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.preferred_reader:
        NFCReader.preferred_reader = args.preferred_reader

    spool_reader = SpoolReader()
    if not spool_reader.get_connection_state():
        print("Error: No compatible NFC reader detected.", file=sys.stderr)
        sys.exit(1)

    print("Place the NFC tag on the reader…")
    spool_data = spool_reader.read_spool()

    if spool_data:
        print(json.dumps(spool_data, indent=4))
    else:
        print("Error: Failed to read tag.", file=sys.stderr)
        sys.exit(1)


def cmd_dump(args: argparse.Namespace) -> None:
    """Dump raw page data from an NFC tag via a connected PC reader."""
    try:
        from .nfc_manager.spool_reader import SpoolReader
        from .nfc_manager.nfc_reader import NFCReader
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.preferred_reader:
        NFCReader.preferred_reader = args.preferred_reader

    spool_reader = SpoolReader()
    if not spool_reader.get_connection_state():
        print("Error: No compatible NFC reader detected.", file=sys.stderr)
        sys.exit(1)

    print("Place the NFC tag on the reader…")
    uid, dump_data = spool_reader.read_spool_raw()

    if dump_data:
        out_path = args.output or f"spool_dump_{uid}.txt"
        with open(out_path, "w") as f:
            f.write(dump_data)
        print(f"Dump written: {out_path}")
    else:
        print("Error: Failed to read tag.", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def start_cli() -> None:
    parser = argparse.ArgumentParser(
        prog="anycubic-nfc",
        description=(
            "Anycubic NFC Filament Tag Tool\n\n"
            "Generate NFC tag files for phone-based writing (no PC reader needed),\n"
            "or read/write/dump tags directly with a compatible PC NFC reader."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--preferred-reader", type=str, default=None, dest="preferred_reader",
                        metavar="PATTERN",
                        help="Filter NFC reader by name substring (e.g. 'acr122')")
    parser.add_argument("--print-readers", action="store_true", dest="print_readers",
                        help="List connected NFC readers and exit")

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    # --- generate ---
    gen = sub.add_parser(
        "generate",
        help="Generate NFC tag data file (no hardware needed)",
        description=(
            "Generate an NFC tag data file from filament specs without any hardware.\n\n"
            "Formats:\n"
            "  flipper  Flipper Zero .nfc file — write via NFC > Saved > <file> > Write\n"
            "  hex      Human-readable page table — for NFC Tools Pro 'Write blocks'\n"
            "  binary   Raw binary blob (180 bytes)\n\n"
            "Example:\n"
            "  anycubic-nfc generate --preset PETG --color '#00aaff' --format flipper"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_filament_args(gen)
    gen.add_argument("--format", choices=["flipper", "hex", "binary"], default="flipper",
                     help="Output format (default: flipper)")
    gen.add_argument("--output", type=str, default=None, metavar="FILE",
                     help="Output file path (default: auto-named from filament type)")
    gen.set_defaults(func=cmd_generate)

    # --- write ---
    wr = sub.add_parser(
        "write",
        help="Write to NFC tag via PC reader",
        description="Write filament specs to an NTAG213 sticker using a connected PC NFC reader.",
    )
    _add_filament_args(wr)
    wr.set_defaults(func=cmd_write)

    # --- read ---
    rd = sub.add_parser(
        "read",
        help="Read from NFC tag via PC reader",
        description="Read and print filament specs from an NTAG213 sticker as JSON.",
    )
    rd.set_defaults(func=cmd_read)

    # --- dump ---
    dp = sub.add_parser(
        "dump",
        help="Dump raw page data from NFC tag via PC reader",
        description="Read raw page data from an NTAG213 sticker and save to a text file.",
    )
    dp.add_argument("--output", type=str, default=None, metavar="FILE",
                    help="Output file path (default: spool_dump_<uid>.txt)")
    dp.set_defaults(func=cmd_dump)

    args = parser.parse_args()

    if args.print_readers:
        try:
            from smartcard.System import readers as get_readers
            connected = [r.name for r in get_readers()]
            if connected:
                print("Connected readers:")
                for name in connected:
                    print(f"  {name}")
            else:
                print("No NFC readers found.")
        except ImportError:
            print("Error: pyscard is not installed.", file=sys.stderr)
        return

    if not args.command:
        parser.print_help()
        return

    args.func(args)
