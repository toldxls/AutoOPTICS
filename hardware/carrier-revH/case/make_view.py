#!/usr/bin/env python3
"""Make case_view.html: the case, the board and what stands on it as a model
to turn round in a web browser, with each half of the case to hide, pull away
or cut through.

make_case.sh calls this with the pieces it has just rendered from case.scad
(one STL file for each colour) and it packs them into the page. The page is
one file with nothing to download: the drawing library (three.js, MIT licence)
is copied into it from ../explorer/vendor/.

    make_view.py <folder of view_*.stl, base.stl, lid.stl>
"""
import base64
import gzip
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# file, which group it is hidden and moved with, colour, finish (0 matt, 1 glossy, 2 metal)
PIECES = (
    ("base", "tray", 0xa9a59b, 0), ("lid", "lid", 0xbdb8ad, 0),
    ("view_pcb", "board", 0x1f6b3a, 1), ("view_parts", "board", 0x8d9299, 0), ("view_modules", "board", 0x23262d, 0),
    ("view_plunger", "board", 0x2b2e35, 1), ("view_green", "board", 0x2fbf4a, 1), ("view_yellow", "board", 0xf2c416, 1),
    ("view_red", "board", 0xe0352b, 1),
)


def read_stl(path):
    """A binary STL as (corners, triangles), with shared corners stored once."""
    data = open(path, "rb").read()
    count = struct.unpack_from("<I", data, 80)[0]
    corners, index, triangles = [], {}, []
    for i in range(count):
        v = struct.unpack_from("<9f", data, 84 + 50 * i + 12)
        for k in range(3):
            key = (round(v[3 * k], 3), round(v[3 * k + 1], 3), round(v[3 * k + 2], 3))
            if key not in index:
                index[key] = len(corners)
                corners.append(key)
            triangles.append(index[key])
    return corners, triangles


def main(folder):
    pieces, lo, hi = [], [1e9] * 3, [-1e9] * 3
    for name, group, colour, finish in PIECES:
        corners, triangles = read_stl(os.path.join(folder, name + ".stl"))
        for c in corners:
            for k in range(3):
                lo[k], hi[k] = min(lo[k], c[k]), max(hi[k], c[k])
        raw = struct.pack(f"<{len(corners) * 3}f", *[x for c in corners for x in c]) + struct.pack(f"<{len(triangles)}I", *triangles)
        pieces.append({"group": group, "colour": colour, "finish": finish, "nv": len(corners), "nt": len(triangles) // 3,
                       "data": base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()})
    scad = open(os.path.join(HERE, "board.scad")).read()
    usb_y = float(re.search(r"USB_Y = ([-\d.]+);", scad).group(1))
    info = {"pieces": pieces, "z": [round(lo[2], 2), round(hi[2], 2)], "usb_y": usb_y,
            "mid": [round((lo[0] + hi[0]) / 2, 2), round((lo[1] + hi[1]) / 2, 2)]}
    page = open(os.path.join(HERE, "case_page.html")).read()
    three = open(os.path.join(HERE, "..", "explorer", "vendor", "three.min.js")).read()
    page = page.replace("/*__THREE_GZ__*/", base64.b64encode(gzip.compress(three.encode(), 9, mtime=0)).decode())
    page = page.replace("/*__DATA__*/", json.dumps(info, separators=(",", ":")))
    out = os.path.join(HERE, "case_view.html")
    with open(out, "w") as f:
        f.write(page)
    print(f"case_view.html: {len(pieces)} pieces, {sum(p['nt'] for p in pieces)} triangles, {os.path.getsize(out) // 1024} KB")


main(sys.argv[1])
