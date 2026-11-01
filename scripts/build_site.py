# -*- coding: utf-8 -*-
"""우아병원 정적 사이트 생성기 → _site/.  사용: python scripts/build_site.py  (data/hospitals.json.gz 필요: scripts/build_data.py)"""
from urllib.parse import quote
import sys, json, gzip, re, shutil, time, collections
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *

SRC = json.loads(gzip.decompress((ROOT / "data" / "hospitals.json.gz").read_bytes()).decode("utf-8"))
H = SRC["items"]; ASOF = "2026년 3월"
# 우아진료비 연결: data/xl_jinryo.json = {"시도|시군구|병원명": "슬러그"} (우아진료비 빌드가 내보낸 xl_slugs.json 복사본)
try:
    XL_JIN = json.load(open(ROOT / "data" / "xl_jinryo.json", encoding="utf-8"))
except Exception:
    XL_JIN = {}
XL_PATHS = {}   # 우아진료비가 역링크할 수 있게 해당 병원 경로를 내보낸다
DAYS = ["월", "화", "수", "목", "금", "토", "일"]

def table(heads, rows, num=()):
    th = "".join('<th%s>%s</th>' % (' class="num"' if i in num else "", h) for i, h in enumerate(heads))
    body = "".join("<tr>%s</tr>" % "".join('<td%s>%s</td>' % (' class="num"' if i in num else "", v) for i, v in enumerate(r)) for r in rows)
    return '<div class="tbl-wrap"><table class="tbl"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (th, body)

def chips(items): return '<div class="chips">%s</div>' % "".join('<a class="chip" href="%s">%s</a>' % (u, esc(t)) for t, u in items)
def sl(s): return re.sub(r"[^0-9A-Za-z가-힣]+", "-", s).strip("-") or "x"
NOTE = "병원 정보는 건강보험심사평가원 공공데이터(%s 기준)를 정리한 참고용이며 진료시간·휴진·전화번호는 바뀔 수 있습니다. 방문 전 병원에 전화로 확인하세요. 응급 상황에서는 119로 신고하세요." % ASOF

# ── 전처리 ──
CLIN = {"의원", "병원", "종합병원", "상급종합"}
DEPT_LIST = ["내과", "소아청소년과", "피부과", "이비인후과", "정형외과", "가정의학과", "외과", "마취통증의학과", "비뇨의학과", "신경외과", "재활의학과", "신경과", "성형외과", "안과", "산부인과", "영상의학과", "정신건강의학과", "응급의학과", "심장혈관흉부외과", "진단검사의학과", "병리과", "직업환경의학과", "예방의학과", "결핵과", "방사선종양학과", "핵의학과"]
TYPE_SHORT = {"상급종합": "상급종합병원"}
used = collections.defaultdict(set)
for i, r in enumerate(H):
    r["i"] = i
    base = sl(r["n"]) + ("-" + sl(r["e"]) if r["e"] else ""); s = base; n = 2
    while s in used[(r["s"], r["g"])]: s = "%s-%d" % (base, n); n += 1
    used[(r["s"], r["g"])].add(s); r["slug"] = s; r["path"] = "/h/%s/%s/%s/" % (r["s"], r["g"], s)
    _k = "%s|%s|%s" % (r["s"], r["g"], r["n"])
    if _k in XL_JIN and _k not in XL_PATHS: XL_PATHS[_k] = r["path"]
    depts = [d for d, _ in r["dp"]]
    r["dset"] = set()
    if r["t"] in ("치과의원", "치과병원"): r["dset"].add("치과")
    elif r["t"] in ("한의원", "한방병원"): r["dset"].add("한의원")
    elif r["t"] in CLIN or (r["t"] == "정신병원"): r["dset"] |= {d for d in depts if d in DEPT_LIST}
    if r["t"] == "정신병원": r["dset"].add("정신건강의학과")
    hh = r["h"]
    r["sun"] = "일" in hh; r["sat"] = "토" in hh; r["late"] = any(v[1] >= "20:00" for v in hh.values()) if hh else False
    r["er"] = bool(r["er"][0] or r["er"][1])
