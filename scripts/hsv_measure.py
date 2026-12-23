# -*- coding: utf-8 -*-
"""HSV / brightness measurement for render-vs-reference acceptance.

Pure Python + Pillow, no Blender needed. For each image it reports:
  hue_mean_deg   saturation-weighted circular mean hue (0-360)
  sat_mean       mean saturation 0-1
  val_mean       mean value (brightness) 0-1
  val_p95        95th-percentile brightness (highlight headroom)
  warm_frac      fraction of pixels with hue in the warm band (10-55 deg)
                 and saturation > 0.15

With two images it also prints deltas and a PASS/WARN verdict against
the thresholds used in the skill (hue drift <= 12 deg, saturation drift
<= 0.08, brightness drift <= 0.08). These are acceptance guides, not a
substitute for looking at the render.

Usage:
  python3 hsv_measure.py render.png
  python3 hsv_measure.py reference.png render.png [--json]
"""
import argparse
import colorsys
import json
import math
import sys


def measure(path):
    from PIL import Image
    img = Image.open(path).convert("RGB")
    img.thumbnail((320, 320))
    px = list(img.getdata())
    n = len(px)
    sx = sy = 0.0
    sat_sum = val_sum = 0.0
    warm = 0
    vals = []
    for r, g, b in px:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        ang = 2 * math.pi * h
        sx += s * math.cos(ang)
        sy += s * math.sin(ang)
        sat_sum += s
        val_sum += v
        vals.append(v)
        if 10 <= h * 360 <= 55 and s > 0.15:
            warm += 1
    vals.sort()
    hue = math.degrees(math.atan2(sy, sx)) % 360
    return {
        "file": path,
        "hue_mean_deg": round(hue, 1),
        "sat_mean": round(sat_sum / n, 3),
        "val_mean": round(val_sum / n, 3),
        "val_p95": round(vals[min(n - 1, int(0.95 * n))], 3),
        "warm_frac": round(warm / n, 3),
    }


def compare(ref, got):
    dh = abs(ref["hue_mean_deg"] - got["hue_mean_deg"])
    dh = min(dh, 360 - dh)
    ds = abs(ref["sat_mean"] - got["sat_mean"])
    dv = abs(ref["val_mean"] - got["val_mean"])
    checks = {
        "hue_drift_deg": (round(dh, 1), dh <= 12),
        "sat_drift": (round(ds, 3), ds <= 0.08),
        "val_drift": (round(dv, 3), dv <= 0.08),
    }
    return checks, all(ok for _, ok in checks.values())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("images", nargs="+", help="one image, or reference + render")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args(argv)
    results = [measure(p) for p in a.images[:2]]
    out = {"images": results}
    if len(results) == 2:
        checks, ok = compare(results[0], results[1])
        out["drift"] = {k: v[0] for k, v in checks.items()}
        out["verdict"] = "PASS" if ok else "WARN"
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"{r['file']}: hue={r['hue_mean_deg']}deg sat={r['sat_mean']} "
                  f"val={r['val_mean']} val_p95={r['val_p95']} warm={r['warm_frac']}")
        if len(results) == 2:
            d = out["drift"]
            print(f"drift: hue={d['hue_drift_deg']}deg sat={d['sat_drift']} "
                  f"val={d['val_drift']} -> {out['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
