# 2026-11-29 Supabase 로그인·저장·사용자별 격리 점검

## 목적과 범위
프로젝트: HYU-AI-Credit-Analysis (Streamlit + Supabase). 
이 문서는 사용자 로그인 기록을 직접 열람하거나 암호·인증 토큰을 보관하지 않고,
운영 DB 스키마·정책·최소한의 건수와 **ROLLBACK 전용 임시 트랜잭션**만으로
저장과 행 단위 접근제어의 동작을 검증한 기록입니다.

## 1. 구조 점검 — 완료
- `public`의 8개 테이블(`companies`, `documents`, `financial_analyses`,
  `company_analyses`, `inspections`, `inspection_results`, `review_opinions`,
  `reports`)의 RLS 활성화 확인.
- `companies`에 `auth.uid() = user_id` 기준 INSERT·SELECT·UPDATE 정책 존재.
- 관련 7개 테이블은 참조하는 기업의 `user_id`와 `auth.uid()`를 비교하는 정책 존재.
- 소유자 없는 기존 기업 0건. 유효하지 않은 부모 참조 문서·분석·실사·의견 행 0건.
- 앱의 `auth_client.py`는 공개 가능한 publishable key로 사용자별 클라이언트를
  생성하고, `supabase_client.py`는 현재 인증 사용자 클라이언트만 반환.
  전역 캐시 또는 service_role 권한으로 업무 기록을 읽도록 구성하지 않음.

## 2. 운영 DB에서 비영구 테스트 — 성공
- `BEGIN ... SET LOCAL ROLE authenticated` 와
  `request.jwt.claim.sub`를 이용해 본인 계정 권한을 모의함.
- 임시 회사, 문서, B 재무, C 기업, 현장실사, AI 의견을 INSERT/SELECT 성공.
- 동일 트랜잭션에서 로그인 주체를 일치하지 않는 임의 UUID로 바꾸자 6개
  관련 테이블에서 임시 회사 데이터 조회 결과가 모두 0건.
- 다른 계정 권한의 하위 문서 INSERT는 RLS에 의해 거부됐고,
  기업정보 UPDATE의 영향을 받은 행은 0건.
- 모든 테스트 트랜잭션을 `ROLLBACK`으로 종료. 확인용 임시 회사는 0건.
- 테스트 후 실제 테이블 행 건수 변경 없음: 기업 4, 문서 7, 재무분석 0,
  기업분석 2, 현장실사 결과 3, 종합 검토의견 2.
- **유의:** 이 점검은 DB 역할을 모의한 RLS 테스트이지
  2개 실제 브라우저 계정의 동시 사용 테스트는 아님.

## 3. 세션 격리 보완
- 같은 브라우저에서 계정 A가 로그아웃한 뒤 계정 B가 로그인할 때,
  기업자료 업로드 widget 및 기업명/업종/KSIC/사업자등록번호,
  재무 초안·C 원본 선택·보고서 편집 상태가 이전 계정으로부터 남지 않도록
  `auth_ui._clear_auth_state`를 보완.
- 업로드 컴포넌트에 `company_pdf_uploads` 명시적 키를 지정하여
  세션에서 PDF 바이트를 해제할 수 있도록 변경.
- 기존 DB 행 수정/삭제 없음.
- `tests/test_account_switch_cleanup.py` 로 상태 삭제 및 공개키 인증 경로
  자동 검사 추가.

## 4. 남은 실제 브라우저 검증 (필수)
1. 로그인 계정 A로 앱 접속 → 신규 테스트용 기업 1건과 비민감 PDF 등록 →
   기업 목록에서 해당 회사 노출 확인.
2. ② B 재무분석 결과를 확인 후 **'재무분석 결과 Supabase에 저장'** 클릭.
   ③ C 결과도 **'기업분석 결과 Supabase에 저장'** 클릭.
3. 현장실사에서 실제 확인하지 않은 질문을 **'미확인'** 상태로 저장하고,
   ④ 종합 검토의견에서 **'종합 검토의견 Supabase에 저장'** 클릭.
4. **로그아웃 → 다시 로그인 → 저장된 기업 선택** 후
   기업·문서·B·C·실사·의견의 복원 확인.
5. 별도 계정 B에서 **A의 테스트 기업이 검색·조회되지 않는지** 검증.
   테스트 계정 B 없이 2계정 접근 격리 완료를 선언하지 않음.

## 5. 추가 보안 권고
- Supabase Security Advisor에 **Leaked Password Protection Disabled**
  경고 1건 확인. 실제 사용자 공개 전에
  [Supabase 비밀번호 보안 안내](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection)에
  따라 관리자 설정 검토 권장.
- 위 설정은 이번 테스트에서 변경하지 않음.
