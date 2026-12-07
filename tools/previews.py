#!/usr/bin/env python3
"""Decode the tone files of a .ufw into WAV previews (requires msbc_decode.exe).

    python tools/previews.py firmware.ufw out_dir/ --decoder /path/msbc_decode.exe
"""
import argparse
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ufw import Ufw  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ufw")
    ap.add_argument("outdir")
    ap.add_argument("--decoder", required=True, help="JieLi msbc_decode.exe")
    args = ap.parse_args()

    u = Ufw(open(args.ufw, "rb").read())
    u.parse()
    os.makedirs(args.outdir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="previews_")
    for e in u.tone_entries:
        if not e["name"].endswith(".msbc"):
            continue
        src = os.path.join(tmp, e["name"])
        open(src, "wb").write(u.tone_data(e["name"]))
        wav = os.path.join(args.outdir, e["name"][:-5] + ".wav")
        subprocess.run([args.decoder, src, wav], check=True)
        print(f"  {e['name']:18} -> {os.path.basename(wav)} ({os.path.getsize(wav)} B)")


if __name__ == "__main__":
    main()
