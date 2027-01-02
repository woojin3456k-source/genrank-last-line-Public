# 완주 전 마지막 한 줄 — v4 (v3 보완)

> **AI가 1위로 뽑은 마라톤 대회와 러닝화를, 첫 화면에서 내 목표 기록·주간 거리·예산으로 바로 다시 짜고, 다음 행동(공식 페이지·캘린더 .ics·목표 달성 플랜)과 내 보관함(localStorage)까지 이어 준다.** (v4 · 2027-01-03 · v3 보완)
>
> GenRank.com 공개 API v2.13.1 · **측정 주 `2026-12-27` (2026-53주) · 방법론 `v7.3`** · 완료 문항 2,939개 · **Source: GenRank.com**

라이브: <https://woojin3456k-source.github.io/genrank-last-line-Public/> · 저장소 `woojin3456k-source/genrank-last-line-Public` · 시연 영상: <https://youtu.be/_vtNhJ7OFrI>

## 실행 방법 (Quick Start)

| 항목 | 값 |
|---|---|
| **라이브 URL** | <https://woojin3456k-source.github.io/genrank-last-line-Public/> |
| **저장소 경로** | <https://github.com/woojin3456k-source/genrank-last-line-Public> — 소스 `app/`, 빌드 결과 `app/dist/` |
| **실행 환경** | 정적 HTML·CSS·JS. 서버·DB·계정·API 키 **불필요** (아래 1번은 Python 3 또는 Node.js만 있으면 됨) |

### 1) 빌드된 사이트를 로컬에서 바로 실행 (복사해서 붙여넣기)

```bash
git clone https://github.com/woojin3456k-source/genrank-last-line-Public.git
cd genrank-last-line-Public/app/dist
python3 -m http.server 8000        # 브라우저에서 http://localhost:8000 열기
# 또는 Node.js가 있으면: npx serve .   → 표시된 주소(기본 http://localhost:3000) 열기
```

### 2) 소스에서 다시 빌드해서 실행

```bash
cd genrank-last-line-Public/app
pip install -r requirements.txt    # Jinja2, PyMuPDF
SITE_URL=https://woojin3456k-source.github.io/genrank-last-line-Public \
BASE_PATH=/genrank-last-line-Public \
python3 scripts/build.py           # data/genrank-snapshot.json → dist/ (정적 HTML 31개·OG 28장·.ics 26개)
python3 scripts/serve.py           # → http://127.0.0.1:8787
# 또는: python3 -m http.server 8000 --directory dist
python3 scripts/check.py           # 산출물·링크·계산 검사
```

- `build.py`는 저장소에 커밋된 `data/genrank-snapshot.json`(에디션 2026-12-27 · v7.3)을 쓰므로 **API 키 없이 그대로 재현**된다.
- 주간 데이터를 새로 받을 때만: `python3 scripts/sync_genrank.py` (키는 `GENRANK_API_KEY` 환경변수 또는 `../.env`에서만 읽음) → `python3 scripts/build.py`.
- GitHub Pages 배포: `gh-pages` 브랜치 루트에 `dist/` 내용을 올림(내부 링크 전부 상대 경로).

## v3 첫 화면 (PC 1280×720 · 모바일 390×844)

| PC 1280×720 — 첫 뷰포트에 입력·실시간 판정·반전 요약 카드 | 모바일 390×844 — 첫 뷰포트에 입력·실시간 판정 |
|---|---|
| ![PC v3 첫 화면](docs/desktop-v3.png) | ![모바일 v3 첫 화면](docs/mobile-v3.png) |

## v3에서 바뀐 것 (v2 `59.4 / 80` → v3)

1. **첫 화면(히어로)에 입력 UI**: 한 줄 훅 `AI 1위가 내 컷오프를 통과할까.` 아래에 목표 기록(`4:45`·`5:10` 프리셋 포함)·주간 거리·예산 입력 폼과 실시간 판정 1줄을 바로 배치. 긴 소개·배경 요약은 결과 아래로 내렸다. PC 1280×720·모바일 390×844 모두 첫 뷰포트 안에 목표·프리셋·주간·예산·판정이 들어온다.
2. **느린 응답·로딩 안내와 복원력**: 스냅샷 로딩 중 스켈레톤, **2초 이상 지연 시** `데이터를 불러오는 데 시간이 걸리고 있어요 · 기본 스냅샷으로 먼저 계산합니다` 배너와 `[다시 시도]`, 실패 시 `[다시 시도]` 버튼. 로딩·판정 영역에 `role="status"`·`aria-live="polite"`·`aria-atomic`·`aria-busy`.
3. **README 최상단**: 실제 호출한 API v2 경로 15개, 측정 주 `2026-12-27`, 방법론 `v7.3`, 핵심 산출 로직 요약표를 첫 100줄 안으로 올렸다.
4. **반전 요약 카드**: 같은 질문(*요즘 많이 신는 러닝화 추천해 줘*)에 **6개 AI가 낸 1위가 5개의 서로 다른 1위**로 갈렸다는 사실을 첫 화면 판정 바로 아래 1장 카드로 배치(모델별 1위 6개 나열 + Naver AI Tab 1~5위 중 5개가 다른 모델에게 0회 언급). 시연 영상은 기존 YouTube URL을 유지하고, PC/모바일 v3 스크린샷을 `docs/`에 커밋해 위 표에 임베드했다.

