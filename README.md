# 우아병원 (wooahospital.wooahouse.com)
건강보험심사평가원 전국 병의원 79,562곳(hosppass/data/hospitals.json, 2026-03 기준) 기반 정적 사이트(약 91,400페이지, 산출물 약 800MB — GitHub Pages 1GB 한도 근접, 행 수/요소 추가 시 용량 주의).
- `python scripts/build_data.py <hosppass/data/hospitals.json>` → `data/hospitals.json.gz`(7.7MB, 커밋) → `python scripts/build_site.py` → `_site/` (끝에 샘플 링크 검증 `verify()` 출력)
- 병원 개별 페이지 FAQ는 용량 때문에 생략. 동·진료과 허브는 상위 100곳만 표시.
- check_site.py는 9만 파일 전수 검사에 1시간 이상 걸려 사용하지 않음(Windows Defender 영향).
