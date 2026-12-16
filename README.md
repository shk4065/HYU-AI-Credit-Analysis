<div align="center">

<a href="https://hyu-ai-credit-analysis.streamlit.app/"><img width="100%" src="https://capsule-render.vercel.app/api?type=waving&height=260&color=0:0B1F4D,50:1D4ED8,100:22D3EE&text=AI%20Credit%20Analysis&fontColor=ffffff&fontSize=60&fontAlignY=38&desc=Human%20%C3%97%20AI%20Collaboration&descSize=22&descAlignY=60&animation=fadeIn" alt="AI 기업진단 지원 서비스" /></a>

[개발 배경](#1-개발-배경) · [서비스 시연](#2-서비스-시연) · [인간-ai 협업](#3-인간과-ai의-협업) · [팀 역할](#4-팀-역할과-개발-과정) · [성과](#5-사용자-피드백과-개발-성과) · [저작자](#acknowledgments) · [상세 기술 문서](#부록--상세-기술-및-검증-자료)

# AI 기업진단 지원 서비스

<img src="https://readme-typing-svg.demolab.com?font=Noto+Sans+KR&weight=600&size=24&duration=2800&pause=900&color=2563EB&center=true&vCenter=true&width=700&height=50&lines=%F0%9F%93%82+%EA%B8%B0%EC%97%85%EC%9E%90%EB%A3%8C+%EA%B2%80%ED%86%A0;%F0%9F%93%88+%EC%9E%AC%EB%AC%B4%EB%B6%84%EC%84%9D;%F0%9F%A4%96+AI+%EA%B8%B0%EC%97%85%EB%B6%84%EC%84%9D;%F0%9F%94%8D+%ED%98%84%EC%9E%A5%EC%8B%A4%EC%82%AC;%F0%9F%93%84+%EB%B3%B4%EA%B3%A0%EC%84%9C+%EC%B6%9C%EB%A0%A5" alt="기업자료 검토, 재무분석, AI 기업분석, 현장실사, 보고서 출력" />

### 기업심사 담당자의 자료 검토부터 보고서 작성까지 돕는 인간·AI 협업 웹서비스

2026학년도 2학기 한양대학교 산업융합학부 정보공학과<br>
「인간-인공지능협업제품서비스설계」 팀 프로젝트

**[웹앱 바로 체험하기](https://hyu-ai-credit-analysis.streamlit.app/)** · [사용자 설문](https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform) · [비로그인 체험 안내](docs/DEMO_TEST_GUIDE.md)

[![Streamlit](https://img.shields.io/badge/Streamlit-웹앱%20체험-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://hyu-ai-credit-analysis.streamlit.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](./LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Google-Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-Auth%20%26%20DB-3FCF8E?style=for-the-badge&logo=supabase&logoColor=white)

<table>
<tr>
<td align="center" width="33%"><h1>📈</h1><b>재무분석</b><br><sub>4대 재무비율 자동 계산<br>한국은행 업종 평균 비교</sub></td>
<td align="center" width="33%"><h1>🤖</h1><b>AI 기업분석</b><br><sub>5개 항목 분석<br>현장실사 질문 제안</sub></td>
<td align="center" width="33%"><h1>📄</h1><b>보고서 출력</b><br><sub>편집 가능한 초안<br>PDF · Word · 한글 · TXT</sub></td>
</tr>
</table>

</div>

---

## 1. 개발 배경

> 기업을 심사하려면 여러 기업자료와 재무제표를 검토하고, 사업성·기술력·성장 가능성을 평가한 뒤 현장실사 질문과 검토보고서를 작성해야 합니다.

실무의 반복적인 자료 정리와 검토 과정을 AI와 함께 수행할 수 있도록 하나의 웹서비스로 연결했습니다.

| 😥 기존 업무의 어려움 | ✨ 서비스의 해결 방법 |
| --- | --- |
| 여러 기업자료를 일일이 검토 | DART 공식 공시·파일 입력 |
| 재무수치 계산 및 비교 | 재무비율 자동 계산·공식 업종 평균 비교 |
| 사업성 검토와 추가 확인사항 도출 | AI 기업분석 및 현장실사 질문 제안 |
| 보고서 작성 반복 | 편집 가능한 검토보고서 초안 생성 |

> [!IMPORTANT]
> **AI가 기업심사를 대신하는 것이 아니라, 담당자가 더 체계적으로 검토하도록 지원하는 서비스입니다.**

## 2. 서비스 시연

### 🔗 서비스 바로가기

👉 [AI 기업분석 지원 서비스 실행하기](https://hyu-ai-credit-analysis.streamlit.app/)

### 🎬 시연 영상

[📥 서비스 시연 영상 보기 및 다운로드](KakaoTalk_20261216_190114346.mp4)

### 📄 기업검토보고서 예시

실제 기업자료를 활용해 생성한 기업검토보고서 예시입니다.

[📥 삼성에스디에스(주) 기업검토보고서 PDF 열기](삼성에스디에스(주)_기업검토보고서.pdf)

### 🔄 서비스 이용 흐름

| 단계 | 주요 기능 | 설명 |
| --- | --- | --- |
| 1 | 기업자료 입력 | 기업 기본정보 및 사업 관련 자료 입력 |
| 2 | 재무분석 | 재무제표를 바탕으로 주요 재무비율 분석 |
| 3 | AI 기업분석 | 제품·서비스, 사업모델, 기술 및 시장 경쟁력 분석 |
| 4 | 현장실사 지원 | 주요 위험요인과 확인사항 및 실사 질문 도출 |
| 5 | 보고서 생성 | 분석 결과를 종합한 기업검토보고서 출력 |

※ AI 분석 결과는 기업 검토를 지원하기 위한 참고자료이며, 최종 신용평가 및 보증 결정은 담당자가 수행합니다.

| 단계 | 시연할 핵심 기능 |
| --- | --- |
| **① 기업자료 준비** | DART 기업 검색 및 공개 공시 조회, PDF·Word·한글(HWPX)·TXT 입력 |
| **② 재무분석** | 매출액 증가율·영업이익률·부채비율·유동비율 및 한국은행 업종 평균 대비 차이 |
| **③ AI 기업분석** | 제품·서비스, 사업모델, 기술력, 시장 경쟁력, 성장 가능성 분석 |
| **④ 현장실사** | AI가 제안한 질문을 검토하고 확인 결과 기록 |
| **⑤ 보고서 출력** | 종합 검토의견과 보고서 초안을 확인·수정하고 PDF·Word·한글·TXT 다운로드 |

모바일에서는 상단 가로 진행표로 현재 위치를 확인할 수 있습니다. 비로그인 체험은 서비스 DB에 저장하지 않으며, 로그인 사용자는 본인의 분석 기록을 저장·재조회할 수 있습니다.

## 3. 인간과 AI의 협업

| 🤖 AI와 시스템이 지원하는 업무 | 🧑‍💼 사람이 수행하는 업무 |
| --- | --- |
| 공개 공시·문서 내용 정리 | 원본 자료의 사실관계 확인 |
| 재무비율 계산 및 비교 | 회계연도·금액·분석 기준 확정 |
| 기업의 강점·위험요인 및 실사 질문 제안 | 현장실사 및 증빙 검증 |
| 검토보고서 초안 작성 | 최종 보고서 수정·판단 |

### 🛡️ 신뢰성을 위한 핵심 설계

<table>
<tr>
<td align="center" width="33%"><h2>🏛️</h2><b>공식 근거</b><br><br>DART 원문과 한국은행 통계 활용, 기업·회계연도·공시 출처 확인</td>
<td align="center" width="33%"><h2>🔄</h2><b>장애 대응</b><br><br>Gemini 장애 시 독립 무료 예비 AI(Groq)로 조건부 전환</td>
<td align="center" width="33%"><h2>🧑‍⚖️</h2><b>인간 중심</b><br><br>미확인 정보는 추정하지 않고 원문·증빙 확인을 안내</td>
</tr>
</table>

AI는 최종 신용등급이나 보증 승인 여부를 결정하지 않습니다. 발췌 자료를 이용한 분석은 그 범위를 별도로 표시합니다.

## 4. 팀 역할과 개발 과정

| 담당 | 역할 | 주요 기여 |
| --- | --- | --- |
| 💻 **김서현 (A)** | 웹서비스·전체 통합 | UI, DART·DB 연동, 기능 통합, 배포, 모바일 개선 및 장애 대응 |
| 📊 **박채영 (B)** | 재무분석 | 4대 재무비율, 5종 위험요인, PDF 재무제표 탐색 및 검증 |
| 📝 **김수정 (C)** | 기업분석·보고서 | 5개 평가기준, 검증사항 및 실사 질문, 보고서 4종 출력 구현 |

각 담당자의 기능을 통합하고 실제 기업자료로 검증했습니다. 외부 시연에서 발생한 오류와 사용성 문제도 수정·재검증했습니다.

| Read | For |
| --- | --- |
| [통합 대시보드](docs/TEAM_IMPLEMENTATION_DASHBOARD_2026-11-29.md) | 팀별 기여 및 통합 현황 |
| [업무일지](docs/personal-work/README.md) | 개인별 업무일지 |
| [회의 기록](docs/meetings/KAKAO_DISCUSSIONS_2026-11-05_TO_12-02.md) | 회의·의사결정 |

## 5. 사용자 피드백과 개발 성과

**실사용자 의견을 반영해 개선했습니다.**

| 💬 사용자 피드백·오류 | ✅ 개선 결과 |
| --- | --- |
| 동종업계 비교자료 필요 | 한국은행 공식 업종 평균과 차이 표시 |
| 모바일 화면 불편·기업분석 버튼 미노출 | 가로 진행표·카드형 화면·순차적 단계 이동 |
| DART 연결 및 공시 원문 오류 | 공식 API 대체 연결·기업명 및 공시 본문 검증 |
| 연결 재무자료가 없는 기업 | 동일 연도 별도 재무제표 조건부 자동 조회 |
| Gemini 서버 오류 반복 | Groq 무료 예비 AI 도입 |
| 업종코드만 표시 | 전체 3~5자리 KSIC 명칭 지원 |

### 🏆 주요 성과 — 2026-12-10 기준

<div align="center">
<table>
<tr>
<td align="center" width="33%"><h2>152개</h2>단위 테스트<br><b>152개 통과</b></td>
<td align="center" width="33%"><h2>3종</h2>모바일 브라우저 검사<br><b>3종 화면 크기 통과</b></td>
<td align="center" width="33%"><h2>8개</h2>실제 재무비율 원본 대조<br><b>2개 기업, 8개 비율 값 일치</b></td>
</tr>
<tr>
<td align="center"><h2>128개</h2>공식 업종 평균 자료<br><b>128개 업종 통계표</b></td>
<td align="center"><h2>1,940개</h2>산업분류 명칭<br><b>1,940개 업종코드</b></td>
<td align="center"><h2>✅</h2>예비 AI 실제 연결<br><b>사용자 최소 호출 성공 확인</b></td>
</tr>
</table>
</div>

| Read | For |
| --- | --- |
| [GitHub Actions](https://github.com/shk4065/HYU-AI-Credit-Analysis/actions/runs/48549479032) | 최종 자동검사 결과 |
| [홍보 기록](docs/PROMOTION.md) | 사용자 피드백·홍보 |
| [개발 기록](docs/ERRORS.md) | 오류 해결 및 개발 기록 |

> [!NOTE]
> **프로젝트의 의미:** 기업자료 준비부터 보고서 작성까지 분리되어 있던 업무를 하나의 서비스로 연결하고, 실제 외부 사용자 피드백으로 개선했습니다. 교육용 시제품으로서 모든 기업자료의 완전 자동 분석이나 무중단 서비스를 보장하지 않으며, 최종 심사 판단은 사람이 수행합니다.

---

## Acknowledgments

이 프로젝트는 2026학년도 2학기 한양대학교 산업융합학부
「인간-인공지능협업제품서비스설계」 수업(담당 교수 정철현 (inbass@hanyang.ac.kr))의
팀 프로젝트 결과물입니다.

### 저작자

| 이름 | 소속 학과 | 이메일 |
| --- | --- | --- |
| 김수정 | 산업융합학부 정보공학과 | see4327@hanyang.ac.kr |
| 박채영 | 산업융합학부 정보공학과 | chaeng0714@hanyang.ac.kr |
| 김서현 | 산업융합학부 정보공학과 | shk4065@hanyang.ac.kr |

### 라이선스

이 프로젝트는 [MIT License](./LICENSE)에 따라 배포됩니다.

팀이 저작권을 보유한 소프트웨어에 적용되며, 외부 라이브러리·공시·통계·기타 제3자 자료는 각각의 저작권과 이용 조건을 따릅니다.

---

## 부록 · 상세 기술 및 검증 자료

아래 내용은 발표 중 질문이 있거나 기술·개발 근거를 확인할 때 펼쳐볼 수 있습니다.

<details>
<summary><strong>1. DART 공식 공시·재무정보·업종 비교 상세</strong></summary>

#### 공개 DART 데이터 및 공시 원문 연계

- 기업명 또는 종목코드로 검색하고 DART 고유번호, 정식 법인명, 공식 종목명·약칭 및 종목코드를 교차 확인합니다. 상장명과 법인명이 다른 기업도 확인된 신원을 기준으로 연결하며, 모호한 기업을 임의로 확정하지 않습니다.
- 제11차 한국표준산업분류의 **3자리 234개, 4자리 501개, 5자리 1,205개(총 1,940개)** 명칭을 지원합니다. 코드만 저장된 기존 표시도 변환하며, 수동 입력값과 충돌하는 값을 덮어쓰지 않습니다. [분류표 출처](data/KSIC_PARENT_SOURCE.md)
- 회사개황·재무제표·사업보고서 목록은 공식 Open DART API를 사용하고, 직접 연결에 어려움이 있을 때 제한된 Supabase 중계 경로를 활용합니다. 사업보고서 원문 ZIP은 별도의 무료 Render 바이너리 중계를 사용해 인코딩 오류를 줄입니다.
- 기업분석 실행 시 같은 기업·회계기간의 사업보고서 본문을 가져옵니다. 첨부정정만 존재하는 공시는 해당 기간 최신 본문을 확인하고, 실제 본문 접수번호 및 정정 첨부 확인 링크를 구분합니다. 본문 기재정정을 임의로 이전 버전으로 바꾸지 않습니다.
- DART 공식 조회가 실패하면 원문이 없는 상태에서 분석을 꾸며내지 않고, 재시도·허가된 파일 입력·직접 확인한 금액 입력 등의 경로를 안내합니다.

#### 재무비율과 공식 업종 평균 비교

재무비율 계산 후 기업의 4대 지표와 한국은행 공식 업종 평균, 평균 대비 차이(%p)를 같은 화면에 표시합니다. 기업분석 단계로 이동해도 확인할 수 있습니다.

- 2025년 한국은행 「기업경영분석」 책자형 통계편에서 **128개 업종 종합표**의 비율과 원문 쪽수를 추출해 내장했습니다. 일치하는 공식 책자 값을 우선 이용하여 불필요한 실시간 조회를 줄입니다.
- 필요한 경우 '공식 평균 재조회'를 통해 ECOS 외부 통계를 요청합니다. 외부 ECOS 조회는 운영자의 무료 `ECOS_API_KEY` 설정이 필요합니다. 자료가 없는 경우 평균을 임의로 생성하지 않습니다.
- 비교 업종 검색·변경 및 DART 기본 업종 복귀를 지원합니다. 비교용 업종 변경은 실제 기업 업종이나 기존 분석 데이터를 수정하지 않습니다. 2025년 공식 내장 통계의 범위 내에서 사용합니다.
- DART 개별 비교기업 및 수동 비교는 별도 선택 메뉴로 제공하며 공식 업종 평균과 구분합니다.
- 공식 DART 연결재무제표 데이터 없음(013)인 경우 동일 기업·회계연도의 별도재무제표를 한 차례 조회하고 실제 기준을 표시합니다. 다른 오류에서는 기준을 바꾸지 않으며 사용자가 금액을 확인한 후 계산합니다.
- 유동자산·유동부채 계정 선택은 정확한 IFRS 계정 ID와 동일 기업·회계연도·재무제표 기준 검증을 우선하며, 원본이 누락되거나 모호하면 임의의 0으로 채우지 않습니다.

한국은행 모집단·집계 업종 및 개별 기업의 연결/별도 재무제표 기준이 서로 다를 수 있으므로 비교값은 참고 지표입니다. [공식 통계 원문](https://www.bok.or.kr/portal/bbs/P0000599/view.do?menuNo=200455&nttId=11065774) · [ECOS 설정·자료 범위](docs/BOK_ECOS_SETUP.md)

</details>

<details>
<summary><strong>2. Gemini + Groq 장애 대응 및 AI 분석 범위</strong></summary>

#### Gemini + Groq 이중 AI 엔진

```mermaid
flowchart TD
    S["선택한 공시·문서 + 검증된 재무 결과"] --> G["기본 엔진: Gemini"]
    G -->|"정상 응답"| V["응답 형식·근거 확인"]
    G -->|"공급자 장애 및 예비 엔진 사용 조건 충족"| Q["독립 예비 엔진: Groq GPT-OSS 120B"]
    Q -->|"정상 응답"| V
    Q -->|"호출 실패 또는 무료 한도 초과"| L["기존 결과 보존 · 제한 분석 선택"]
    G -->|"예비 엔진 미설정·사용 불가"| L
    V --> R["기업분석 결과 · 현장실사 · 보고서"]
    L --> M["명시적인 원문 기반 제한 분석 또는 재시도"]
```

| 구분 | 기본 엔진 | 독립 예비 엔진 |
| --- | --- | --- |
| 공급자 | Google Gemini | Groq |
| 사용 시점 | 정상 분석 | 서버 장애(503 등), 호출 제한, 연결·시간 초과 등 대상 오류 |
| 사용 모델 | 운영 설정 Gemini 모델 | `openai/gpt-oss-120b` |
| 자료 범위 | 선택한 사업내용·문서 | 무료 한도에 맞춘 핵심 원문 발췌 및 재무비율 |
| 운영 방식 | 제한된 재시도·대체 경로 | 선택 설정, 무료 요금제 한도 내 호출 |

- Gemini가 정상일 때는 예비 엔진을 호출하지 않습니다. 인증 오류·잘못된 요청·안전 차단을 피하기 위한 무조건 전환은 하지 않습니다.
- 공개 DART 비로그인 기업분석은 사전 안내 후 장애 시 자동 전환합니다. 다른 입력자료·로그인 자료 및 종합 검토의견/실사 기록의 Groq 전송은 별도 동의 조건을 적용합니다.
- 성공한 분석에는 실제 사용 모델 및 자료 범위를 표시합니다. 예비 엔진 원문은 최대 2,800자로 선별되므로 기본 엔진과 분석 품질이 다를 수 있습니다.
- 두 엔진이 실패하면 기존 성공 결과를 보존합니다. 사용자가 선택한 원문 규칙 기반 제한 분석은 생성형 AI 성공 결과와 명확히 구분합니다.
- Groq는 별도 무료 한도가 있는 외부 API입니다. **유료 OpenAI API를 사용하지 않으며**, 운영자가 Groq Free Plan을 유지해야 합니다. 무료 한도 초과나 외부 장애 가능성은 남습니다.

[무료 예비 AI 설정 및 사용 조건](docs/AI_BACKUP_SETUP.md)

</details>

<details>
<summary><strong>3. 모바일 화면·이용 방법·로그인 및 비로그인 운영</strong></summary>

#### 모바일 사용성과 서비스 운영

- 화면 상단에 **기업자료 → 재무·기업 → 현장실사 → 보고서**의 4단계 고정 가로 화살표 진행표를 제공합니다. 현재 기업명, 진행 상태 및 다음 작업을 표시합니다.
- 재무분석을 완료한 이후에만 기업분석을 진행하며, DART 기업의 'AI 기업분석 실행'에서 공시 목록·원문 준비와 AI 분석을 연결합니다. 화면 표시 전에 불필요한 네트워크 호출을 하지 않도록 개선했습니다.
- 위험요인·추가 확인사항·기업 평가·현장실사 질문·보고서 편집을 읽기 쉬운 카드로 정리했습니다.
- **비로그인 체험:** 회원가입 없이 사용하고 기업자료·분석 결과를 서비스 DB에 저장하지 않습니다. 세션 유지와 외부 AI API 전송은 별개의 사항입니다.
- **로그인 사용:** Supabase Auth 및 계정별 접근 제어(RLS)를 이용해 기업·분석·실사 기록을 저장하고 재조회합니다.

**파일 입력의 한계:** 4개 입력 형식 모두 텍스트 추출을 지원하지만 표 위치 기반 재무금액 후보 자동 추출은 PDF 전용입니다. 스캔 이미지 OCR은 지원하지 않으며, 재무 수치는 원문 대조 후 확정해야 합니다.

#### 실제 서비스 이용 방법

**[AI 기업진단 웹앱 이용하기](https://hyu-ai-credit-analysis.streamlit.app/)**

1. **시작:** 비로그인 체험 또는 로그인을 선택합니다.
2. **기업 선택:** 'DART 기업 바로 체험'에서 기업을 검색하거나 공개·이용 허가된 PDF·DOCX·HWPX·TXT 자료를 입력합니다.
3. **재무분석:** DART에서 가져온 전기·당기 금액 또는 직접 확인한 수치를 원문과 대조합니다. 재무비율 계산 후 공식 업종 평균과 차이를 확인합니다.
4. **기업분석:** '다음 단계: ② 기업분석'에서 AI 기업분석 실행 버튼을 누릅니다. DART 원문을 이용할 경우 동일 기업·회계연도의 공시를 확인합니다. 필요하면 분석 자료·공시 선택 및 AI 연결 진단을 이용합니다.
5. **현장실사:** AI가 제안한 질문·근거를 검토하고 확인 결과·메모를 기록합니다. 미확인 항목은 그대로 남깁니다.
6. **보고서:** 종합 검토의견 및 보고서 초안을 확인·수정한 뒤 원하는 형식으로 다운로드합니다.

> DART·Gemini·Groq 등 외부 서비스 응답에 따라 지연되거나 실패할 수 있습니다. 공시의 실제 수치와 AI 해석을 확인하고 공개 자료 또는 이용 허가된 자료만 사용해 주세요.

[상세 사용법](docs/README_DETAILED_GUIDE.md) · [비로그인 체험 안내](docs/DEMO_TEST_GUIDE.md)

</details>

<details>
<summary><strong>4. 팀별 실제 기여 및 개발·오류 검증 상세</strong></summary>

#### 팀원별 상세 기여

| 담당 | 핵심 역할 | 주요 기여 |
| --- | --- | --- |
| **A · 김서현** | 전체 화면·기능 통합 | Streamlit UI, 자료 입력·DART 연결, 인증·Supabase, 현장실사·보고서 연동, 배포, 사용자 피드백 대응, 운영 장애 복구 및 모바일 QA |
| **B · 박채영** | 재무분석 | 재무비율 4종, 재무 위험요인 5종, PDF 재무제표 탐색·금액/연도 추출, 가상 PDF 자동 테스트 19개 통과 보고 |
| **C · 김수정** | 기업분석 품질·보고서 | 평가기준 5개, 사업 위험과 자료 검증 분리, 현장실사 질문·실제 기업 결과 검토, 보고서 4종 출력 기능 최초 구현 |

A가 B·C 함수의 입출력 구조와 화면을 통합하고, 각 담당자의 구현·검증 결과를 하나의 서비스에 연결했습니다. **12월 10일 장애 대응 및 후속 UI/API/데이터 검증 개선은 A의 통합 작업**으로 구분하고, 팀원별 최초 기여와 개인 원본 일지를 유지합니다.

[팀 역할 및 기여](docs/TEAM.md) · [통합 구현 대시보드](docs/TEAM_IMPLEMENTATION_DASHBOARD_2026-11-29.md) · [회의 및 의사결정 기록](docs/meetings/KAKAO_DISCUSSIONS_2026-11-05_TO_12-02.md) · [개인별 업무일지](docs/personal-work/README.md)

#### 오류 대응과 회귀검증

실제 사용자 시연 중 발견한 오류를 원인 분석 → 수정 → 회귀검사 → 배포 반영의 과정으로 기록했습니다.

| 문제 또는 고민 | 개선 내용 |
| --- | --- |
| DART 기업 검색 지연, TLS 오류, 공시 ZIP 중계 인코딩 실패 | 비차단 검색·TLS 호환·제한된 SQL/HTTPS 중계, 바이너리 안전 다운로드 |
| 기업분석 버튼 미노출 및 단계 혼란 | 불필요한 자동 조회 제거, 재무분석 완료 후 C 진행, 원문 준비·AI 실행 연결 |
| 모바일 진행표 글자 겹침 | 실제 Chromium DOM·마진 측정, 가로 화살표 및 단계별 접근 제어 |
| Gemini HTTP 503 반복 | 제한된 재시도, 다른 Gemini 모델·native 호출 검토 후 독립적인 Groq 무료 엔진 도입 |
| HL만도 공식 법인명 불일치 | 공식 종목명·고유번호·종목코드 교차 확인으로 일반화 |
| 지니언스 DART 원문 없음 | 첨부정정/본문정정 구분, 동일 기업·기간의 실제 본문 확인 |
| NHN KCP 업종코드 661만 표시 | KSIC 3/4자리 명칭 735개 추가, 1,940개 코드 지원 |
| PDF 금액 및 유동자산·부채 계정 혼동 | 원문 후보·회계연도·IFRS ID·기준 검증, 사용자 확인 |
| 보고서 PDF/HWPX 열기 오류 | 한글 폰트·줄바꿈·HWPX 생성 개선, 실패 시 초안 보존 |

#### 검증 현황 — 2026-12-10 기준

| 항목 | 확인 결과 | 검증 범위 |
| --- | --- | --- |
| 단위 테스트 | **152개 통과** | 최종 기능 커밋의 지정 테스트 모음 |
| 모바일 브라우저 검사 | **360×640 / 390×844 / 412×915 통과** | Streamlit 테스트 fixture에서 Chromium 레이아웃·이동 검사 |
| 재무 원본 대조 | 제이브이엠(2024)·루닛(2025) 각각 4대 지표 4/4 일치 | 검증한 8개 비율 값에 한정 |
| DART 원문 중계 | 설정 후 사용자 정상 작동 보고 | 전체 기업·공시 ZIP의 실제 호출은 미검증 |
| Groq 실제 연결 | 앱 내 최소 호출 성공 사용자 확인 | 장문 기업분석·종합의견 전체 경로·무료 한도는 추가 검증 필요 |
| 최신 기능 | GitHub 운영 브랜치 반영 | 개별 오류 사례 및 실제 배포 환경의 전체 시연 성공과는 구분 |

**[최종 GitHub Actions 검사 결과](https://github.com/shk4065/HYU-AI-Credit-Analysis/actions/runs/48549479032)** · [기능 검증 기준 커밋](https://github.com/shk4065/HYU-AI-Credit-Analysis/commit/7f7dfa8aa960e505b2e704b079cbd73c37316baa)

자동 테스트 결과가 모든 PDF의 100% 추출 정확도나 외부 서비스 무중단 운영을 의미하지 않습니다. 실제 운영 화면 및 표본별 공시 원문 확인을 별도로 관리합니다.

[12/10 A 개인 업무일지](docs/personal-work/A_김서현/2026-12-10.md) · [전체 개발일지](docs/PROGRESS.md) · [오류·해결 기록](docs/ERRORS.md) · [재무 원본 검증](docs/FINANCIAL_SOURCE_VERIFICATION_2026-11-29.md)

</details>

<details>
<summary><strong>5. 외부 홍보·사용자 피드백 및 남은 한계</strong></summary>

#### 홍보 및 피드백 세부 기록

Streamlit Community Cloud에 웹서비스를 공개하고, 체험 가이드와 설문을 통해 이용자 의견을 수집했습니다.

**홍보 활동(게시자 보고 기준):**
- 12/03: [에브리타임 홍보게시판](https://everytime.kr/union-board/5/7064233)
- 12/09: SYDE 쇼케이스, 커리어리 커뮤니티, 네이버 카페 ‘독취사’ — [채널별 활동 기록](docs/PROMOTION.md)

| 사용자 피드백 | 반영한 개선 |
| --- | --- |
| 섹션 간격이 좁고 메뉴·정보가 작음 | 공통 모바일 디자인, 카드, 고정 진행표 |
| 같은 기업군 대비 재무 비교자료 필요 | 한국은행 공식 업종 평균 및 개별 비교기업 |
| 기업분석 버튼이 보이지 않고 오래 걸림 | B→C 순차 진행, 명시적 원문 조회 및 AI 실행 |
| 기업분석 서버 오류 및 재시도 | 독립 무료 Groq 예비 AI, 기존 분석 결과 보호 |
| 업종·설립일 미입력, 기업명·업종코드 표시 문제 | 공식 DART 기업개황 확인, 산업분류 명칭 보완 |

**피드백 → 문제 확인 → 개선 → 검사 → 기록**을 반복했습니다. 확인되지 않은 체험자 수, 설문 응답 건수, 평균 점수 및 성공률은 임의로 기재하지 않습니다.

[홍보 및 피드백 기록](docs/PROMOTION.md) · [설문 참여](https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform) · [GitHub 개선 의견](https://github.com/shk4065/HYU-AI-Credit-Analysis/issues/new/choose)

#### 운영상 한계 및 후속 검증

기업자료 준비부터 재무분석·기업분석·현장실사·보고서 출력까지 연결한 웹서비스를 구현했습니다. 외부 사용자 피드백을 바탕으로 실제 공시 연계, 독립 예비 AI, 모바일 화면과 자료 검증을 개선했습니다.

- **원본 검증:** 문서 양식에 따라 수치 추출이 불완전할 수 있습니다. 원문, 회계연도, 연결/별도 기준, 사업 내용과 근거를 대조해야 합니다.
- **외부 서비스 한계:** DART 연결, 무료 Render 콜드스타트, Gemini/Groq 응답 및 무료 한도는 제어할 수 없는 요인입니다. 예비 엔진의 발췌 분석은 전체 공시 검토를 대신하지 않습니다.
- **운영 검증:** 실제 로그인·비로그인 전체 시연, 두 계정의 종단 간 격리, 실제 공시 ZIP·보고서 다운로드·예비 엔진 자동 전환은 추가 검증 대상입니다.
- **교육용 시제품:** 신용보증기금의 공식 서비스가 아닙니다. 허가되지 않은 비공개 기업자료나 개인정보는 입력하지 마세요. AI 분석 시 선택한 텍스트가 외부 AI 제공자에게 전달될 수 있습니다.

최종 신용평가나 보증 결정은 사람이 수행해야 합니다.

</details>

### 🧰 기술 스택

| 구성 | 사용 기술 |
| --- | --- |
| 개발 언어·화면 | Python 3.12 / Streamlit 1.68.0 |
| 문서 처리 및 재무분석 | PyMuPDF / pandas / openpyxl / python-docx / python-hwpx / fpdf2 |
| AI 분석 | Google Gemini API / Groq GPT-OSS (OpenAI 호환 SDK) |
| 공식 데이터 | Open DART / 한국은행 기업경영분석·ECOS / KSIC |
| 로그인·데이터 저장 | Supabase Auth / PostgreSQL / RLS |
| 공시 연결 보완 | Supabase pg_net·Edge Functions / Render Python HTTPS 중계 |
| 배포·품질 검증 | Streamlit Community Cloud / GitHub Actions / Playwright·Chromium |

<details>
<summary><strong>개발자용 실행 및 설정 안내</strong></summary>

```bash
git clone https://github.com/shk4065/HYU-AI-Credit-Analysis.git
cd HYU-AI-Credit-Analysis
python -m pip install -r requirements.txt
streamlit run main.py
```

실제 기능 사용에는 Gemini·DART·Supabase 등의 운영 설정이 필요합니다. ECOS 외부 조회와 Groq 예비 엔진은 별도 선택 설정입니다. Groq 무료 계정은 [설정 문서](docs/AI_BACKUP_SETUP.md)에 따라 `GROQ_API_KEY`와 선택 모델을 Streamlit Secrets에 등록합니다. API 키나 인증 정보를 공개 저장소·로그에 업로드하지 마세요. 무료 계정의 사용량 제한을 확인하고, 과제 종료 후 필요 없어진 키는 폐기합니다.

| Read | For |
| --- | --- |
| [상세 사용법·DART·보안·로컬 실행 가이드](docs/README_DETAILED_GUIDE.md) | 세부 설정 및 기존 개발 참고자료 |
| [체험 안내](docs/DEMO_TEST_GUIDE.md) | 비로그인 체험 동선 |
| [공식 통계 설정](docs/BOK_ECOS_SETUP.md) / [KSIC 출처](data/KSIC_PARENT_SOURCE.md) | 공식 업종 평균 및 업종코드 |
| [무료 예비 AI 설정](docs/AI_BACKUP_SETUP.md) | Groq 등록과 제한 사항 |
| [팀 역할](docs/TEAM.md) / [통합 대시보드](docs/TEAM_IMPLEMENTATION_DASHBOARD_2026-11-29.md) | 팀원별 실제 기여 |
| [회의록](docs/MEETING.md) / [카카오톡 논의](docs/meetings/KAKAO_DISCUSSIONS_2026-11-05_TO_12-02.md) | 아이디어·분담·변경 |
| [개인일지](docs/personal-work/README.md) / [전체 개발일지](docs/PROGRESS.md) | 개발 과정 |
| [오류 추적](docs/ERRORS.md) / [재무 원본 검증](docs/FINANCIAL_SOURCE_VERIFICATION_2026-11-29.md) | 오류 대응 및 검증 |
| [홍보·설문 피드백](docs/PROMOTION.md) / [보안·운영 점검](docs/RELEASE_SECURITY_OPERATIONS_2026-11-29.md) | 공개·외부 체험 및 한계 |

</details>

---

<div align="center">

**[웹앱 체험하기](https://hyu-ai-credit-analysis.streamlit.app/)** · [사용자 설문](https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform) · [GitHub 개선 의견](https://github.com/shk4065/HYU-AI-Credit-Analysis/issues/new/choose)

<sub>한양대학교 2026학년도 2학기 팀 프로젝트 · 신용보증기금의 공식 서비스가 아닌 교육용 시제품 · AI는 최종 보증심사를 대체하지 않습니다.</sub>

<img width="100%" src="https://capsule-render.vercel.app/api?type=waving&height=120&section=footer&color=0:0B1F4D,50:1D4ED8,100:22D3EE" alt="" />

</div>