## v4에서 바뀐 것 (2027-01-03 · v3 보완, 추가만 함)

1. **GenRank.com 출처 페이지 직접 링크**: 데이터가 보이는 모든 곳에 `GenRank 원본 →` 링크를 붙였다. 재정렬 대회/러닝화 표, 컷오프 표, 1km 원가 표, X-ray 멘션 표, 순위판 두 표, 대회·러닝화 목록의 모든 행(각 엔티티 `/ko-kr/e/{slug}`), 컷오프 결과 패널(`#cut-genrank`), 재정렬 결과·첫 화면 판정 옆 원본 링크(`#rr-src`·`#hero-src`), 반전 카드 각 모델 1위(엔티티), X-ray 원답변 ledger(질문 `/ko-kr/q/...`), 서울마라톤 배번호·통계 카드(카테고리 `/ko-kr/c/...`). 모든 링크는 GenRank 사이트가 실제로 쓰는 경로다.
2. **README `실행 방법 (Quick Start)`**: 저장소 최상단에 라이브 URL·저장소 경로와 복사해 붙여넣는 로컬 실행 명령(`python3 -m http.server 8000`, `npx serve .`, `scripts/build.py`·`serve.py`·`check.py`)을 명시했다.
3. **빈 결과 화면**: 검색·필터 0건(컷오프 표), 목표 기록으로 대회 전원 탈락(재정렬 대회), 예산으로 러닝화 0개(재정렬 러닝화), 종목에 대회 0개일 때 표 대신 빈 상태 카드와 한 번에 되돌리는 `[필터 초기화]`·`[기본값 5:10으로 복원]`·`[예산 250,000원으로 복원]` 버튼을 표시한다.
- v4 스크린샷: `docs/desktop-v4.png`(PC 1280×720) · `docs/mobile-v4.png`(모바일 390×844 @2x) · 빈 결과 예시 `docs/empty-state-v4.png`(컷오프 검색 0건) · `docs/empty-budget-v4.png`(예산 50,000원 → 러닝화 0개).

## 사용한 GenRank.com API v2 경로 (v2.13.1 · 전부 GET · 동기화 1회 15요청)

| # | 용도 | 경로 | 쓰임 |
|---:|---|---|---|
| 1 | 주간 실행·에디션 | `GET /api/v2/runs?language=ko&weeks=8` | completed+scheduled 행만 골라 최신 에디션(`2026-12-27`) 확정 |
| 2 | 스포츠 이벤트 랭킹 | `GET /api/v2/categories/events-sports/rankings?language=ko&limit=50` | 마라톤 대회 순위·점수·전주 순위 |
| 3 | 스포츠 이벤트 추이 | `GET /api/v2/categories/events-sports/history?language=ko&weeks=12&top=10` | 주별 방법론 버전·순위 추이 |
| 4 | 스포츠 이벤트 질문 | `GET /api/v2/categories/events-sports/questions?language=ko` | 질문 목록·측정 주수 |
| 5 | 스포츠 이벤트 인용 | `GET /api/v2/categories/events-sports/citations?language=ko&limit=10&urls=1` | AI 답변 인용 도메인 |
| 6 | 스포츠 이벤트 카테고리 | `GET /api/v2/categories/events-sports?language=ko` | 카테고리 메타·롤업 |
| 7 | 러닝화 랭킹 | `GET /api/v2/categories/products-sports-running/rankings?language=ko&limit=50` | 러닝화 상위 순위 |
| 8 | 러닝화 매트릭스 | `GET /api/v2/categories/products-sports-running/matrix?language=ko&limit=15` | 최근 4주 모델별 멘션 |
| 9 | 러닝화 질문 | `GET /api/v2/categories/products-sports-running/questions?language=ko` | 질문 목록 |
| 10 | 러닝화 카테고리 | `GET /api/v2/categories/products-sports-running?language=ko` | 카테고리 메타 |
| 11 | 질문 결과 — 마라톤 | `GET /api/v2/questions/sports-best-general-5/results?language=ko` | 6개 AI 원답변·엔티티 순위·인용 |
| 12 | 질문 결과 — 러닝화 | `GET /api/v2/questions/sports-running-best-general/results?language=ko` | 6개 AI 추천 편차(5개의 다른 1위) |
| 13 | 측정 패널 | `GET /api/v2/models?language=ko` | 활성 모델 6곳·가중치 |
| 14 | 방법론 | `GET /api/v2/methodology?language=ko` | 현재 `v7.3`·다음 v7.5·changelog v7.4/7.5/8.0 |
| 15 | 엔티티 개요 | `GET /api/v2/entities/서울마라톤/overview?language=ko` | 함께 언급된 대회·인용 출처 |

