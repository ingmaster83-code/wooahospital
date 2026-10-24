# -*- coding: utf-8 -*-
"""hosppass/data/hospitals.json(심평원 병의원 79,562곳) → data/hospitals.json.gz (필요 필드만 압축). 사용: python scripts/build_data.py <hospitals.json 경로>"""
import sys, json, gzip, pathlib, re
sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parent.parent
src = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")); items = src["items"]
out = []
for r in items:
    beds = r.get("beds") or {}
    h = r.get("hours") or {}
    out.append(dict(
        n=r["name"].strip(), t=r["cl_nm"], s=r["sido_nm"], g=r["sggu_nm"], e=(r.get("emd_nm") or "").strip(), z=r.get("zipcode") or "", a=r["addr"].strip(), tel=r.get("tel") or "", u=(r.get("url") or "").strip(),
        d=(r.get("estb_dd") or "")[:7], dr=r.get("dr_cnt") or 0, x=r.get("x"), y=r.get("y"), bd=sum(v for v in beds.values() if isinstance(v, int)),
        dp=[(d["name"], d.get("specialist_cnt") or 0) for d in (r.get("departments") or [])],
        eq=[(q["name"], q.get("count") or 1) for q in (r.get("equipment") or [])][:12],
        tr=[(q.get("type", ""), q.get("line", ""), q.get("stop", ""), q.get("distance", "")) for q in (r.get("transit") or [])][:4],
        h={k: [v["start"], v["end"]] for k, v in h.items()},
        lw=(r.get("lunch_weekday") or "").strip(), ls=(r.get("lunch_sat") or "").strip(), cs=(r.get("closed_sun") or "").strip(), ch=(r.get("closed_holiday") or "").strip(),
        rw=(r.get("reception_weekday") or "").strip(), rs=(r.get("reception_sat") or "").strip(),
        pk=[1 if r.get("parking_available") else 0, r.get("parking_count") or 0, 1 if r.get("parking_fee") else 0, (r.get("parking_note") or "").strip()],
        er=[1 if r.get("er_day") else 0, 1 if r.get("er_night") else 0, (r.get("er_day_tel") or [])[:1], (r.get("er_night_tel") or [])[:1]],
        ln=(r.get("location_note") or "").strip()))
(ROOT / "data").mkdir(exist_ok=True)
raw = json.dumps(dict(asof=src.get("updated_at", ""), source=src.get("source", ""), items=out), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
(ROOT / "data" / "hospitals.json.gz").write_bytes(gzip.compress(raw, 9))
print(len(out), "raw", len(raw) // 1024, "KB gz", (ROOT / "data" / "hospitals.json.gz").stat().st_size // 1024, "KB")
