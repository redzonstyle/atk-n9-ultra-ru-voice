#!/usr/bin/env python3
"""Rebuild a JieLi UFW firmware package with replaced tone files.

Two modes
---------
1) Same-size replacement (no layout change):

       python tools/build.py base.ufw out.ufw --tone-dir my_tone/
                                            [--only bt_conn.msbc ...]

   Every file in `my_tone/` whose name matches a tone entry and whose size
   matches the existing slot is written in.

2) Relayout + replacement (slot sizes may change, directory total stays fixed):

       python tools/build.py base.ufw out.ufw --tone-dir my_tone/ --relayout

   Tone entries are resized to the file sizes found in `my_tone/`; entries with
   no matching file keep their size.  The sum must fit the directory.

All CRC layers are recomputed and verified before the file is written.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ufw import Ufw  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("out")
    ap.add_argument("--tone-dir", required=True)
    ap.add_argument("--only", nargs="*", default=None,
                    help="limit to these tone file names")
    ap.add_argument("--relayout", action="store_true", help="resize slots to file sizes")
    args = ap.parse_args()

    raw = open(args.base, "rb").read()
    u = Ufw(raw)
    u.parse()
    if not u.tone:
        sys.exit("this firmware has no tone directory")

    files = {}
    for e in u.tone_entries:
        p = os.path.join(args.tone_dir, e["name"])
        if os.path.isfile(p):
            files[e["name"]] = open(p, "rb").read()
    if args.only:
        files = {k: v for k, v in files.items() if k in args.only}
    if not files:
        sys.exit(f"no matching tone files in {args.tone_dir}")
    print(f"replacing {len(files)} tone file(s): {', '.join(sorted(files))}")

    if args.relayout:
        sizes = []
        for e in u.tone_entries:
            sizes.append(len(files[e["name"]]) if e["name"] in files else e["size"])
        total = sum(sizes)
        cap = u.tone_capacity()
        print(f"relayout: total={total} capacity={cap}")
        if total > cap:
            sys.exit(f"does not fit: {total - cap} bytes over capacity")
        u.relayout_tone(sizes)

    for name, data in files.items():
        u.set_tone_data(name, data)
    u.fix_tone_dir()

    out = u.build()
    v = Ufw(out)
    v.parse()
    ok, problems = v.verify(out)
    print("CRC verification:", "OK" if ok else "FAILED: " + ", ".join(problems))
    if not ok:
        sys.exit(1)
    open(args.out, "wb").write(out)
    print(f"wrote {args.out} ({len(out)} bytes)")


if __name__ == "__main__":
    main()