DEPTS = ["치과", "한의원"] + [d for d in DEPT_LIST]
SIDO_ORDER = ["서울", "경기", "인천", "부산", "대구", "광주", "대전", "울산", "세종시", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
SIDO_FULL = {"서울": "서울특별시", "경기": "경기도", "인천": "인천광역시", "부산": "부산광역시", "대구": "대구광역시", "광주": "광주광역시", "대전": "대전광역시", "울산": "울산광역시", "세종시": "세종특별자치시", "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도"}
SIDOS = [s for s in SIDO_ORDER if any(r["s"] == s for r in H[:5000]) or True]
BY_SG = collections.defaultdict(list); BY_SIDO = collections.defaultdict(list); BY_EMD = collections.defaultdict(list); BY_TYPE = collections.defaultdict(list)
BY_DEPT_SG = collections.defaultdict(list); BY_DEPT = collections.defaultdict(list)
OPEN = collections.defaultdict(list); ER_SG = collections.defaultdict(list)
for r in H:
    BY_SG[(r["s"], r["g"])].append(r); BY_SIDO[r["s"]].append(r); BY_TYPE[r["t"]].append(r)
    if r["e"]: BY_EMD[(r["s"], r["g"], r["e"])].append(r)
    for d in r["dset"]: BY_DEPT_SG[(d, r["s"], r["g"])].append(r); BY_DEPT[d].append(r)
    if r["sun"]: OPEN[("일요일", r["s"], r["g"])].append(r)
    if r["late"]: OPEN[("야간", r["s"], r["g"])].append(r)
    if r["sat"]: OPEN[("토요일", r["s"], r["g"])].append(r)
    if r["er"]: ER_SG[(r["s"], r["g"])].append(r)
SIDOS = [s for s in SIDO_ORDER if s in BY_SIDO]
def key(r): return (-r["dr"], -r["bd"], r["n"])
for L in list(BY_SG.values()) + list(BY_EMD.values()) + list(BY_DEPT_SG.values()) + list(BY_TYPE.values()) + list(BY_DEPT.values()) + list(OPEN.values()) + list(ER_SG.values()): L.sort(key=key)

def sgp(s, g): return "/region/%s/%s/" % (s, g)
def nm(r): return esc(r["n"])
def hrow(r):
    return ['<a href="%s">%s</a>' % (r["path"], nm(r)), r["t"], esc(r["e"] or "-"), esc(r["tel"] or "-"), ("%d명" % r["dr"]) if r["dr"] else "-"]
HH = ["병원", "종별", "동", "전화", "의사"]
def kakao(r): return "https://map.kakao.com/link/map/%s,%s,%s" % (re.sub(r"[,#/\\?%]", " ", r["n"]), r["y"], r["x"]) if r["x"] else ""

def hours_summary(r):
    hh = r["h"]
    if not hh: return ""
    wk = [hh[d] for d in "월화수목금" if d in hh]
    parts = []
    if wk:
        s = collections.Counter(tuple(v) for v in wk).most_common(1)[0][0]; parts.append("평일 %s~%s" % tuple(s))
    if "토" in hh: parts.append("토요일 %s~%s" % tuple(hh["토"]))
    if "일" in hh: parts.append("일요일 %s~%s" % tuple(hh["일"]))
    return ", ".join(parts)

# ───────────────────────── 병원 ─────────────────────────
TK = collections.Counter((r["n"], r["g"], r["t"]) for r in H)
TKE = collections.Counter((r["n"], r["g"], r["t"], r["e"]) for r in H)
TSEEN = collections.Counter()
def page_h(r):
    nbs = [x for x in BY_EMD.get((r["s"], r["g"], r["e"]), []) if x is not r and x["t"] == r["t"]][:5] if r["e"] else []
    hs = hours_summary(r); reg = "%s %s" % (SIDO_FULL.get(r["s"], r["s"]), r["g"])
    depts = ", ".join(("%s(전문의 %d)" % (d, c)) if c else d for d, c in r["dp"][:14])
    lead = (f"<p class=\"lead\"><b>{nm(r)}</b>은(는) {esc(reg)}{(' ' + esc(r['e'])) if r['e'] else ''}에 있는 <b>{r['t']}</b>입니다. 주소는 {esc(r['a'])}{(', 전화번호는 <b>' + esc(r['tel']) + '</b>') if r['tel'] else ''}입니다. "
            f"{('의사 ' + str(r['dr']) + '명, ') if r['dr'] else ''}{('진료과목은 ' + esc(depts) + ', ') if r['dp'] else ''}{('개설은 ' + r['d'][:4] + '년, ') if r['d'] else ''}"
            f"{('진료시간은 ' + hs + '입니다.') if hs else '진료시간은 공공데이터에 없어 병원에 확인이 필요합니다.'}</p>")
    rows = [["종별", r["t"]], ["주소", esc(r["a"])]]
    if r["z"]: rows.append(["우편번호", esc(r["z"])])
    if r["tel"]: rows.append(["전화", '<a href="tel:%s">%s</a>' % (re.sub(r"[^0-9]", "", r["tel"]), esc(r["tel"]))])
    if r["u"]: rows.append(["홈페이지", '<a href="%s" rel="nofollow noopener" target="_blank">%s</a>' % (esc(r["u"] if r["u"].startswith("http") else "http://" + r["u"]), esc(r["u"][:50]))])
    if r["d"]: rows.append(["개설", r["d"][:7].replace("-", "년 ") + "월"])
    if r["dr"]: rows.append(["의사 수", "%d명" % r["dr"]])
    if r["dp"]: rows.append(["진료과목", esc(depts)])
    if r["bd"]: rows.append(["병상 수", "%d개" % r["bd"]])
    if r["pk"][0]: rows.append(["주차", "가능%s%s%s" % (" (%d대)" % r["pk"][1] if r["pk"][1] else "", ", 유료" if r["pk"][2] else ", 무료", (" · " + esc(r["pk"][3])) if r["pk"][3] else "")])
    if r["ln"]: rows.append(["위치 안내", esc(r["ln"])])
    if r["er"]: rows.append(["응급실", "주간 운영" if r["er"] and False else "응급실 운영 정보 있음"])
    t1 = table(["항목", "내용"], rows)
    ht = ""
    if r["h"]:
        hr = [[d, "%s ~ %s" % tuple(r["h"][d])] if d in r["h"] else [d, "휴진"] for d in DAYS]
        ex = []
        if r["lw"]: ex.append("평일 점심시간 " + esc(r["lw"]))
        if r["ls"]: ex.append("토요일 점심시간 " + esc(r["ls"]))
        if r["rw"]: ex.append("평일 접수 " + esc(r["rw"]))
        if r["cs"]: ex.append("일요일: " + esc(r["cs"]))
        if r["ch"]: ex.append("공휴일: " + esc(r["ch"]))
        ht = '<h2 class="group-title">🕘 진료시간</h2>' + table(["요일", "진료시간"], hr) + (('<p class="lead">' + " · ".join(ex) + "</p>") if ex else "")
    eq = ('<h2 class="group-title">🔬 보유 장비</h2><p class="lead">%s</p>' % esc(", ".join("%s %d" % (n_, c) if c > 1 else n_ for n_, c in r["eq"]))) if r["eq"] else ""
    tr = ('<h2 class="group-title">🚇 교통</h2><ul class="lead" style="margin-left:20px">%s</ul>' % "".join("<li>%s</li>" % esc(" ".join(x for x in (a, b, c, d) if x)) for a, b, c, d in r["tr"])) if r["tr"] else ""
    nb = ('<h2 class="group-title">📍 같은 동네 다른 %s</h2>' % r["t"] + table(HH, [hrow(x) for x in nbs])) if nbs else ""
    mp = ('<p class="lead"><a href="%s">카카오맵에서 위치 보기</a></p>' % esc(kakao(r))) if kakao(r) else ""
    cl = [(r["g"] + " " + r["t"], "/type/%s/%s/" % (r["t"], r["s"]))] if False else []
    ch = [(r["g"] + " 병원·의원", sgp(r["s"], r["g"]))]
    if r["e"]: ch.append((r["e"] + " 병원·의원", "%s%s/" % (sgp(r["s"], r["g"]), r["e"])))
    for d in sorted(r["dset"])[:3]: ch.append(("%s %s" % (r["g"], d), "/dept/%s/%s/%s/" % (d, r["s"], r["g"])))
    if r["sun"]: ch.append((r["g"] + " 일요일 진료", "/open/일요일/%s/%s/" % (r["s"], r["g"])))
    _k = "%s|%s|%s" % (r["s"], r["g"], r["n"])
    if _k in XL_JIN and XL_PATHS.get(_k) == r["path"]:
        ch.insert(0, ("💰 비급여 가격표(도수치료·MRI·병실료)", "https://wooajinryo.wooahouse.com/hospital/%s/" % quote(XL_JIN[_k])))
    body = f"""
<div class="page-head"><h1>{nm(r)} — {esc(r['g'])} {r['t']} 전화번호·진료시간</h1><p>{esc(reg)}{(' · ' + esc(r['e'])) if r['e'] else ''}</p></div>
{lead}
{ad()}
<h2 class="group-title">📋 기본 정보</h2>
{t1}
{mp}
{ht}
{eq}
{tr}
{nb}
<p class="note">{NOTE}</p>
{chips(ch)}
"""
    faq = [(f"{r['n']} 전화번호는?", r["tel"] or "공공데이터에 전화번호가 없습니다."), (f"{r['n']} 진료시간은?", hs or "공공데이터에 진료시간이 없습니다. 병원에 확인하세요.")]
    tsfx = ""
    if TK[(r["n"], r["g"], r["t"])] > 1:
        tsfx = " (" + (r["e"] or "") + ")" if r["e"] else ""
        if TKE[(r["n"], r["g"], r["t"], r["e"])] > 1:
            TSEEN[(r["n"], r["g"], r["t"], r["e"])] += 1
            if TSEEN[(r["n"], r["g"], r["t"], r["e"])] > 1: tsfx = tsfx + " #%d" % TSEEN[(r["n"], r["g"], r["t"], r["e"])]
    write(r["path"], layout(r["path"], f"{r['n']}{tsfx} — {r['g']} {r['t']} 전화번호·진료시간·위치", f"{r['n']}({reg}{(' ' + r['e']) if r['e'] else ''}) {r['t']}. 전화 {r['tel'] or '-'}, {('진료시간 ' + hs + '. ') if hs else ''}{('의사 %d명, ' % r['dr']) if r['dr'] else ''}주소 {r['a']}.", body, None,
          [("홈", "/"), ("지역별", "/region/"), (r["s"], "/region/%s/" % r["s"]), (r["g"], sgp(r["s"], r["g"]))] + ([(r["e"], "%s%s/" % (sgp(r["s"], r["g"]), r["e"]))] if r["e"] else []) + [(r["n"], r["path"])]), "0.4")

# ───────────────────────── 지역 ─────────────────────────
def tcount(lst): return collections.Counter(r["t"] for r in lst)
def count_line(lst, n=6): return ", ".join("%s %s곳" % (t, "{:,}".format(c)) for t, c in tcount(lst).most_common(n))

def page_emd(s, g, e):
    lst = BY_EMD[(s, g, e)]; path = "%s%s/" % (sgp(s, g), e); reg = "%s %s" % (SIDO_FULL.get(s, s), g)
    top = lst[:100]
    dc = collections.Counter(d for r in lst for d in r["dset"])
    body = f"""
<div class="page-head"><h1>{esc(g)} {esc(e)} 병원·의원 {len(lst):,}곳 — 진료과별 전화번호</h1><p>{esc(reg)} {esc(e)} · {count_line(lst, 4)}</p></div>
<p class="lead"><b>{esc(reg)} {esc(e)}</b>에는 병원·의원·치과·한의원 등 의료기관 {len(lst):,}곳이 있습니다({count_line(lst)}). {('진료과별로는 ' + ', '.join('%s %d곳' % (d, c) for d, c in dc.most_common(5)) + ' 순으로 많습니다. ') if dc else ''}의사 수가 많은 순으로 보여 드립니다. 이름을 누르면 전화번호와 진료시간을 볼 수 있습니다.</p>
{ad()}
{table(HH, [hrow(r) for r in top])}
{('<p class="note">상위 100곳만 표시했습니다. 진료과별 목록에서 더 찾아보세요.</p>') if len(lst) > 100 else ''}
<p class="note">{NOTE}</p>
{chips([(g + " 병원·의원", sgp(s, g))] + [("%s %s" % (g, d), "/dept/%s/%s/%s/" % (d, s, g)) for d, _ in dc.most_common(6)])}
"""
    faq = [(f"{e}에는 병원이 몇 곳 있나요?", f"공공데이터 기준 병원·의원·치과·한의원 등 {len(lst):,}곳입니다."), (f"{e}에서 의사가 가장 많은 곳은?", f"{lst[0]['n']}(의사 {lst[0]['dr']}명)입니다.")]
    write(path, layout(path, f"{g} {e} 병원·의원 {len(lst):,}곳 — 진료과별 전화번호·진료시간", f"{reg} {e} 의료기관 {len(lst):,}곳({count_line(lst, 3)}). 전화번호·진료시간·진료과목.", body, faq, [("홈", "/"), ("지역별", "/region/"), (s, "/region/%s/" % s), (g, sgp(s, g)), (e, path)]), "0.6")

def page_sg(s, g):
    lst = BY_SG[(s, g)]; path = sgp(s, g); reg = "%s %s" % (SIDO_FULL.get(s, s), g)
    emds = collections.Counter(r["e"] for r in lst if r["e"])
    big = [r for r in lst if r["t"] in ("상급종합", "종합병원", "병원", "요양병원", "정신병원", "한방병원", "치과병원")][:30]
    dc = collections.Counter(d for r in lst for d in r["dset"])
    open_links = [("%s 일요일 진료" % g, "/open/일요일/%s/%s/" % (s, g))] if OPEN.get(("일요일", s, g)) else []
    open_links += [("%s 야간진료" % g, "/open/야간/%s/%s/" % (s, g))] if OPEN.get(("야간", s, g)) else []
    open_links += [("%s 응급실" % g, "/emergency/%s/%s/" % (s, g))] if ER_SG.get((s, g)) else []
    body = f"""
<div class="page-head"><h1>{esc(g)} 병원·의원 {len(lst):,}곳 — 진료과별·동네별 전화번호</h1><p>{esc(reg)} · {count_line(lst, 5)}</p></div>
<p class="lead"><b>{esc(reg)}</b>에는 병원·의원·치과·한의원 등 의료기관 {len(lst):,}곳이 있습니다({count_line(lst)}). 진료과를 누르면 {esc(g)}의 해당 진료과 병원 목록을, 동네를 누르면 그 동네의 병원 목록을 볼 수 있습니다.</p>
{ad()}
<h2 class="group-title">🩺 진료과별</h2>
{chips([("%s %d곳" % (d, c), "/dept/%s/%s/%s/" % (d, s, g)) for d, c in sorted(dc.items(), key=lambda x: -x[1])])}
{('<h2 class="group-title">🕘 지금 찾는 진료</h2>' + chips(open_links)) if open_links else ''}
<h2 class="group-title">📍 동네별</h2>
{chips([("%s %d곳" % (e, c), "%s%s/" % (path, e)) for e, c in sorted(emds.items(), key=lambda x: -x[1])])}
{('<h2 class="group-title">🏥 규모 있는 병원</h2>' + table(HH, [hrow(r) for r in big])) if big else ''}
<p class="note">{NOTE}</p>
{chips([(s, "/region/%s/" % s), ("진료과별", "/dept/"), ("일요일·야간진료", "/open/")])}
"""
    faq = [(f"{g}에는 병원이 몇 곳 있나요?", f"공공데이터 기준 병원·의원·치과·한의원 등 {len(lst):,}곳입니다."), (f"{g}에서 가장 많은 진료과는?", (dc.most_common(1)[0][0] + " (" + str(dc.most_common(1)[0][1]) + "곳)") if dc else "정보 없음")]
    write(path, layout(path, f"{g} 병원·의원 {len(lst):,}곳 — 진료과별·동네별 전화번호", f"{reg} 병원·의원 {len(lst):,}곳({count_line(lst, 3)}). 진료과별·동네별 목록과 전화번호.", body, faq, [("홈", "/"), ("지역별", "/region/"), (s, "/region/%s/" % s), (g, path)]), "0.7")
    for e in emds: page_emd(s, g, e)

def page_sido(s):
    lst = BY_SIDO[s]; path = "/region/%s/" % s; sgs = collections.Counter(r["g"] for r in lst)
    body = f"""
<div class="page-head"><h1>{esc(SIDO_FULL.get(s, s))} 병원·의원 {len(lst):,}곳 — 시군구별</h1><p>{count_line(lst, 5)}</p></div>
<p class="lead"><b>{esc(SIDO_FULL.get(s, s))}</b>에는 의료기관 {len(lst):,}곳이 있습니다({count_line(lst)}). 시군구를 눌러 진료과별·동네별 병원 목록을 확인하세요.</p>
{ad()}
{chips([("%s %d곳" % (g, c), sgp(s, g)) for g, c in sorted(sgs.items())])}
<p class="note">{NOTE}</p>
{chips([("지역별", "/region/"), ("진료과별", "/dept/")])}
"""
    faq = [(f"{SIDO_FULL.get(s, s)}에는 병원이 몇 곳 있나요?", f"공공데이터 기준 의료기관 {len(lst):,}곳입니다.")]
    write(path, layout(path, f"{SIDO_FULL.get(s, s)} 병원·의원 {len(lst):,}곳 — 시군구별 목록", f"{SIDO_FULL.get(s, s)} 병원·의원·치과·한의원 {len(lst):,}곳을 시군구별로 정리했습니다.", body, faq, [("홈", "/"), ("지역별", "/region/"), (s, path)]), "0.8")
    for g in sorted(sgs): page_sg(s, g)

def hub_region():
    rows = [['<a href="/region/%s/">%s</a>' % (s, SIDO_FULL.get(s, s)), "{:,}".format(len(BY_SIDO[s])), "{:,}".format(len([r for r in BY_SIDO[s] if r["t"] == "의원"])), "{:,}".format(len([r for r in BY_SIDO[s] if r["t"] == "치과의원"]))] for s in SIDOS]
    body = f"""
<div class="page-head"><h1>지역별 병원·의원 — 전국 {len(H):,}곳 전화번호·진료시간</h1><p>{ASOF} 기준 건강보험심사평가원 공공데이터</p></div>
<p class="lead">전국 병원·의원·치과·한의원·요양병원·보건소 {len(H):,}곳을 시도·시군구·동네별로 정리했습니다. 지역을 선택하면 진료과별 병원 목록과 전화번호, 진료시간을 볼 수 있습니다.</p>
{ad()}
{table(['시도', '전체', '의원', '치과의원'], rows, (1, 2, 3))}
<p class="note">{NOTE}</p>
{chips([("진료과별", "/dept/"), ("일요일·야간진료", "/open/"), ("응급실", "/emergency/"), ("병원 종류", "/type/")])}
"""
    faq = [("전국에 병원·의원은 몇 곳인가요?", f"공공데이터({ASOF} 기준) {len(H):,}곳이 등록되어 있습니다."), ("가까운 병원은 어떻게 찾나요?", "지역을 선택한 뒤 진료과나 동네를 선택하세요.")]
    write("/region/", layout("/region/", f"지역별 병원·의원 — 전국 {len(H):,}곳 전화번호·진료시간", f"전국 병원·의원·치과·한의원 {len(H):,}곳을 시도·시군구·동네별로 정리. 전화번호·진료시간·진료과목.", body, faq, [("홈", "/"), ("지역별", "/region/")], coupang=True), "0.9")

# ───────────────────────── 진료과 ─────────────────────────
def page_dept_sg(d, s, g):
    lst = BY_DEPT_SG[(d, s, g)]; path = "/dept/%s/%s/%s/" % (d, s, g); reg = "%s %s" % (SIDO_FULL.get(s, s), g)
    top = lst[:100]; emds = collections.Counter(r["e"] for r in lst if r["e"])
    nm_ = "치과" if d == "치과" else d
    body = f"""
<div class="page-head"><h1>{esc(g)} {d} {len(lst):,}곳 — 전화번호·진료시간</h1><p>{esc(reg)} · 의사 수 많은 순</p></div>
<p class="lead"><b>{esc(reg)}</b>의 <b>{d}</b> 병원·의원은 {len(lst):,}곳입니다. 의사 수가 많은 순으로 보여 드립니다. 가장 큰 곳은 {esc(lst[0]['n'])}({lst[0]['t']}, 의사 {lst[0]['dr']}명)입니다. 이름을 누르면 전화번호와 진료시간을 볼 수 있습니다.</p>
{ad()}
{table(HH, [hrow(r) for r in top])}
{('<p class="note">상위 100곳만 표시했습니다. 동네별 목록에서 더 찾아보세요.</p>') if len(lst) > 100 else ''}
<p class="note">{NOTE}</p>
{chips([(g + " 전체 병원", sgp(s, g)), ("전국 " + d, "/dept/%s/" % d)] + [("%s %s" % (e, d), "%s%s/" % (sgp(s, g), e)) for e, _ in emds.most_common(5)])}
"""
    faq = [(f"{g} {d}는 몇 곳인가요?", f"공공데이터 기준 {len(lst):,}곳입니다."), (f"{g}에서 {d} 병원 전화번호는?", f"{lst[0]['n']} {lst[0]['tel'] or '-'} 등을 목록에서 확인하세요.")]
    write(path, layout(path, f"{g} {d} {len(lst):,}곳 — 전화번호·진료시간·위치", f"{reg} {d} 병원·의원 {len(lst):,}곳. 전화번호·진료시간·의사 수 순 목록.", body, faq, [("홈", "/"), ("진료과별", "/dept/"), (d, "/dept/%s/" % d), (s, "/dept/%s/%s/" % (d, s)), (g, path)]), "0.6")

def page_dept_sido(d, s):
    lst = [r for r in BY_DEPT[d] if r["s"] == s]; path = "/dept/%s/%s/" % (d, s); sgs = collections.Counter(r["g"] for r in lst)
    body = f"""
<div class="page-head"><h1>{SIDO_FULL.get(s, s)} {d} {len(lst):,}곳 — 시군구별</h1><p>{d} 병원·의원 목록</p></div>
<p class="lead"><b>{SIDO_FULL.get(s, s)}</b>의 {d} 병원·의원은 {len(lst):,}곳입니다. 시군구를 눌러 목록과 전화번호를 확인하세요.</p>
{ad()}
{chips([("%s %d곳" % (g, c), "/dept/%s/%s/%s/" % (d, s, g)) for g, c in sorted(sgs.items(), key=lambda x: -x[1])])}
<p class="note">{NOTE}</p>
{chips([("전국 " + d, "/dept/%s/" % d), ("진료과별", "/dept/")])}
"""
    write(path, layout(path, f"{SIDO_FULL.get(s, s)} {d} {len(lst):,}곳 — 시군구별 병원·의원", f"{SIDO_FULL.get(s, s)} {d} 병원·의원 {len(lst):,}곳을 시군구별로 정리했습니다.", body, [(f"{SIDO_FULL.get(s, s)}에 {d}는 몇 곳 있나요?", f"공공데이터 기준 {len(lst):,}곳입니다.")], [("홈", "/"), ("진료과별", "/dept/"), (d, "/dept/%s/" % d), (s, path)]), "0.6")
    for g in sorted(sgs): page_dept_sg(d, s, g)

XL_DIS_DEPTS = set(['가정의학과', '결핵과', '내과', '마취통증의학과', '방사선종양학과', '병리과', '비뇨의학과', '산부인과', '성형외과', '소아청소년과', '신경과', '신경외과', '심장혈관흉부외과', '안과', '영상의학과', '예방의학과', '외과', '응급의학과', '이비인후과', '재활의학과', '정신건강의학과', '정형외과', '직업환경의학과', '진단검사의학과', '치과', '피부과', '핵의학과'])  # 우아질병 진료과 페이지가 있는 진료과(link_medical.py 로 갱신)
def page_dept(d):
    lst = BY_DEPT[d]; sc = collections.Counter(r["s"] for r in lst); path = "/dept/%s/" % d
    top = lst[:30]
    body = f"""
<div class="page-head"><h1>{d} 전국 {len(lst):,}곳 — 지역별 병원·의원</h1><p>시도별 {d} 목록</p></div>
<p class="lead">전국 <b>{d}</b> 병원·의원은 {len(lst):,}곳입니다. 지역을 선택하면 시군구별 목록과 전화번호, 진료시간을 볼 수 있습니다. 의사 수가 많은 곳은 {esc(top[0]['n'])}({esc(top[0]['g'])}) 등입니다.</p>
{ad()}
{chips([("%s %d곳" % (SIDO_FULL.get(s, s), c), "/dept/%s/%s/" % (d, s)) for s, c in sorted(sc.items(), key=lambda x: SIDO_ORDER.index(x[0]) if x[0] in SIDO_ORDER else 99)])}
<h2 class="group-title">🏆 의사 수가 많은 {d} TOP 30</h2>
{table(['병원', '종별', '지역', '전화', '의사'], [['<a href="%s">%s</a>' % (r["path"], nm(r)), r["t"], esc(r["s"] + " " + r["g"]), esc(r["tel"] or "-"), "%d명" % r["dr"]] for r in top])}
<p class="note">{NOTE}</p>
{chips([("진료과별", "/dept/"), ("지역별", "/region/")] + ([("📊 %s 다빈도 질병·환자 통계" % d, "https://wooadisease.wooahouse.com/dept/%s/" % quote(d))] if d in XL_DIS_DEPTS else []))}
"""
    faq = [(f"전국에 {d}는 몇 곳인가요?", f"공공데이터 기준 {len(lst):,}곳입니다."), (f"{d}는 어떤 진료를 하나요?", "각 병원의 진료과목은 병원 페이지에서 확인할 수 있습니다.")]
    write(path, layout(path, f"{d} 전국 {len(lst):,}곳 — 지역별 병원·의원 전화번호", f"전국 {d} 병원·의원 {len(lst):,}곳을 지역별로 정리. 전화번호·진료시간·의사 수.", body, faq, [("홈", "/"), ("진료과별", "/dept/"), (d, path)], coupang=True), "0.8")
    for s in sorted(sc): page_dept_sido(d, s)

def hub_dept():
    rows = [['<a href="/dept/%s/">%s</a>' % (d, d), "{:,}".format(len(BY_DEPT[d]))] for d in DEPTS if BY_DEPT.get(d)]
    body = f"""
<div class="page-head"><h1>진료과별 병원 — 내과·피부과·소아과·치과·한의원 전국 목록</h1><p>진료과목별 병원·의원</p></div>
<p class="lead">진료과목별로 전국 병원·의원을 정리했습니다. 진료과를 누르면 시도·시군구별 목록과 전화번호, 진료시간을 볼 수 있습니다. 치과와 한의원은 치과의원·치과병원, 한의원·한방병원을 묶었습니다.</p>
{ad()}
{table(['진료과', '병원·의원 수'], rows, (1,))}
<p class="note">{NOTE}</p>
{chips([("지역별", "/region/"), ("일요일·야간진료", "/open/")])}
"""
    write("/dept/", layout("/dept/", "진료과별 병원 — 내과·피부과·소아청소년과·치과·한의원 전국 목록", "진료과목별 전국 병원·의원 목록. 내과·피부과·소아청소년과·정형외과·치과·한의원 등 지역별 전화번호.", body, [("진료과는 어떻게 구분하나요?", "건강보험심사평가원에 등록된 진료과목을 기준으로 합니다.")], [("홈", "/"), ("진료과별", "/dept/")], coupang=True), "0.9")

# ───────────────────────── 종별 ─────────────────────────
TYPE_ORDER = ["상급종합", "종합병원", "병원", "요양병원", "정신병원", "한방병원", "치과병원", "보건소", "보건의료원", "보건지소", "보건진료소", "조산원"]
def page_type_sido(t, s):
    lst = [r for r in BY_TYPE[t] if r["s"] == s]; path = "/type/%s/%s/" % (t, s)
    if not lst: return
    ts = TYPE_SHORT.get(t, t)
    body = f"""
<div class="page-head"><h1>{SIDO_FULL.get(s, s)} {ts} {len(lst):,}곳 — 전화번호·의사 수</h1><p>의사 수·병상 수 많은 순</p></div>
<p class="lead"><b>{SIDO_FULL.get(s, s)}</b>의 {ts}은(는) {len(lst):,}곳입니다. 의사 수가 많은 순으로 보여 드립니다. 이름을 누르면 전화번호와 진료과목을 볼 수 있습니다.</p>
{ad()}
{table(['병원', '종별', '지역', '전화', '의사', '병상'], [['<a href="%s">%s</a>' % (r["path"], nm(r)), r["t"], esc(r["g"]), esc(r["tel"] or "-"), "%d명" % r["dr"] if r["dr"] else "-", "%d개" % r["bd"] if r["bd"] else "-"] for r in lst[:300]], (4, 5))}
{('<p class="note">상위 300곳만 표시했습니다. 지역별 목록에서 전체를 볼 수 있습니다.</p>') if len(lst) > 300 else ''}
<p class="note">{NOTE}</p>
{chips([("전국 " + ts, "/type/%s/" % t), ("병원 종류", "/type/")])}
"""
    write(path, layout(path, f"{SIDO_FULL.get(s, s)} {ts} {len(lst):,}곳 — 전화번호·의사 수·병상", f"{SIDO_FULL.get(s, s)} {ts} {len(lst):,}곳 목록. 의사 수·병상 수 순 전화번호.", body, [(f"{SIDO_FULL.get(s, s)}에 {ts}은(는) 몇 곳인가요?", f"공공데이터 기준 {len(lst):,}곳입니다.")], [("홈", "/"), ("병원 종류", "/type/"), (ts, "/type/%s/" % t), (s, path)]), "0.5")

def page_type(t):
    lst = BY_TYPE[t]; path = "/type/%s/" % t; sc = collections.Counter(r["s"] for r in lst); ts = TYPE_SHORT.get(t, t)
    body = f"""
<div class="page-head"><h1>{ts} 전국 {len(lst):,}곳 — 지역별 목록</h1><p>시도별 {ts}</p></div>
<p class="lead">전국 <b>{ts}</b>은(는) {len(lst):,}곳입니다. 시도를 눌러 목록과 전화번호를 확인하세요.</p>
{ad()}
{chips([("%s %d곳" % (SIDO_FULL.get(s, s), c), "/type/%s/%s/" % (t, s)) for s, c in sorted(sc.items(), key=lambda x: SIDO_ORDER.index(x[0]) if x[0] in SIDO_ORDER else 99)])}
<p class="note">{NOTE}</p>
{chips([("병원 종류", "/type/"), ("지역별", "/region/")])}
"""
    write(path, layout(path, f"{ts} 전국 {len(lst):,}곳 — 지역별 목록·전화번호", f"전국 {ts} {len(lst):,}곳을 시도별로 정리. 전화번호·의사 수·병상.", body, [(f"전국에 {ts}은(는) 몇 곳인가요?", f"공공데이터 기준 {len(lst):,}곳입니다.")], [("홈", "/"), ("병원 종류", "/type/"), (ts, path)]), "0.7")
    for s in sc: page_type_sido(t, s)

def hub_type():
    rows = [['<a href="/type/%s/">%s</a>' % (t, TYPE_SHORT.get(t, t)), "{:,}".format(len(BY_TYPE[t]))] for t in TYPE_ORDER if BY_TYPE.get(t)]
    body = f"""
<div class="page-head"><h1>병원 종류별 — 상급종합·종합병원·요양병원·보건소</h1><p>의료기관 종별 목록</p></div>
<p class="lead">의료기관을 종별로 나눠 정리했습니다. 의원·치과의원·한의원은 <a href="/dept/">진료과별</a>에서 찾는 것이 편리합니다.</p>
{ad()}
{table(['종별', '곳 수'], rows, (1,))}
<p class="note">{NOTE}</p>
{chips([("지역별", "/region/"), ("진료과별", "/dept/")])}
"""
    write("/type/", layout("/type/", "병원 종류별 — 상급종합병원·종합병원·요양병원·보건소 전국 목록", "상급종합병원, 종합병원, 병원, 요양병원, 정신병원, 보건소 등 종별 전국 목록.", body, [("상급종합병원이란?", "중증 질환 치료를 전문으로 하는 대형 종합병원으로 보건복지부가 지정합니다.")], [("홈", "/"), ("병원 종류", "/type/")], coupang=True), "0.8")

# ───────────────────────── 일요일·야간·토요일, 응급실 ─────────────────────────
OPEN_DESC = {"일요일": "일요일에도 진료하는", "야간": "저녁 8시 이후까지 진료하는(야간진료)", "토요일": "토요일에도 진료하는"}
def page_open_sg(k, s, g):
    lst = OPEN[(k, s, g)]; path = "/open/%s/%s/%s/" % (k, s, g)
    def timecol(r):
        hh = r["h"]; d = "일" if k == "일요일" else ("토" if k == "토요일" else None)
        if d and d in hh: return "%s~%s" % tuple(hh[d])
        return "~%s" % max(v[1] for v in hh.values())
    body = f"""
<div class="page-head"><h1>{esc(g)} {k} 진료 병원 {len(lst):,}곳 — 전화번호·진료시간</h1><p>{OPEN_DESC[k]} 병원·의원</p></div>
<p class="lead"><b>{esc(SIDO_FULL.get(s, s))} {esc(g)}</b>에서 {OPEN_DESC[k]} 병원·의원은 공공데이터에 {len(lst):,}곳이 등록되어 있습니다. 진료시간 정보를 공개한 병원만 포함되며 실제 진료 여부는 방문 전 전화로 확인하세요. 의사 수가 많은 순입니다.</p>
{ad()}
{table(['병원', '종별', '동', '전화', k + ' 진료'], [['<a href="%s">%s</a>' % (r["path"], nm(r)), r["t"], esc(r["e"] or "-"), esc(r["tel"] or "-"), timecol(r)] for r in lst[:200]])}
<p class="note">{NOTE} 공휴일 진료와 접수 마감 시간은 병원마다 다릅니다.</p>
{chips([(g + " 전체 병원", sgp(s, g)), ("%s 응급실" % g, "/emergency/%s/%s/" % (s, g)) if ER_SG.get((s, g)) else ("응급실", "/emergency/"), ("일요일·야간진료", "/open/")])}
"""
    faq = [(f"{g}에서 {k}에 진료하는 병원은?", f"공공데이터 기준 {len(lst):,}곳이며 {', '.join(r['n'] for r in lst[:3])} 등이 있습니다."), ("정확한 진료시간은 어디서 확인하나요?", "병원에 전화로 확인하세요. 공공데이터의 진료시간은 병원이 신고한 값입니다.")]
    write(path, layout(path, f"{g} {k} 진료 병원 {len(lst):,}곳 — 전화번호·진료시간", f"{SIDO_FULL.get(s, s)} {g}에서 {OPEN_DESC[k]} 병원·의원 {len(lst):,}곳. 전화번호와 진료시간.", body, faq, [("홈", "/"), ("일요일·야간", "/open/"), (k, "/open/%s/" % k), (s, "/open/%s/%s/" % (k, s)), (g, path)]), "0.6")

def page_open_sido(k, s):
    gs = collections.Counter(g for (kk, ss, g) in OPEN if kk == k and ss == s for _ in OPEN[(kk, ss, g)])
    path = "/open/%s/%s/" % (k, s)
    body = f"""
<div class="page-head"><h1>{SIDO_FULL.get(s, s)} {k} 진료 병원 — 시군구별</h1><p>{OPEN_DESC[k]} 병원·의원</p></div>
<p class="lead"><b>{SIDO_FULL.get(s, s)}</b>에서 {OPEN_DESC[k]} 병원·의원이 있는 시군구입니다. 시군구를 누르면 목록과 전화번호를 볼 수 있습니다.</p>
{ad()}
{chips([("%s %d곳" % (g, c), "/open/%s/%s/%s/" % (k, s, g)) for g, c in sorted(gs.items(), key=lambda x: -x[1])])}
<p class="note">{NOTE}</p>
{chips([("일요일·야간진료", "/open/"), ("지역별", "/region/")])}
"""
    write(path, layout(path, f"{SIDO_FULL.get(s, s)} {k} 진료 병원 — 시군구별 목록", f"{SIDO_FULL.get(s, s)}에서 {OPEN_DESC[k]} 병원·의원이 있는 시군구 목록.", body, [(f"{SIDO_FULL.get(s, s)}에서 {k}에 진료하는 병원은?", "시군구를 선택하면 목록이 나옵니다.")], [("홈", "/"), ("일요일·야간", "/open/"), (k, "/open/%s/" % k), (s, path)]), "0.5")
    for g in sorted(gs): page_open_sg(k, s, g)

def page_open_kind(k):
    tot = sum(len(v) for (kk, s, g), v in OPEN.items() if kk == k); sc = collections.Counter()
    for (kk, s, g), v in OPEN.items():
        if kk == k: sc[s] += len(v)
    path = "/open/%s/" % k
    body = f"""
<div class="page-head"><h1>{k} 진료 병원 전국 {tot:,}곳 — 지역별</h1><p>{OPEN_DESC[k]} 병원·의원</p></div>
<p class="lead">{OPEN_DESC[k]} 병원·의원을 지역별로 정리했습니다. 진료시간을 공개한 병원 {tot:,}곳이 등록되어 있으며 지역을 눌러 목록을 확인하세요. 실제 진료 여부는 방문 전 전화로 확인하세요.</p>
{ad()}
{chips([("%s %d곳" % (SIDO_FULL.get(s, s), c), "/open/%s/%s/" % (k, s)) for s, c in sorted(sc.items(), key=lambda x: SIDO_ORDER.index(x[0]) if x[0] in SIDO_ORDER else 99)])}
<p class="note">{NOTE}</p>
"""
    write(path, layout(path, f"{k} 진료 병원 전국 {tot:,}곳 — 지역별 목록", f"{OPEN_DESC[k]} 병원·의원 전국 {tot:,}곳을 지역별로 정리했습니다.", body, [(f"{k}에 진료하는 병원은 어떻게 찾나요?", "지역을 선택하면 해당 지역의 목록이 나옵니다.")], [("홈", "/"), ("일요일·야간", "/open/"), (k, path)], coupang=True), "0.8")
    for s in sc: page_open_sido(k, s)

def hub_open():
    body = f"""
<div class="page-head"><h1>일요일·야간·토요일 진료 병원 찾기</h1><p>주말·저녁에 진료하는 병원·의원</p></div>
<p class="lead">평일 낮에 병원에 가기 어려울 때 주말과 저녁에 진료하는 병원을 찾을 수 있습니다. 진료시간을 공개한 병원만 포함되며 방문 전 전화 확인이 필요합니다. 응급 상황은 <a href="/emergency/">응급실</a>을 이용하거나 119로 신고하세요.</p>
{ad()}
{chips([("일요일 진료", "/open/일요일/"), ("야간진료(20시 이후)", "/open/야간/"), ("토요일 진료", "/open/토요일/"), ("응급실", "/emergency/")])}
<p class="note">{NOTE}</p>
"""
    write("/open/", layout("/open/", "일요일·야간·토요일 진료 병원 — 지역별 찾기", "일요일에 진료하는 병원, 저녁 8시 이후 야간진료 병원, 토요일 진료 병원을 지역별로 찾아보세요.", body, [("일요일에 문 여는 병원은?", "지역을 선택하면 일요일 진료 병원 목록이 나옵니다.")], [("홈", "/"), ("일요일·야간", "/open/")], coupang=True), "0.9")

def page_er_sg(s, g):
    lst = ER_SG[(s, g)]; path = "/emergency/%s/%s/" % (s, g)
    body = f"""
<div class="page-head"><h1>{esc(g)} 응급실 {len(lst):,}곳 — 주간·야간 운영 병원</h1><p>{esc(SIDO_FULL.get(s, s))} {esc(g)}</p></div>
<p class="lead"><b>{esc(SIDO_FULL.get(s, s))} {esc(g)}</b>에서 응급실 운영 정보가 등록된 병원은 {len(lst):,}곳입니다. 응급 상황에서는 먼저 119에 신고하고 이송 병원은 119 구급대의 안내를 따르세요.</p>
{ad()}
{table(HH, [hrow(r) for r in lst])}
<p class="note">{NOTE}</p>
{chips([(g + " 전체 병원", sgp(s, g)), ("119 신고 요령", "https://wooasafe.wooahouse.com/guide/119/"), ("응급실", "/emergency/")])}
"""
    write(path, layout(path, f"{g} 응급실 {len(lst):,}곳 — 응급 진료 병원 전화번호", f"{SIDO_FULL.get(s, s)} {g} 응급실 운영 병원 {len(lst):,}곳의 전화번호. 응급 시 119 신고 안내.", body, [(f"{g}에서 응급실이 있는 병원은?", ", ".join(r["n"] for r in lst[:3]) + " 등입니다.")], [("홈", "/"), ("응급실", "/emergency/"), (s, "/emergency/%s/" % s), (g, path)]), "0.6")

def page_er_sido(s):
    gs = sorted({g for (ss, g) in ER_SG if ss == s}); path = "/emergency/%s/" % s
    if not gs: return
    body = f"""
<div class="page-head"><h1>{SIDO_FULL.get(s, s)} 응급실 — 시군구별</h1><p>응급실 운영 병원이 있는 지역</p></div>
<p class="lead"><b>{SIDO_FULL.get(s, s)}</b>에서 응급실 운영 병원이 있는 시군구입니다. 응급 상황에서는 먼저 119에 신고하세요.</p>
{ad()}
{chips([("%s %d곳" % (g, len(ER_SG[(s, g)])), "/emergency/%s/%s/" % (s, g)) for g in gs])}
<p class="note">{NOTE}</p>
"""
    write(path, layout(path, f"{SIDO_FULL.get(s, s)} 응급실 병원 — 시군구별 목록", f"{SIDO_FULL.get(s, s)}에서 응급실을 운영하는 병원을 시군구별로 정리했습니다.", body, [("응급실은 24시간 운영하나요?", "병원별로 다르며 주간·야간 운영 여부가 공공데이터에 표시됩니다. 119 안내를 따르세요.")], [("홈", "/"), ("응급실", "/emergency/"), (s, path)]), "0.5")
    for g in gs: page_er_sg(s, g)

def hub_er():
    sc = collections.Counter(s for (s, g), v in ER_SG.items() for _ in v)
    body = f"""
<div class="page-head"><h1>응급실 병원 찾기 — 지역별 응급실 {sum(sc.values()):,}곳</h1><p>주간·야간 응급실 운영 병원</p></div>
<p class="lead">응급실 운영 정보가 등록된 병원 {sum(sc.values()):,}곳을 지역별로 정리했습니다. 응급 상황에서는 먼저 <b>119</b>에 신고하고 이송 병원은 구급대의 안내를 따르세요.</p>
{ad()}
{chips([("%s %d곳" % (SIDO_FULL.get(s, s), c), "/emergency/%s/" % s) for s, c in sorted(sc.items(), key=lambda x: SIDO_ORDER.index(x[0]) if x[0] in SIDO_ORDER else 99)])}
<p class="note">{NOTE}</p>
{chips([("119 신고 요령", "https://wooasafe.wooahouse.com/guide/119/"), ("일요일·야간진료", "/open/")])}
"""
    write("/emergency/", layout("/emergency/", f"응급실 병원 찾기 — 지역별 응급실 {sum(sc.values()):,}곳", f"응급실 운영 병원 {sum(sc.values()):,}곳을 지역별로 정리. 응급 시 119 신고 안내.", body, [("응급실에 가기 전에 해야 할 것은?", "먼저 119에 신고해 안내를 받으세요.")], [("홈", "/"), ("응급실", "/emergency/")], coupang=True), "0.8")
    for s in sc: page_er_sido(s)

def page_home():
    big = [r for r in H if r["t"] == "상급종합"][:12]
    body = f"""
<div class="hero"><h1>🏥 전국 병원·의원 {len(H):,}곳 — 전화번호·진료시간</h1><p>지역·진료과별로 가까운 병원을 찾고 진료시간을 확인하세요.</p></div>
{ad()}
<div class="card-grid">
<a class="card" href="/region/"><b>📍 지역별</b><span>시도·시군구·동네</span></a>
<a class="card" href="/dept/"><b>🩺 진료과별</b><span>내과·피부과·소아과·치과·한의원</span></a>
<a class="card" href="/open/"><b>🕘 일요일·야간 진료</b><span>주말·저녁에 여는 병원</span></a>
<a class="card" href="/emergency/"><b>🚑 응급실</b><span>지역별 응급실 병원</span></a>
<a class="card" href="/type/"><b>🏨 병원 종류</b><span>상급종합·종합·요양·보건소</span></a>
</div>
<h2 class="group-title">🏆 상급종합병원</h2>
{chips([(r["n"], r["path"]) for r in big])}
<p class="lead">우아병원은 건강보험심사평가원 공공데이터({ASOF} 기준)로 전국 병원·의원·치과·한의원·요양병원·보건소 {len(H):,}곳의 전화번호, 진료과목, 의사 수, 진료시간(공개한 곳), 주차·교통 정보를 정리한 사이트입니다. 진료시간과 휴진은 바뀔 수 있으니 방문 전 전화로 확인하세요. 자세한 기준은 <a href="/about/">데이터 설명</a>을 참고하세요. 약국·요양병원·산후조리원·치매안심센터 등 의료·복지 시설 목록은 <a href="https://hosppass.wooahouse.com">병원패스</a>에서 볼 수 있습니다.</p>
"""
    faq = [("병원 정보는 어디서 가져오나요?", f"건강보험심사평가원이 공개한 전국 병의원 현황({ASOF} 기준) 공공데이터를 사용합니다."), ("진료시간이 없는 병원이 많은 이유는?", "진료시간은 병원이 심평원에 신고한 경우에만 공공데이터에 있습니다. 없는 병원은 직접 전화로 확인하세요.")]
    write("/", layout("/", f"우아병원 — 전국 병원·의원 {len(H):,}곳 전화번호·진료시간·진료과목", f"전국 병원·의원·치과·한의원 {len(H):,}곳의 전화번호·진료시간·의사 수를 지역·진료과별로 확인하세요. 일요일·야간진료와 응급실 안내.", body, faq), "1.0")

def page_about():
    body = f"""
<div class="page-head"><h1>데이터 설명</h1><p>정보의 출처와 한계</p></div>
<h2 class="group-title">📚 출처</h2><p class="lead">건강보험심사평가원 ‘전국 병의원 및 약국 현황’({ASOF} 기준)과 병원정보서비스·의료기관별상세정보서비스를 사용했습니다. 병원 {len(H):,}곳의 종별, 주소, 전화, 개설일, 의사 수, 진료과목(전문의 수), 병상, 보유 장비, 진료시간·점심시간·휴진, 주차, 교통, 응급실 정보를 반영했습니다.</p>
<h2 class="group-title">⚠️ 한계</h2><p class="lead">{NOTE} 진료시간은 병원이 신고한 경우에만 있으며 {len([r for r in H if r['h']]):,}곳({len([r for r in H if r['h']]) * 100 // len(H)}%)에 해당합니다. 일요일·야간·토요일 진료 목록은 진료시간이 있는 병원만 포함해 실제보다 적을 수 있습니다. 진료과별 목록은 의원·병원·종합병원·상급종합(치과·한의원은 종별 기준)을 대상으로 하며 이 사이트는 의료 상담이나 병원 추천·평가를 제공하지 않습니다.</p>
<h2 class="group-title">📬 문의·정정</h2><p class="lead">오류 제보는 <a href="mailto:ingmaster83@gmail.com">ingmaster83@gmail.com</a> 으로 보내 주세요.</p>
"""
    write("/about/", layout("/about/", "데이터 설명 — 출처와 한계", "우아병원 데이터 출처(건강보험심사평가원)와 진료시간 정보의 한계를 공개합니다.", body, None, [("홈", "/"), ("데이터 설명", "/about/")]), "0.5")

def page_privacy():
    body = """
<div class="page-head"><h1>개인정보처리방침</h1></div>
<p class="lead">우아병원(wooahospital.wooahouse.com, 이하 “서비스”)은 회원가입·로그인을 요구하지 않으며 이용자의 개인정보를 직접 수집하지 않습니다.</p>
<h3>자동 수집 정보</h3><p class="lead">서비스 개선을 위해 Google Analytics로 방문자 수·페이지뷰 등 익명 통계를 수집하며, Google AdSense와 쿠팡 파트너스는 맞춤 광고를 위해 쿠키를 사용할 수 있습니다. 쿠키는 브라우저 설정에서 비활성화할 수 있습니다. (<a href="https://policies.google.com/privacy">Google 개인정보처리방침</a>, <a href="https://policies.google.com/technologies/ads">Google 광고 정책</a>)</p>
<h3>쿠팡 파트너스</h3><p class="lead">일부 페이지에는 쿠팡 파트너스 활동의 일환으로 광고가 포함되어 있으며 이에 따른 수수료를 제공받을 수 있습니다.</p>
<h3>문의</h3><p class="lead"><a href="mailto:ingmaster83@gmail.com">ingmaster83@gmail.com</a></p>
<p class="note">최종 수정일: 2026년 10월 24일</p>
"""
    write("/privacy/", layout("/privacy/", "개인정보처리방침", "우아병원 개인정보처리방침", body, None, [("홈", "/"), ("개인정보처리방침", "/privacy/")]), sitemap=False)

def make_og():
    f = ROOT / "assets" / "og-image.png"
    if f.exists(): return
    try: from PIL import Image, ImageDraw, ImageFont
    except Exception: return
    im = Image.new("RGB", (1200, 630), (5, 150, 105)); dr = ImageDraw.Draw(im)
    def font(sz):
        for n in ("malgunbd.ttf", "malgun.ttf", "NanumGothicBold.ttf"):
            try: return ImageFont.truetype(n, sz)
            except Exception: pass
        return ImageFont.load_default()
    dr.rounded_rectangle((90, 90, 1110, 540), 40, fill=(255, 255, 255))
    dr.text((150, 150), "우아병원", font=font(110), fill=(6, 95, 70))
    dr.text((150, 300), "전국 병원·의원 전화번호", font=font(54), fill=(31, 41, 55))
    dr.text((150, 380), "진료시간 · 진료과목 · 응급실", font=font(54), fill=(31, 41, 55))
    dr.text((150, 470), "wooahospital.wooahouse.com", font=font(34), fill=(107, 114, 128))
    im.save(f)

def write_sitemaps():
    today = time.strftime("%Y-%m-%d"); per = 45000
    chunks = [WRITTEN[i:i + per] for i in range(0, len(WRITTEN), per)]
    for n, ch in enumerate(chunks, 1):
        urls = "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (BASE, q(p), today, pr) for p, pr in ch)
        (OUT / ("sitemap-%d.xml" % n)).write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % urls, encoding="utf-8")
    idx = "".join("<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>" % (BASE, n, today) for n in range(1, len(chunks) + 1))
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</sitemapindex>\n' % idx, encoding="utf-8")