동기화 1회 = 15요청. 스냅샷은 `data/genrank-snapshot.json`(약 150KB)에 저장된다.
GenRank.com 직결 링크: 카테고리 `/ko-kr/c/events-sports`, `/ko-kr/c/products-sports-running` · 엔티티 `/ko-kr/e/{slug}` · 질문 `/ko-kr/q/{slug}` · 방법론 `/methodology?hl=ko`.

## 핵심 산출 로직 요약

| 화면 | 입력 (GenRank API v2 + 편집 데이터) | 계산 | 출력·다음 행동 |
|---|---|---|---|
| ① 내 기록으로 다시 짜는 AI 순위 (첫 화면 실시간) | `/categories/events-sports/rankings` + 공식 요강 컷오프·관문 + `/categories/products-sports-running/rankings` + 정가·수명 가정 | 목표 기록으로 컷·관문 탈락 제외 → 안전 등급(여유 30분+ → 주의 → 아슬) 순, 같은 등급은 GenRank 순위. 예산 상한 초과 러닝화 제외 → 1km당 원가순. 기본 5:10에서 서울마라톤 `-10분` 탈락, 반전 1위 도쿄 마라톤(GenRank 5위), 바뀐 순위 8개 | 첫 화면 판정 1줄·공유 카드·URL 해시 `#goal=5:10&weekly=30&budget=250000`·공유 링크/요약 복사·보관함 저장 |
| ② 컷오프 검증기 | 위 랭킹 + 각 대회 공식 요강(제한시간·구간 관문) | 여유(분)·가장 먼저 걸리는 구간·30km 이후 허용 페이스·완주 전 마지막 한 줄. 4:45 → 서울 5:00 컷 `+15분`(주의) | 컷오프 표·대회 공식 페이지 링크·`.ics`(대회일·훈련 시작 D-12주·접수 일정)·목표 달성 플랜(km당 14초, 주간 30→51km, 대안 대회 3곳) |
| ③ 1km당 원가 | 러닝화 상위 10 정가 + 용도별 수명 가정(650/550/350km) | 정가 ÷ 수명 = 원/km, 주간 거리로 교체 주기·교체 예정일. 페가수스 41 159,000원÷650km=245원/km vs Alphafly 3 359,000원÷350km=1,026원/km(4.2배) | 원가 표·교체일 `.ics`·보관함 누적 주행거리 계산 |
| ④ AI 추천 편차 X-ray | `/questions/sports-running-best-general/results` + `/questions/sports-best-general-5/results` + `/categories/products-sports-running/matrix` | 6개 모델 원답변의 1위 종류 집합(러닝화 **5개**·마라톤 1개), 모델별 1~5위·인용 도메인, 4주 표면×엔티티 멘션(모델별 26회 시도) | 첫 화면 반전 요약 카드·원답변 목록·X-ray 표(페가수스 41 Claude 10회 ↔ Naver AI Tab 0회) |
| ⑤ 보관함·재방문 | 위 계산 결과 + 브라우저 `localStorage`(`lastline_v2_vault`) | 목표 기록 추이 12건, 보관 대회 관문표, 러닝화 남은 수명·교체 예정일 | 새로고침·재방문 복원·개별/전체 삭제·내 조건 `.ics` 재생성 |

### 페이지 구성

| | |
|---|---|
| 메인 | `dist/index.html` — **v3 첫 화면(입력·실시간 판정·반전 요약 카드)** · 재정렬 보드(반전 1위·공유 카드·해시 링크) · 컷오프 검증기(+필터·빈 상태·목표 달성 플랜) · 1km당 원가 · AI 편차 X-ray · 순위판 · **내 보관함** · 데이터/갱신 |
| 대회 페이지 | `dist/race/{slug}/index.html` — 16개 대회 (서울마라톤, JTBC 서울마라톤, 춘천마라톤, 경주국제마라톤, 대구마라톤, 서울하프마라톤, 경주 벚꽃마라톤, 코리아 50K, 장수 트레일 레이스, 도쿄·오사카·베를린·시카고·시드니·상하이·골드코스트 마라톤) |
| 러닝화 페이지 | `dist/shoe/{slug}/index.html` — GenRank 러닝화 상위 10개 |
| 목록 페이지 | `dist/races/index.html`(대회 16개) · `dist/shoes/index.html`(러닝화 10종) |
| 캘린더 | `dist/calendar/*.ics` 26개 — 대회일·훈련 시작 D-12주·확인된 접수 일정(경주 벚꽃 접수 시작, 골드코스트 접수 마감)·러닝화 교체 예정일. RFC 5545 CRLF·75옥텟 접기·UID/DTSTAMP/DTSTART/DTEND/SUMMARY |
| 방법론 | `dist/about/index.html` |
| 정적 산출물 | `sitemap.xml`(30 URL) · `robots.txt`(전체 허용) · `og/*.png`(1200×630, 28장) · `404.html` · `docs/desktop-v3.png` · `docs/mobile-v3.png` |

---

## 1. 무엇이 새로운가

