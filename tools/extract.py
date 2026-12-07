#!/usr/bin/env python3
"""Extract files from a JieLi UFW firmware package.

Examples
--------
    python tools/extract.py firmware.ufw out/            # everything
    python tools/extract.py firmware.ufw out/ --tone     # only the tone directory
    python tools/extract.py firmware.ufw out/ --flash    # only the decrypted flash.bin
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ufw import Ufw  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ufw")
    ap.add_argument("outdir")
    ap.add_argument("--tone", action="store_true", help="only extract the tone directory")
    ap.add_argument("--flash", action="store_true", help="only extract decrypted flash.bin")
    args = ap.parse_args()

    u = Ufw(open(args.ufw, "rb").read())
    u.parse()
    os.makedirs(args.outdir, exist_ok=True)
    print(f"chip={u.chip} entries={u.numents} chipkey={u.chipkey:#06x}")

    if args.flash:
        open(os.path.join(args.outdir, "flash.bin"), "wb").write(bytes(u.flash))
        print("  wrote flash.bin")
        return

    if args.tone:
        if not u.tone:
            sys.exit("no tone directory in this image")
        out = os.path.join(args.outdir, "tone")
        os.makedirs(out, exist_ok=True)
        for e in u.tone_entries:
            data = u.tone_data(e["name"])
            open(os.path.join(out, e["name"]), "wb").write(data)
            print(f"  {e['name']:18} {len(data):7} B")
        return

    for t in u.top:
        if t["size"] and t["name"] not in ("app_dir_head",):
            data = bytes(u.flash[t["eoff"]:t["eoff"] + t["size"]])
            open(os.path.join(args.outdir, t["name"]), "wb").write(data)
            print(f"  top  {t['name']:18} {len(data):7} B")
    for a in u.app:
        if a["name"] == "tone":
            continue
        data = bytes(u.flash[a["data_off"]:a["data_off"] + a["data_size"]])
        open(os.path.join(args.outdir, a["name"]), "wb").write(data)
        print(f"  app  {a['name']:18} {len(data):7} B")
    if u.tone:
        out = os.path.join(args.outdir, "tone")
        os.makedirs(out, exist_ok=True)
        for e in u.tone_entries:
            data = u.tone_data(e["name"])
            open(os.path.join(out, e["name"]), "wb").write(data)
            print(f"  tone {e['name']:18} {len(data):7} B")


if __name__ == "__main__":
    main()
