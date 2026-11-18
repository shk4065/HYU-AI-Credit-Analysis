-- 읽기 전용 사전 점검: 아무 데이터도 수정하지 않습니다.
-- Supabase SQL Editor에서 실행하거나 연결된 Supabase 관리 도구로 조회합니다.

-- 1. 보호 대상 테이블의 존재 여부와 현재 RLS 활성화 여부
SELECT t.table_name,
       c.relrowsecurity AS rls_enabled
FROM (VALUES ('companies'), ('documents'), ('financial_analyses'),
             ('company_analyses'), ('inspection_results'), ('review_opinions')) t(table_name)
LEFT JOIN pg_namespace n ON n.nspname='public'
LEFT JOIN pg_class c ON c.relnamespace=n.oid AND c.relname=t.table_name
ORDER BY t.table_name;

-- 2. 현재 RLS 정책 중 공개 정책 여부를 검토
SELECT tablename, policyname, roles, cmd, qual, with_check
FROM pg_policies
WHERE schemaname='public'
AND tablename IN ('companies','documents','financial_analyses',
                  'company_analyses','inspection_results','review_opinions')
ORDER BY tablename, policyname;

-- 3. 제약조건(동일 기업을 각자 저장할 수 있는지 확인)
SELECT t.relname AS table_name, c.conname AS constraint_name,
       pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
JOIN pg_namespace n ON n.oid=t.relnamespace
WHERE n.nspname='public' AND t.relname='companies'
ORDER BY c.conname;

-- 4. 등록된 사용자 수만 확인 (이메일 등 개인정보는 조회하지 않음)
SELECT count(*) AS user_count FROM auth.users;

-- 5. 기존 테이블 행 수 (일부 테이블이 없으면 이 쿼리는 실패할 수 있음)
SELECT 'companies' AS table_name, count(*) AS row_count FROM public.companies
UNION ALL SELECT 'documents', count(*) FROM public.documents
UNION ALL SELECT 'company_analyses', count(*) FROM public.company_analyses
UNION ALL SELECT 'financial_analyses', count(*) FROM public.financial_analyses
UNION ALL SELECT 'inspection_results', count(*) FROM public.inspection_results
UNION ALL SELECT 'review_opinions', count(*) FROM public.review_opinions;
