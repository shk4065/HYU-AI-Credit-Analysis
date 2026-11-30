# AI 기업진단 지원 서비스 · 홍보용 공유 패키지

> 2026-11-29 작성 · **외부 게시 이전의 홍보 원고**입니다. 실제 게시 여부와 반응은 [홍보 기록](PROMOTION.md)에 증빙과 함께 기록합니다.

## 방문자가 먼저 확인할 링크

- **웹앱 체험(게스트 지원):** https://hyu-ai-credit-analysis.streamlit.app/
- **GitHub 소스·개발 과정:** https://github.com/shk4065/HYU-AI-Credit-Analysis
- **익명 사용성 설문:** https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform
- **문제 제보:** https://github.com/shk4065/HYU-AI-Credit-Analysis/issues/new/choose
- **체험 방법:** [DEMO_TEST_GUIDE.md](DEMO_TEST_GUIDE.md)

## 1. 디스콰이엇용 소개글

**제목 제안:** PDF로 기업정보를 확인하고 재무·사업 분석부터 검토보고서 초안까지 연결하는 AI 기업진단 웹앱

대학교 팀 프로젝트에서 Python, Streamlit, Supabase, Gemini를 활용한 기업진단 보조 웹서비스를 만들었습니다. 회사 사업보고서 등의 PDF를 올리면 기업정보와 재무금액의 후보를 추출하고, 사람이 원문을 확인한 뒤 주요 재무비율을 계산합니다. 이후 AI 기업분석·현장실사 확인 질문·검토보고서 초안까지 한 흐름으로 이어집니다.

- **문제:** 기업자료를 읽고 핵심 정보·수치·추가 확인사항을 따로 정리하는 작업의 반복
- **해결 방식:** PDF 업로드 → 재무/기업분석 → 현장실사 질문 → 보고서 수정·TXT 출력
- **개발 과정의 어려움:** DART PDF의 표/줄바꿈 때문에 금액·직원 수 추출이 실패한 문제, 로그인 사용자 데이터 격리, AI의 미검증 정보 구분
- **현재 한계:** AI는 담당자의 검토를 대체하지 않으며 다양한 PDF 구조에서 추출값은 원문 재확인이 필요합니다.

별도 가입 없이 게스트 체험이 가능하고, 비로그인 체험 자료는 DB에 저장하지 않도록 구성했습니다. 직접 써보시고 이해하기 어려운 부분을 익명 설문이나 GitHub Issue로 알려주시면 개선에 활용하겠습니다. 도움이 되셨다면 자발적인 GitHub Star도 감사하겠습니다.

웹앱: https://hyu-ai-credit-analysis.streamlit.app/
GitHub: https://github.com/shk4065/HYU-AI-Credit-Analysis
설문: https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform

## 2. GeekNews Show GN용 소개글

**제목 제안:** Show GN: PDF 재무표 추출과 Gemini 기업분석을 연동한 Streamlit 기업진단 앱

3인 대학 팀 프로젝트로 Python/Streamlit, PyMuPDF, Gemini, Supabase를 연결해 기업자료 PDF 업로드부터 재무분석·사업분석·현장실사 질문·보고서 출력까지 구현했습니다.

기술적으로 흥미로웠던 문제는 **공시 PDF의 텍스트 순서가 눈으로 보는 표와 다르다는 점**이었습니다. 직원 합계가 여러 행으로 분리되거나 재무표의 열 구조가 깨지는 현상을 겪어 출처·회계연도·기업명 검증과 사용자 원본 확인 단계를 추가했습니다. 또 게스트는 저장하지 않고 로그인 사용자만 계정별 RLS로 결과에 접근하도록 분리했습니다.

이 프로젝트는 신용평가·보증심사 자동결정기가 아니라 교육용 업무 보조 시제품입니다. 코드와 구현 과정, 오류 해결 기록을 공개했으며 비로그인 체험 및 GitHub Issue 피드백을 받고 있습니다. PDF 추출 안정성, 결과 근거 표현, 사용자 흐름에 대한 의견을 부탁드립니다.

GitHub: https://github.com/shk4065/HYU-AI-Credit-Analysis
웹앱: https://hyu-ai-credit-analysis.streamlit.app/

## 3. 에브리타임·학과 커뮤니티용 소개글

**제목 제안:** 대학 팀 프로젝트 AI 웹앱 체험해 주실 분을 찾습니다 (익명 설문 3분)

대학 팀 프로젝트로 **PDF 기업자료를 분석하고 검토보고서 초안을 만드는 AI 웹앱**을 만들었습니다.

로그인 없이도 체험할 수 있고, PDF 업로드 → 재무분석 → 기업분석 AI → 현장실사 질문 → 보고서 다운로드 기능을 사용해 볼 수 있습니다.

서비스가 이해하기 쉬운지, 오류가 발생하는지 솔직한 의견을 받고 싶습니다. 약 3분 정도의 익명 설문입니다.

- 체험: https://hyu-ai-credit-analysis.streamlit.app/
- 설문: https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform
- 개발 기록: https://github.com/shk4065/HYU-AI-Credit-Analysis

학교 커뮤니티 게시판별 홍보 규정을 확인한 뒤 올려 주세요.

## 4. 지인에게 보내는 짧은 메시지 (B 담당)

이번에 대학 팀 프로젝트로 AI 기업진단 웹서비스를 만들었는데, 사용해 보고 간단한 설문에 참여해 주실 수 있을까요? 로그인 없이 체험할 수 있고, PDF 업로드부터 AI 기업분석·보고서 출력까지 가능합니다. 불편했던 점도 솔직히 말씀해 주시면 큰 도움이 됩니다.

