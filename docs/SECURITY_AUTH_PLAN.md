# Supabase Auth 및 기업별 접근권한 도입 계획 (2026-11-17)

> 이 문서는 **검토 및 준비 단계**입니다. 현재 운영 DB의 RLS, 권한, Secrets 값은 GitHub 코드만으로 확인할 수 없습니다. 기존 데이터 보호를 위해 운영 테이블의 정책을 즉시 변경하지 않습니다.

## 확인된 코드
- `supabase_client.py`: `@st.cache_resource`로 `st.secrets["supabase"]["key"]` 하나를 사용한 공유 Supabase 클라이언트 생성. 키가 anon/publishable/service_role/secret 중 무엇인지 코드만으로 불명.
- `main.py`: 로그인 검증 없이 모든 페이지를 노출.
- `app_pages/upload.py`: 등록번호 또는 기업명으로 기존 회사를 조회한 뒤 권한 검사 없이 UPDATE; documents 조회/UPDATE/INSERT도 공통 클라이언트 사용.
- `app_pages/analysis.py`, `inspection.py`, `report.py`: 기업 UUID를 기준으로 자료를 조회·저장하지만 사용자와 기업 간 권한 관계 검증이 없음.
- 기업분석/검토의견 캐시는 세션 기반이며 기존 결과 재사용 시 Gemini를 다시 호출하지 않음.

## 운영 DB에서 읽기 전용으로 먼저 확인할 SQL
```sql
SELECT tablename, rowsecurity, forcerowsecurity
FROM pg_tables
WHERE schemaname = 'public'
  AND tablename IN ('companies','documents','company_analyses','financial_analyses','inspection_results','review_opinions')
ORDER BY tablename;

SELECT schemaname, tablename, policyname, roles, cmd, qual, with_check
FROM pg_policies
WHERE schemaname = 'public'
  AND tablename IN ('companies','documents','company_analyses','financial_analyses','inspection_results','review_opinions')
ORDER BY tablename, policyname;

SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema='public'
  AND table_name IN ('companies','documents','company_analyses','financial_analyses','inspection_results','review_opinions')
ORDER BY table_name, ordinal_position;
```

## 권장 모델
1. Supabase Auth의 직원별 계정으로 로그인. 이메일 확인 및 초대 기반 계정 생성; 공개 회원가입 비활성화.
2. `company_memberships(company_id UUID, user_id UUID, role TEXT)` 테이블로 회사별 담당자 연결. 기본적으로 다른 회사는 보이지 않음. 별도 관리자 권한은 서버에서 검증.
3. 기존 기업과 신규 계정 매핑은 관리자가 검증 후 배정. **기존 회사 전체를 모든 신규 사용자에게 자동 공유하지 않음**.
4. RLS: `companies`는 `auth.uid()`가 해당 회사 membership을 가진 경우에만 SELECT/UPDATE; `documents`, `company_analyses`, `financial_analyses`, `inspection_results`, `review_opinions`도 company_id를 통해 같은 조건 적용. INSERT/UPDATE에는 WITH CHECK. 신규 회사 생성과 담당자 배정은 신뢰 가능한 서버 경로 또는 SECURITY DEFINER RPC에서 권한 검증 후 처리.
5. Streamlit의 DB 요청은 **로그인한 사용자의 JWT로 실행**해야 RLS가 사용자별로 작동. 공유 `@st.cache_resource` Supabase 클라이언트에 사용자 토큰을 설정하면 세션 간 자격증명 혼선 위험이 있으므로 사용하지 않음. 사용자별 클라이언트/요청 분리, 토큰 만료·로그아웃 처리.
6. 서버용 service_role/secret 키는 인증된 권한 검증 경로에서만 사용하고 일반 사용자 조회에 사용하지 않음. 브라우저에 키/개인정보 노출 금지.
7. 인증·권한 적용 이후 기업명 검색은 로그인한 사용자에게 접근 가능한 기업만 검색. 동일 기업명 구분은 사업자등록번호 등 확인 정보 활용.
8. 기존 자료는 보존하고 테스트 사용자 2명 및 가상기업 2개로 교차 접근 차단, 권한 없는 수정 차단, 세션 전환 및 로그아웃 테스트.

## 도입 순서 및 중단 조건
- 0: 운영 DB 백업, 비밀키 유형, RLS 정책, 기존 테이블 스키마 확인.
- 1: 별도 개발/테스트 Supabase 프로젝트에서 Auth 및 memberships 설계·마이그레이션 검증.
- 2: 기존 회사별 사용자 배정 후 RLS 적용. 배정이 끝나기 전에 운영 RLS를 켜면 기존 사용자가 자료를 조회하지 못할 수 있음.
- 3: 앱에 로그인, 사용자별 DB 클라이언트, 권한 있는 회사 검색·복원 구현. 기존 PDF/AI/보고서 흐름 유지.
- 4: 2계정 권한 격리·데이터 보존·Gemini 호출 수 검증 후 운영 배포.

## 설정 체크리스트
- Supabase Dashboard > Authentication > Providers: Email 로그인 설정, 공개 가입 제한
- Authentication > Users: 테스트 사용자 2명 초대/생성
- Database: 위 읽기 전용 SQL 결과 확인; 백업 후 테스트 DB에서 RLS 검증
- Streamlit Secrets: `supabase.url`과 `supabase.key`의 **키 유형만** 확인. 키 원문은 공유/커밋하지 않음
- Streamlit Cloud: 테스트 배포 환경 분리 권장

**주의:** 현 시점에는 로그인 기능 및 RLS를 운영 앱에 적용하지 않았으며, 이 문서 작성은 보안 점검과 이행 준비에 해당합니다.
