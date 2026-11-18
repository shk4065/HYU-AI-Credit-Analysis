-- AI 기업진단: 사용자별 기업 자료 격리
-- IMPORTANT: 백업 후 Supabase SQL Editor에서 관리자만 실행하세요.
-- 기존 owner_id가 NULL인 자료는 로그인을 해도 보이지 않습니다.
-- 반드시 본인 계정을 만든 후 별도 관리자 절차로 기존 자료 소유자를 지정하세요.
-- 이 스크립트는 기존 공개 정책을 제거하므로 실행 전 백업/검토가 필요합니다.

BEGIN;

ALTER TABLE public.companies
    ADD COLUMN IF NOT EXISTS owner_id uuid REFERENCES auth.users(id);
CREATE INDEX IF NOT EXISTS companies_owner_id_idx ON public.companies(owner_id);
CREATE INDEX IF NOT EXISTS companies_owner_name_idx ON public.companies(owner_id, company_name);

ALTER TABLE public.companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.financial_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inspection_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.review_opinions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inspections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;

-- 이전의 USING(true) 등 공개 정책이 남아 있으면 RLS가 무력해질 수 있습니다.
-- 아래 테이블의 기존 정책을 삭제한 후 소유자 정책만 다시 설치합니다.
DO $block$
DECLARE p record;
BEGIN
    FOR p IN
        SELECT tablename, policyname
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename IN ('companies','documents','financial_analyses',
                            'company_analyses','inspection_results','review_opinions',
                            'inspections','reports')
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', p.policyname, p.tablename);
    END LOOP;
END
$block$;

CREATE POLICY companies_owner_select ON public.companies
    FOR SELECT TO authenticated
    USING (owner_id = (SELECT auth.uid()));
CREATE POLICY companies_owner_insert ON public.companies
    FOR INSERT TO authenticated
    WITH CHECK (owner_id = (SELECT auth.uid()));
CREATE POLICY companies_owner_update ON public.companies
    FOR UPDATE TO authenticated
    USING (owner_id = (SELECT auth.uid()))
    WITH CHECK (owner_id = (SELECT auth.uid()));
CREATE POLICY companies_owner_delete ON public.companies
    FOR DELETE TO authenticated
    USING (owner_id = (SELECT auth.uid()));

-- 관계 테이블의 company_id를 통해 같은 사용자의 기업만 접근할 수 있도록 합니다.
DO $block$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'documents', 'financial_analyses', 'company_analyses',
        'inspection_results', 'review_opinions', 'inspections', 'reports'
    ]
    LOOP
        EXECUTE format(
            'CREATE POLICY %I ON public.%I FOR SELECT TO authenticated '
            || 'USING (EXISTS (SELECT 1 FROM public.companies c '
            || 'WHERE c.id = company_id AND c.owner_id = (SELECT auth.uid())))',
            t || '_owner_select', t
        );
        EXECUTE format(
            'CREATE POLICY %I ON public.%I FOR INSERT TO authenticated '
            || 'WITH CHECK (EXISTS (SELECT 1 FROM public.companies c '
            || 'WHERE c.id = company_id AND c.owner_id = (SELECT auth.uid())))',
            t || '_owner_insert', t
        );
        EXECUTE format(
            'CREATE POLICY %I ON public.%I FOR UPDATE TO authenticated '
            || 'USING (EXISTS (SELECT 1 FROM public.companies c '
            || 'WHERE c.id = company_id AND c.owner_id = (SELECT auth.uid()))) '
            || 'WITH CHECK (EXISTS (SELECT 1 FROM public.companies c '
            || 'WHERE c.id = company_id AND c.owner_id = (SELECT auth.uid())))',
            t || '_owner_update', t
        );
        EXECUTE format(
            'CREATE POLICY %I ON public.%I FOR DELETE TO authenticated '
            || 'USING (EXISTS (SELECT 1 FROM public.companies c '
            || 'WHERE c.id = company_id AND c.owner_id = (SELECT auth.uid())))',
            t || '_owner_delete', t
        );
    END LOOP;
END
$block$;

-- 익명 API 클라이언트에는 접근 권한을 부여하지 않습니다.
REVOKE ALL ON TABLE public.companies, public.documents,
    public.financial_analyses, public.company_analyses,
    public.inspection_results, public.review_opinions,
    public.inspections, public.reports FROM anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.companies, public.documents,
    public.financial_analyses, public.company_analyses,
    public.inspection_results, public.review_opinions,
    public.inspections, public.reports TO authenticated;

-- 자동 RLS 활성화용 SECURITY DEFINER 함수를 외부에서 실행하지 못하도록 차단
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;

COMMIT;

-- 사용자 계정 생성/로그인 후, 관리자가 기존 데이터의 소유권을 수동 이전하는 예:
-- UPDATE public.companies
-- SET owner_id = '실제-관리자-auth-users-uuid'
-- WHERE id = '기존-기업-uuid' AND owner_id IS NULL;
-- 이 작업은 본인 기업이라고 확인한 행에만 적용합니다.
