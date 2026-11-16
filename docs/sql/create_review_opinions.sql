-- 종합 검토의견 이력 저장소. 기존 테이블은 변경하거나 삭제하지 않습니다.
CREATE TABLE IF NOT EXISTS public.review_opinions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    opinion_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_review_opinions_company_created
ON public.review_opinions(company_id, created_at DESC);

-- 기존 현장실사 저장과 같은 서버측 키 역할에 조회/삽입 권한 부여
GRANT SELECT, INSERT ON TABLE public.review_opinions TO service_role;

-- 참고: 공개 anon 키로 서비스하는 경우 위 GRANT만으로는 저장되지 않습니다.
-- 민감한 기업자료를 보호하기 위해 anon에 무조건 권한을 주지 마세요.
-- 실제 배포 전 인증/RLS 및 서버측 비밀키 보관 정책을 별도로 점검해야 합니다.