### ① 컷오프 검증기 — "AI 1위"에 내 목표 기록을 대 본다
- GenRank `스포츠 이벤트`(412개) 상위 50에서 러닝 대회 16개를 골라, **공식 요강의 제한시간(컷오프)·구간 관문**을 붙였다.
- 종목(풀/하프/10km/울트라·트레일)과 목표 기록을 넣으면 대회별 **컷오프 여유(분)**, **가장 먼저 걸리는 구간**(구간 관문이 공개된 대회: 대구·도쿄·상하이·장수 JTR 70·경주 벚꽃 하프), **30km 이후 허용 페이스**, 그리고 **완주 전 마지막 한 줄**을 즉시 계산한다.
- 예: 목표 `4:45`로 풀코스를 고르면 — 서울마라톤 `5:00` 컷에 **+15분(주의)**, 대구마라톤 `6:00` 컷에 **+75분**, 도쿄 `7:00` 컷에 **+135분**. 서울마라톤을 고르면 *"30km를 6:45/km로 지나면 남은 12.2km는 7:59/km까지 늘려도 안에 든다."*
- 공식 숫자가 **아닌 값은 섞지 않는다.** 공식 요강 `official` / 참가 자격 문구만 확인한 `entry-condition` / 2차 매체·전회 기준 `secondary` 배지로 구분하고, 확인하지 못한 러닝 대회 9개는 컷오프를 지어내지 않고 "미확인"으로만 표시한다.
- 공개되지 않은 구간 시각표는 "구간 관문 시각 비공개 — 결승 컷 기준으로만 판정"이라고 밝힌다.
- 대구마라톤의 구간 표는 공식 명칭이 '컷오프'가 아니라 **교통 통제 해제 시각**임을 페이지에 명시했다. 장수 트레일 JTR 70은 공식 CP 표(07:15 마지막 웨이브 기준)를 그대로 옮겼다.

### ② 러닝화 1km당 원가 & AI 추천 편차 X-ray
- GenRank `러닝화 및 러닝 장비`(350개) 상위 10개의 국내 정가를 용도별 수명 가정으로 나눠 **1km당 원가**와 **주간 거리 기준 교체 예정일**을 계산한다. 가격·수명은 화면에서 직접 바꿀 수 있다.
  - 예: 나이키 페가수스 41 `159,000원 ÷ 650km = 245원/km`, Nike Alphafly 3 `359,000원 ÷ 350km = 1,026원/km` → **4.2배**.
- 같은 화면에서 **6개 AI 서비스의 실제 원답변**을 모델별로 나열한다.
  - 질문 <*요즘 많이 신는 러닝화 추천해 줘*> (2026-12-27): 6개 모델이 **5개의 서로 다른 1위**를 냈다. Claude Haiku 5.5·Gemini 3.5 Flash-Lite → 아식스 노바블라스트 시리즈 / GPT-6 Luna → ASICS Novablast 6 / Google AI Overviews → 아식스 노바블라스트5 / **Naver AI Tab → 밸롭 썬더R2** / Naver AI Briefing → 나이키 페가수스 41.
  - Naver AI Tab이 1~5위로 부른 5개(밸롭 썬더R2, 나이키 레볼루션 시리즈 8, 아디다스 듀라모 RC, 아키클래식 범퍼 트레이너, 까발로 CA005)는 **다른 5개 모델이 한 번도 부르지 않았고**, 인용 7건은 전부 `product.shopping.naver.com` 상품 페이지였다.
  - 4주 표면×엔티티 매트릭스(모델별 26회 시도): 나이키 페가수스 41은 Claude 10회 ↔ Naver AI Tab 0회처럼 같은 1위 제품도 모델별 멘션이 갈린다. 10개 제품 × 6개 모델 격자로 보여준다.
  - 질문 <*국내 마라톤 대회 중에 유명한 거 뭐 있어?*>는 6개 모델 모두 1위 서울마라톤으로 합의했지만, 지목한 대회 수는 4~8곳으로 갈렸다.