체험: https://hyu-ai-credit-analysis.streamlit.app/
익명 설문: https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform

## 5. GitHub 검색·공유 설정 권장값 (직접 설정 필요)

- 저장소 **Description**: `PDF 기반 AI 기업진단 웹앱 | 재무·기업 분석, 현장실사 질문, 검토보고서 초안 (Streamlit·Gemini·Supabase)`
- **Website/Homepage**: `https://hyu-ai-credit-analysis.streamlit.app/`
- **Topics** (개별 입력): `python`, `streamlit`, `supabase`, `gemini`, `artificial-intelligence`, `financial-analysis`, `fintech`, `pdf-extraction`, `business-analysis`, `document-analysis`
- 저장소 **About → 톱니바퀴**에서 설명/웹사이트/Topics 설정
- GitHub 프로필에서 **Customize your pins**로 프로젝트 고정
- 저장소 **Settings → General → Social preview**에서 별도 제공된 배너 이미지 등록
- 홍보 게시물의 실제 URL·게시 시각·반응은 [PROMOTION.md](PROMOTION.md)에 기재

## 공개 시 주의사항

**공식 신용보증기금 또는 금융기관 서비스가 아닌 대학 수업용 시제품**입니다. 실제 보증 판단/신용등급을 자동 결정하지 않습니다. **비공개 고객자료, 개인정보, 미공개 사업계획서**는 업로드하지 말고 공개·가상·사용 허가된 문서만 이용하세요. Star/설문은 자발적인 참여입니다. 실제 게시 실적·체험자 수·피드백 수를 추정해 쓰지 마세요.


## 2026-11-30 — 핵심 기능 중심 홍보 원고 (A 작성, 외부 게시 전)

> 과제 홍보 이미지 및 게시글의 기존 B 담당 제작 작업을 A가 맡아 새 원고를 작성했습니다. 외부 게시 및 반응 수집은 별도로 진행·기록합니다. 소셜용 세로형 홍보 이미지를 제작·수정했으며, 대화 중 생성된 이미지는 별도 파일로 사용자에게 제공됩니다. 저장소 이미지 게시·업로드 또는 SNS 발행은 아직 수행하지 않았습니다.

### 커뮤니티·SNS용 본문

**제목: 기업자료 분석부터 검토보고서 초안까지, AI 기업진단 웹앱을 체험해 주세요!**

대학교 팀 프로젝트로 **AI 기업진단 지원 서비스**를 만들었습니다. 기업의 사업·재무 자료를 확인하고, 핵심 재무비율과 AI 기업분석, 현장실사 질문, 검토보고서 초안까지 한 흐름으로 정리하는 웹앱입니다.

매출액 증가율·영업이익률·부채비율·유동비율을 계산하고, 제품·서비스·사업모델·기술·시장·성장 가능성을 분석합니다. 분석 결과를 바탕으로 **위험요인과 현장실사 질문을 정리하고 검토보고서 초안까지 작성**할 수 있습니다.

**회원가입 없이 체험 가능**합니다. 서비스 이용 중 이해하기 어려웠던 부분이나 개선 의견을 알려주시면 프로젝트를 보완하는 데 활용하겠습니다. GitHub에 코드와 개발 과정도 공개했습니다.

- **체험:** https://hyu-ai-credit-analysis.streamlit.app/
- **프로젝트·소스:** https://github.com/shk4065/HYU-AI-Credit-Analysis
- **익명 만족도 설문:** https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform

*교육용 대학 팀 프로젝트이며 금융기관의 공식 서비스가 아닙니다. AI 출력은 참고용으로 원문 검증이 필요하고, 실제 신용등급·보증 승인 여부를 결정하지 않습니다. 비공개 기업자료·개인정보는 업로드하지 말고 공개·가상·이용 허가된 자료만 사용해 주세요.*

### 지인·단체채팅용 짧은 소개

대학 팀 프로젝트로 **AI 기업진단 웹앱**을 만들었습니다! 기업의 재무비율과 사업내용을 분석하고, 위험요인·현장실사 질문·검토보고서 초안까지 정리할 수 있습니다. **회원가입 없이 체험**하실 수 있어요.

잠깐 사용해 보시고 이해하기 어려웠던 점이나 개선 의견을 익명 설문으로 알려주시면 감사하겠습니다. 공개·가상 자료만 사용해 주세요. (금융기관 공식 서비스가 아닌 교육용 시제품입니다.)

체험: https://hyu-ai-credit-analysis.streamlit.app/
설문: https://docs.google.com/forms/d/e/1FAIpQLSdG0NE7hLhXaCvCUYt9lK03_gVVpl8g2ePHFdHeF7WpxAtgcA/viewform

### 홍보 시 유의사항

- 기능이 교육용 보조·검토자료 초안임을 명확히 안내하고, 신용평가/보증심사 자동 결정 서비스로 과장하지 않습니다.
- 외부 공개 전 이미지 내 한글·앱 주소를 사용자 눈으로 확인합니다.
- 실제 게시가 완료되면 채널·일시·게시 URL/비식별 증빙·피드백을 PROMOTION.md에 기록합니다. 게시 전 문안 제작을 실제 홍보 성과로 기재하지 않습니다.

### 2026-11-30 최종 홍보 방향 수정

- 사용자 의견에 따라 'DART 또는 PDF 중 선택'이라는 시작 방식 설명을 홍보 이미지와 게시글에서 제외하고 **재무분석 → AI 기업분석 → 현장실사 질문 → 검토보고서 초안**이라는 실제 제공 기능에 집중.
- 수정된 이미지와 본문은 아직 외부 채널에 게시하지 않았으며, 게시 URL과 피드백은 실제 실행 후 별도 기록 예정.
