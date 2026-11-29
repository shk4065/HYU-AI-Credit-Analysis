# 2026-11-29 — Supabase 유출 비밀번호 차단 및 보고서 품질 경고 확인

## 1. Supabase Auth 비밀번호 보호 (운영 프로젝트 실제 조회)

- 프로젝트: `HYU-AI-Credit-Analysis`, 상태 `ACTIVE_HEALTHY`.
- Supabase **Security Advisor**를 직접 조회: `auth_leaked_password_protection` / `Leaked Password Protection Disabled`, 등급 `WARN`. **현재 비활성화 상태 확인**.
- [Supabase 공식 비밀번호 정책 문서](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection): 유출된 비밀번호를 거절하는 기능은 HaveIBeenPwned의 Pwned Passwords를 이용하며, **Supabase Pro 이상 요금제에서 지원**.
- 현재 사용 가능한 Supabase 연결 도구로는 프로젝트의 실제 **조직 요금제(Free/Pro)를 확인할 수 없음**. 무료 요금제라면 해당 토글이 보이지 않거나 사용 불가할 수 있으며, Security Advisor의 경고 자체는 실행 오류가 아님.
- 대시보드에서 직접 확인하는 방법: 프로젝트 선택 → **Authentication → Sign In / Providers → Email**에서 비밀번호 정책 및 **Prevent use of leaked passwords** 메뉴를 확인. Pro 이상이고 해당 옵션을 사용하기로 결정했다면 관리자 권한으로 활성화하고 저장한 뒤 Security Advisor를 다시 점검.
- 별도 비용이 생기는 Pro 업그레이드는 과제 목적과 예산을 고려해 사용자 본인이 판단해야 함. 무료 요금제를 계속 이용할 때는 계정별 RLS 유지, 비밀번호 최소 길이/필수 문자 설정 등 이용 가능한 기능, 실제 비공개 문서 업로드 제한을 우선 점검.
- **이번 작업에서는 Supabase 설정·요금제·사용자 계정·비밀번호·DB 행을 변경하지 않았음**.

## 2. 보고서 경고 문구 실제 페이지 스크립트 실행 검사

- [PR #34](https://github.com/shk4065/HYU-AI-Credit-Analysis/pull/34)에서 `tests/test_report_warning_page_execution.py`를 추가해, 실물 `app_pages/report.py`를 **모의 게스트 Streamlit 세션 안에서 직접 실행**. 코드 문자열의 존재 여부만 점검하는 정적 테스트보다 강한 **실제 페이지 실행 경로 검사**임.
- 안전한 가상 제이브이엠 입력: 직원 수 **317명**, 재무 **2023/2024년**, 영업이익률 **19.24%**, 부채비율 **40.76%**, 현장실사 **미확인 1건**, `ㅇㅇ` 테스트 메모, `실사실제` 오탈자, `25년 상반기 양산 예정` 과거 계획 표현, 이전 기업정보로 생성된 AI 종합의견.
- 검사 결과: `st.warning`에서 **오탈자·테스트 메모·과거 양산 계획·기존 의견 불일치**의 네 가지 품질 경고 생성 확인; `st.download_button` TXT에 **317명·직원 수 기준일 미기록 안내·2023~2024년 재무 출처·재무비율·미확인 실사 0/1건·기존 의견 재검토 경고** 반영 확인.
- 안전성: 모의 `supabase_client.get_supabase_client`와 Gemini 호출은 호출되면 실패하도록 설정하여 **실 DB 저장/AI 호출 0건**. 기존 분석 또는 보고서 내용 변조 없음. GitHub Actions `Auth branch static checks` 실행 결과 **성공**, 이후 `main` 병합.
- 실제 연결된 사용자의 `https://hyu-ai-credit-analysis.streamlit.app/report` 브라우저 탭은 연결된 **읽기 전용 탭 추출에서 `Manage app` 버튼만 반환**해 보고서 본문을 직접 볼 수 없었음. 따라서 **운영 중 브라우저에 실제 경고가 나타났다는 검증은 미완료**이며, 화면 캡처/Work 모드의 페이지 조작 등 별도 접근이 필요함.
- **경고는 조건부**: 사용자가 오탈자나 테스트 메모를 이미 정리했거나 의견 입력과 현재 데이터가 일치한다면 일부 경고가 표시되지 않는 것이 정상임. 안전한 검사를 위해 실제 DB에 오탈자나 테스트 메모를 일부러 넣지 않았음.

## 3. 사용자 화면 최종 확인 요령

로그인 → **저장된 기업 조회** → 제이브이엠 선택 → **④ 보고서 출력** 진입.

- 보고서 1장: `직원 수: 317`, 직원 수 기준일이 별도 필드로 보존되지 않았다면 `직원 수 기준일 미기록` 문구.
- 보고서 2장: `재무 수치 출처·연도: 2023~2024년` 및 `단위 원`, 4개 비율.
- 보고서 3장 하단: **보고서 품질 확인** 경고는 실제 초안에 해당 문구가 남아 있을 때만 보임.
- 보고서 5장: 수정 후 옛 검토의견을 그대로 사용할 경우 재검토 안내가 포함됨. 사용자가 재생성/수정한 뒤 입력자료가 일치한다면 나오지 않을 수 있음.
- TXT 보고서는 여전히 사용자가 미리 보고 편집한 후 다운로드할 수 있음.

**최종 판정:** Supabase 비활성화 경고 **실 프로젝트 확인**, Pro 요금제 제한 **공식 문서 확인**, 보고서 경고·다운로드 **실제 페이지 코드 실행 CI 통과**. 실제 배포 브라우저 UI의 경고 표시·Supabase 관리자 요금제 확인은 연결 도구 제약 때문에 **별도 사용자 화면 확인이 필요한 상태**.