### ③ v2 기능 — 재정렬·보관함·다음 행동·빈 상태·접근성
1. **「내 기록으로 다시 짜는 AI 순위(Re-Ranked Leaderboard)」** — 목표 기록·주간 거리·예산을 넣으면 GenRank AI 순위에서 내 공식 컷오프로 **탈락하는 대회**(예: 5:10 → AI 1위 서울마라톤 `-10분` 탈락)와 **예산을 넘는 러닝화**(25만원 → 아디다스 아디오스 프로 4 299,000·Nike Alphafly 3 359,000 제외)를 빼고, 남은 대회를 **안전 등급(여유 30분 이상 → 주의 → 아슬) → GenRank 순위** 순으로 다시 번호 매긴다. 기본값에서 **"AI가 놓친 반전 1위" = GenRank 5위 도쿄 마라톤**(서울마라톤 탈락, 바뀐 순위 8개). 결과는 **공유 카드**와 **URL 해시**(`#goal=5:10&weekly=30&budget=250000`)·**1클릭 링크/요약 문구 복사**로 공유한다.
2. **브라우저 보관함(localStorage, 키 `lastline_v2_vault`)** — ① 목표 기록 변화 추이(날짜·기록·변화량·주간·예산·반전 1위 + 막대 그래프, 최근 12건, 개별/전체 삭제) ② 보관한 대회의 **목표 페이스·구간 관문표**(대구마라톤 10/20/30/40km/결승 관문 시각·목표 도착·여유) ③ 보관한 러닝화의 **누적 주행거리 입력 → 남은 수명·소진율·교체 예상일·남은 수명 원가**. 대회·러닝화 페이지의 ☆ 버튼과 같은 출처 저장소를 공유해 새로고침·재방문에도 유지된다.
3. **결과 후 다음 행동 연결** — 결과 패널마다 ① **대회 공식 페이지(또는 2차 정리 링크) 접수·요강 확인** ② **캘린더(.ics) 다운로드**(대회일·훈련 시작 D-12주·확인된 접수 마감/시작일) ③ ☆ 보관 ④ 컷 초과·관문 걸림이면 **「목표 달성 플랜」** 자동 표시: *km당 14초 단축(7:21→7:06/km), 10분 여유까지 km당 28초(6:52/km), 주간 30km → 51km (+21km/주)* + **같은 종목·여유 30분 이상 대안 대회 3곳**(누르면 그 대회로 바꿔 계산). 러닝화 교체 예정일 .ics는 보관함·러닝화 페이지에서 내 조건(누적 거리·주간 거리)으로 만든다.
4. **안정성 — 빈 결과·비정상 입력·차단 환경·느린 응답** — ① 컷오프 표 **검색어 + 판정 필터(전체/통과 가능/컷 초과만) 조합 0건**이면 명확한 빈 상태 카드 + `[필터 초기화]` ② 재정렬 **예산 50,000원 → 러닝화 0개**, **목표 8:00 → 대회 전원 탈락** 빈 상태 + 기본값 복원 ③ 목표 `0:30`·`99:00`·`4:75`·빈 값, 주간 `0`·`-5`·문자, 예산 소진 등 **검증 오류 배너 + `[기본값 복원]`**·`aria-invalid`·`role="alert"` ④ **localStorage 차단 환경** 안내 배너(세션 내 메모리 동작 유지) ⑤ **v3 로딩 스켈레톤 + 2초 이상 지연 안내 배너 + `[다시 시도]`**, 스냅샷 로딩 실패·새 에디션 `fetch` 점검 배지 ⑥ 키보드 포커스·`aria-live`·표 행 Enter 선택.
5. **GenRank.com 연결 강화** — 재정렬·컷오프·원가·보관함의 모든 대회·러닝화 행에 **GenRank 엔티티 링크**(`/e/…`)를 데이터 옆에 붙이고, 각 표 아래에 GenRank 카테고리 원본 링크를 둔다. 반전 요약 카드와 첫 화면 판정에도 `Source: GenRank.com · 2026-12-27 · v7.3`을 표기한다. 재정렬은 GenRank 순위·점수를 그대로 입력으로 쓴다.

### 디자인 — 탈-AI, 레이스 배번호 에디토리얼
- 종이 트랙 크림 `#F7F5F0` · 잉크 블랙 `#141413` · 단일 시그널 레드 `#D9381E`. 그라데이션·유리 상자·이모지·둥근 카드 격자·왼쪽 색 띠 카드 없음.
- 핵심 모티프: **마라톤 배번호(Race Bib)** — 네 귀퉁이 핀, 점선 절취선, 900굵기 숫자(`5:00`, `#01`), 하드 오프셋 그림자. 종이 위에 찍은 듯한 각진 입력칸·도장(`stamp`)·헤어라인 표.
- Pretendard 가변 폰트 + `tabular-nums` 수치 정렬. **모바일 390px 우선** 설계 후 1280px 데스크톱으로 확장(가로 스크롤·겹침 0건 검증).

---

## 2. 로컬 실행

요구 환경: Python 3.10+ (Node/npm 불필요. `package.json`의 스크립트는 Python 명령 별칭이다.)

```bash
cd work/genrank-2027/app
pip install -r requirements.txt          # Jinja2, PyMuPDF

# 1) 데이터 동기화 (API 키는 환경변수 또는 ../.env 에서만 읽음)
python3 scripts/sync_genrank.py          # 또는: npm run sync-data
#    API 없이 샘플로 재현: python3 scripts/sync_genrank.py --from-samples ../samples

# 2) 정적 사이트 빌드 → dist/
python3 scripts/build.py                 # 또는: npm run build

# 3) 로컬 서버
python3 scripts/serve.py                 # http://127.0.0.1:8787
#    또는 python3 -m http.server 8787 --directory dist

# 4) 산출물·키 검증
python3 scripts/check.py                 # 키 0건, 31 HTML, SEO 태그, OG PNG, 링크, 계산 단위 테스트, v3 검사
```

### API 키 취급
- 키는 `GENRANK_API_KEY` 환경변수 또는 `../.env`(권한 600, `.gitignore` 등록)에서만 읽는다.
- `sync_genrank.py`는 키를 출력·스냅샷·로그에 남기지 않는다. 빌드 결과(`dist/`)와 소스 전체에서 키 접두사 패턴 **0건**(`scripts/check.py`로 확인).
- 브라우저는 GenRank API를 직접 호출하지 않는다(정적 HTML에 구운 스냅샷만 읽음).