def verify():
    import random, urllib.parse
    paths = {p for p, _ in WRITTEN} | {"/privacy/", "/404.html"}
    random.seed(7)
    hubs = [p for p, _ in WRITTEN if not p.startswith("/h/")]
    hos = [p for p, _ in WRITTEN if p.startswith("/h/")]
    smp = hubs + random.sample(hos, 3000)
    bad = []; titles = collections.Counter()
    for p in smp:
        t = (OUT / p.strip("/") / "index.html" if p != "/" else OUT / "index.html").read_text(encoding="utf-8")
        for h in re.findall(r'href="(/[^"#?]*)"', t):
            h = urllib.parse.unquote(h)
            if h.startswith("/assets/") or h in paths or h in ("/sitemap.xml",): continue
            bad.append((p, h))
    print("sample pages", len(smp), "broken", len(bad), bad[:5])

def main():
    t0 = time.time(); make_og()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets", dirs_exist_ok=True)
    for nf in ROOT.glob("naver*.html"): shutil.copy(nf, OUT / nf.name)
    for i, r in enumerate(H):
        page_h(r)
        if i % 20000 == 0: print(" hospital", i, round(time.time() - t0), "s", flush=True)
    for s in SIDOS: page_sido(s)
    hub_region()
    for d in DEPTS:
        if BY_DEPT.get(d): page_dept(d)
    hub_dept()
    for t in TYPE_ORDER:
        if BY_TYPE.get(t): page_type(t)
    hub_type()
    for k in ("일요일", "야간", "토요일"): page_open_kind(k)
    hub_open(); hub_er(); page_home(); page_about(); page_privacy()
    write_sitemaps()
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE, encoding="utf-8")
    (OUT / "CNAME").write_text("wooahospital.wooahouse.com\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    nf = layout("/404.html", "페이지를 찾을 수 없습니다", "요청한 페이지를 찾을 수 없습니다.", '<div class="page-head"><h1>페이지를 찾을 수 없습니다</h1></div><div class="chips"><a class="chip" href="/">홈</a><a class="chip" href="/region/">지역별 병원</a></div>', None, None, noindex=True)
    (OUT / "404.html").write_text(nf, encoding="utf-8")
    json.dump(XL_PATHS, open(ROOT / "data" / "xl_paths.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("pages", len(WRITTEN), "elapsed", round(time.time() - t0), "s")
    verify()

if __name__ == "__main__":
    main()