### 주간 갱신 (2027-01-03 v7.4/7.5 · 2027-01-10 v8.0 대응)
`/runs`에서 `status=completed` & `trigger_type=scheduled`인 행만 골라 에디션을 정한다(같은 주에 런이 여러 개면 완료 문항이 가장 많은 런 — 2026-12-27 주에는 failed 수동 런과 500문항 런이 함께 있었고 2,939문항 런을 선택). 일요일 주간 런이 끝난 뒤:

```bash
python3 scripts/sync_genrank.py && python3 scripts/build.py && python3 scripts/check.py
```

한 줄이면 새 `week_start`·`methodology_version`이 상단 띠, 모든 페이지 본문·표·OG 이미지·`sitemap.xml`에 자동 반영된다. 방법론 버전이 바뀐 주는 추이표에 주별 버전(`v7.3` → `v7.4`…)을 함께 표시하고, 다른 버전 간 순위 비교를 하지 않는다.

### 데이터 출처 구분 (섞지 않음)
| 데이터 | 출처 | 표시 |
|---|---|---|
| 순위·점수·순위 변동·AI 원답변·멘션·인용·패널·방법론 | GenRank.com API v2 (`Source: GenRank.com`) | 모든 페이지 상단 띠·표·푸터·첫 화면 판정·반전 카드에 `week_start`·방법론 버전과 함께 |
| 대회 제한시간·구간 관문·참가 자격 | 각 대회 공식 요강/공지 (근거 URL·확인일을 대회 페이지에 기재) | `data/domain/races.json`, 상태 배지(`official`/`entry-condition`/`secondary`) |
| 러닝화 정가·스펙·수명 가정 | 공식몰·가격비교·정리 매체 + 용도별 수명 가정 | `data/domain/shoes.json`, 수명은 가정임을 명시·조절 가능 |

---

## 3. 디렉터리 구조

```
app/
├── data/
│   ├── genrank-snapshot.json     # sync_genrank.py 산출물 (GenRank API 스냅샷)
│   └── domain/
│       ├── races.json            # 대회 공식 요강 정리 (컷오프·구간 관문·출처)
│       └── shoes.json            # 러닝화 정가·스펙·수명 가정·출처
├── scripts/
│   ├── sync_genrank.py           # API v2 → 스냅샷 (--from-samples 오프라인 모드)
│   ├── calc.py                   # 컷오프·페이스 계산 (SSR 기본값)
│   ├── og.py                     # OG SVG 작성 → PyMuPDF로 1200×630 PNG
│   ├── build.py                  # Jinja2 정적 빌드 → dist/
│   ├── check.py                  # 키 0건·SEO·OG·링크·계산·v3 단위 검증
│   ├── qa_browser.py             # 헤드리스 Chrome 검수 + docs/desktop-v3.png·mobile-v3.png 저장
│   └── serve.py                  # 로컬 미리보기 서버 (404.html 폴백)
├── server/proxy.py               # (선택) 키를 서버에만 두는 API 프록시 — 정적 배포엔 불필요
├── templates/                    # base, index, race, shoe, about, 404 (Jinja2)
├── static/                       # styles.css, app.js, core.js, favicon.svg
├── public/og/                    # OG 이미지 SVG 원본 + PNG (28장)
├── docs/                         # desktop-v3.png (1280×720) · mobile-v3.png (390×844 @2x) — README 임베드
├── screenshots/                  # 데스크톱 1280px · 모바일 390px 검수 스크린샷
├── dist/                         # 빌드 결과 (그대로 배포 가능)
├── package.json · requirements.txt · .gitignore · .env.example
└── README.md
```

---

## 4. SEO · 정적 생성

- 첫 HTML에 모든 핵심 콘텐츠가 들어 있는 **정적 HTML 31개**(홈 1 · 목록 2 · 대회 16 · 러닝화 10 · about 1 · 404 1). v3 첫 화면 입력·실시간 판정·반전 요약 카드와 v2 재정렬 기본 결과(반전 1위·공유 카드·두 표)도 SSR로 들어 있어 JS 없이도 그대로 보인다. JS는 계산기 상호작용·로딩 상태만 담당한다.
- 페이지마다 고유 `<title>`, `<meta name="description">`, `canonical`, `og:title/description/image/url`, `twitter:card`, 1200×630 `og:image`(직접 작성한 SVG → PNG, `public/og/`).
- `robots.txt`: `User-agent: * / Allow: /` + Sitemap. `noindex` 없음. `sitemap.xml` 30 URL(`/races/`·`/shoes/` 포함).
- `SITE_URL` 환경변수로 canonical·og:url·sitemap 절대 URL을 배포 주소에 맞춘다. `BASE_PATH`(예: `/genrank-last-line-Public`)는 404 페이지의 절대 링크 프리픽스로만 쓰이며, 나머지 페이지의 CSS·JS·링크는 모두 상대 경로라 하위 경로 배포에서도 그대로 동작한다.

### 배포 (Zero-secret)

- **GitHub Pages (현재 배포)**: <https://woojin3456k-source.github.io/genrank-last-line-Public/>
  - 공개 저장소 `woojin3456k-source/genrank-last-line-Public` — `main`에 소스·`dist/`·`docs/`, `gh-pages` 브랜치 루트에 `dist/` 내용을 올려 Pages 소스로 지정.
  - 하위 경로(`/genrank-last-line-Public/`) 배포이므로 `SITE_URL`과 `BASE_PATH`를 함께 지정해 빌드한다(내부 링크는 상대 경로, 404 페이지만 절대 경로에 `BASE_PATH` 프리픽스).
    ```bash
    SITE_URL=https://woojin3456k-source.github.io/genrank-last-line-Public \
    BASE_PATH=/genrank-last-line-Public \
    python3 scripts/build.py && python3 scripts/check.py
    ```
  - `dist/.nojekyll`이 Jekyll 처리를 막는다. 갱신 시: 위 빌드 → `dist/`를 `gh-pages` 브랜치에 반영.
- **Cloudflare Pages**: 저장소 연결 → Build command `python3 scripts/build.py`(또는 비우고) → Output directory `dist`. 환경변수 `SITE_URL`만 지정(`BASE_PATH`는 비움). 키 불필요.
- API 키·서버·DB가 필요 없다. 주간 갱신은 로컬에서 `sync → build → commit` 한 번.

---

## 5. 검증 결과 (2027-01-01 · v3)

`python3 scripts/check.py` — **모든 검사 통과**
- API 키(키 접두사 패턴) **0건** — `app/` 전체(소스·데이터·dist·README)
- 에디션 `2026-12-27`(ISO `2026-53`주) · 방법론 `v7.3` · 에디션 8개 모두 `completed`+`scheduled`
- HTML 31개 · 고유 title 31 · 고유 description 31 · OG PNG 28장(1200×630)
- sitemap 30 URL 모두 파일 존재 · 내부 상대 링크 전수 확인 · `robots.txt` 허용
- 금지 표기(기관명·실명) 0건 · v2/v3 정적 키워드 홈 HTML 확인
- **v3 첫 화면 순서**: 목표 기록·4:45/5:10 프리셋·주간 거리·예산 → 실시간 판정(`role="status"`·`aria-live="polite"`) → 반전 요약 카드 → 배경 설명 → 재정렬 보드
- **v3 로딩/느린 응답**: 스켈레톤 3줄 · `data를 불러오는 데 시간이 걸리고 있어요 · 기본 스냅샷으로 먼저 계산합니다` 배너 · `[다시 시도]` 버튼 · `SLOW_MS = 2000` · `aria-busy`
- **README**: 첫 100줄 안에 `GET /api/v2/...` 경로 15개 · `2026-12-27` · `v7.3` · 핵심 산출 로직 요약표 · `docs/desktop-v3.png`·`docs/mobile-v3.png` 임베드
- **SSR ↔ JS 일치**: page-data 재정렬 기본값(5:10/30km/25만원) Python 재계산 = SSR = Node 코어 5케이스(4:45·5:10·6:00·8:00·예산 15만/5만/40만) 완전 일치, 컷오프 문장·플랜 일치, 히어로 판정·현재 조건 문장 일치
- **검증 케이스**: 목표 0:30·99:00·4:75·빈 값·문자 / 주간 0·-5·문자 / 예산 40,000 → 오류 코드·문구 확인
- **.ics 26개** RFC 5545 문법(CRLF·75옥텟 접기·UID/DTSTAMP/DTSTART/DTEND/SUMMARY, VEVENT 44개) + 서울 D-12주(2026-12-27)·골드코스트 접수 마감(2027-01-08) 확인
- **localStorage 저장/복원** 직렬화 왕복·토글·손상 JSON 초기화·누적 120km → 잔여 530km·교체일 2027-05-05
- 목표 달성 플랜(14초/28초/주 51km), JTR 관문 159초, .ics 75옥텟 접기 단위 테스트
- 계산 단위 테스트 5케이스(서울 4:45/5:10, 대구 5:50, JTR 70 16:00, 하프 2:15)
- Python(SSR) ↔ JS(브라우저) 계산 문장 **48케이스(16개 대회 × 컷-30/-5/+10) 일치** — 헤드리스 Chrome 실측

### 브라우저 검수 (헤드리스 Chrome 161, Playwright)
`python3 scripts/qa_browser.py` → **154건 통과**, 스크린샷 `../v3-shots/`(데스크톱 1280×720·모바일 390×844 전체/섹션/오류 상태), `docs/desktop-v3.png`·`docs/mobile-v3.png`.
- **첫 뷰포트 수치 검증**: PC 1280×720에서 `#rr-goal`·4:45·5:10 프리셋·`#rr-weekly`·`#rr-budget`·`#hero-flip`의 `getBoundingClientRect()`가 모두 뷰포트 안(입력 하단 최대 363px·첫 화면 판정 하단 312px ≤ 720px). 모바일 390×844에서도 같은 6개 요소가 모두 뷰포트 안(입력 하단 최대 445px·판정 하단 579px ≤ 844px).
- **첫 화면 실시간 재계산**: 4:45 프리셋 클릭 → `+15분 여유(주의)`·안전 등급 1위 도쿄 마라톤으로 즉시 갱신·`aria-pressed` 동기화, 4:00 → `내 조건에서도 1위`, 5:10 → 서울마라톤 `-10분 탈락` 판정 복귀. 히어로 판정 문장 = 재정렬 섹션 문장.
- **반전 요약 카드**: 첫 화면 결과 하단(402px) 바로 아래 16px 간격(카드 상단 418px)에 `5개의 서로 다른 1위`·`Naver AI Tab`·`밸롭 썬더R2`·`아식스 노바블라스트 시리즈` 표시.
- **로딩·느린 응답**: 스냅샷 요청을 붙잡아 두면 0.6초 시점 스켈레톤 3줄 표시·느린 응답 배너 숨김 → 2.3초 시점 `시간이 걸리고 있어요 · 기본 스냅샷으로 먼저 계산합니다` 배너·`[다시 시도]` 표시(그동안에도 내장 스냅샷으로 첫 화면 계산) → 응답 도착 시 배너·스켈레톤 사라짐. 로드 실패 시 `[다시 시도]` → 재요청 성공 → 오류 배지 닫힘.
- **SSR ↔ JS 일치**: JS를 끈 페이지와 켠 페이지의 히어로 판정·반전 카드·재정렬·공유 카드·컷오프 표·원가 표 텍스트 동일
- **재정렬**: 5:10 반전 1위 → 4:00 순위 유지 → 6:00 서울 탈락, 지난 대회 포함 12개, 예산 5만원·목표 8:00 빈 상태 + 복원
- **검증**: 목표 0:30/99:00, 주간 0/-5, 예산 빈 값 → 오류 배너·직전 유효 결과 유지·`aria-invalid`·복원 버튼
- **공유**: 클립보드 링크 복사(`#goal=5:10&weekly=30&budget=250000`)·요약 문구 복사·해시로 입력/결과 복원
- **컷오프**: 검색+필터 0건 빈 상태/초기화, 목표 달성 플랜(14초·주 51km·대안 대회 선택), 공식 링크·`.ics` 다운로드
- **보관함**: 대회 2개(대구 CP 관문표 5행)·러닝화(120km→530km·18%)·목표 추이(5:30→5:00 단축) 저장 → 새로고침 복원 → 해제·전체 삭제, 차단 환경 배너, 스냅샷 실패 배지
- **대회·러닝화·목록 페이지**: 검증·플랜·☆·개인 .ics, `/races/` 16개·`/shoes/` 10종
- 가로 넘침 0(1280·390), 모바일 주요 버튼·입력 잘림 0, 섹션 겹침 0, 콘솔·페이지 오류 0

---

## 6. AI 도구 사용 범위 (공모전 규정 준수)

- **데이터**: GenRank.com 공개 API v2(6개 AI 서비스의 답변·순위·인용)와 공식 요강·공식몰 공개 정보. 앱은 화면을 만들 때 생성형 AI를 호출하지 않으며, 정적 HTML과 스크립트로 미리 계산한 결과만 사용한다.
- **제작**: 코드 작성·정리와 디자인 문구 다듬기에 AI 코딩 도구를 사용했다. 데이터 해석과 계산은 재현 가능한 스크립트(`scripts/`)로 처리하며, 출처가 없는 수치·후기·요금을 지어내지 않았다.
- **런타임**: 서버·DB·계정·결제·추적·쿠키 없음. 목표 기록·주간 거리·가격 입력은 브라우저 안에서만 계산된다.
- **개인정보**: 개인 식별 정보를 수집·저장하지 않는다.

## 7. 라이선스·면책

- GenRank 데이터 이용은 [GenRank 약관](https://www.genrank.com/terms#data-license)을 따른다: `Source: GenRank.com` 표기, 수정·재가중 금지, 순위 재판매 금지, 브랜드 보증 암시 금지. 이 사이트는 순위를 그대로 옮긴 별도 순위 사이트가 아니라, 공식 요강·가격을 별도 데이터로 덧붙인 참고 계산기다.
- 대회 제한시간·구간 시각·가격은 해마다 바뀐다. 계산 결과는 참고용이며, 접수·출전 결정은 해당 연도 공식 요강을 기준으로 한다.
- 이 사이트는 GenRank.com이 운영하거나 보증하지 않는다.

## 8. 다음 단계 체크리스트

- [x] v3 빌드(`SITE_URL`·`BASE_PATH`) → `check.py`·`qa_browser.py` 전 항목 PASS → `docs/desktop-v3.png`·`docs/mobile-v3.png` 저장
- [x] GitHub `main` push · `gh-pages` 재배포 · 라이브 URL에서 첫 뷰포트 입력·재계산·느린 응답 배지·`docs/mobile-v3.png` 200 확인
- [x] GenRank.com 개발 트랙 참가 1205 v3 재제출(새 `main` 커밋 URL · v3 설명 · YouTube 기존 URL 유지) → 2027-01-02 00:00 KST 자동 재심사 대기
- [ ] `2027-01-03`(v7.4/7.5)·`2027-01-10`(v8.0) 주간 런 후 `sync → build → check → push` 재실행
- [ ] 결과 발표(2027-01-19) 후 최종 점수·피드백 반영
