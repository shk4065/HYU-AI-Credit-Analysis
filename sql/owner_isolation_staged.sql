-- STAGED ONLY: deploy together with authenticated Streamlit code.
-- Never run while the current unauthenticated production UI is still active.
-- Existing company owners were assigned in add_company_owner_column.
BEGIN;

ALTER TABLE public.companies ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.companies;
DROP POLICY IF EXISTS staff_shared_insert ON public.companies;
DROP POLICY IF EXISTS staff_shared_update ON public.companies;
DROP POLICY IF EXISTS owner_select ON public.companies;
DROP POLICY IF EXISTS owner_insert ON public.companies;
DROP POLICY IF EXISTS owner_update ON public.companies;

CREATE POLICY owner_select ON public.companies FOR SELECT TO authenticated
USING (user_id = (SELECT auth.uid()));
CREATE POLICY owner_insert ON public.companies FOR INSERT TO authenticated
WITH CHECK (user_id = (SELECT auth.uid()));
CREATE POLICY owner_update ON public.companies FOR UPDATE TO authenticated
USING (user_id = (SELECT auth.uid()))
WITH CHECK (user_id = (SELECT auth.uid()));

ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.documents;
DROP POLICY IF EXISTS staff_shared_insert ON public.documents;
DROP POLICY IF EXISTS staff_shared_update ON public.documents;
DROP POLICY IF EXISTS owner_select ON public.documents;
DROP POLICY IF EXISTS owner_insert ON public.documents;
DROP POLICY IF EXISTS owner_update ON public.documents;

CREATE POLICY owner_select ON public.documents FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.documents FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.documents FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.company_analyses ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.company_analyses;
DROP POLICY IF EXISTS staff_shared_insert ON public.company_analyses;
DROP POLICY IF EXISTS staff_shared_update ON public.company_analyses;
DROP POLICY IF EXISTS owner_select ON public.company_analyses;
DROP POLICY IF EXISTS owner_insert ON public.company_analyses;
DROP POLICY IF EXISTS owner_update ON public.company_analyses;

CREATE POLICY owner_select ON public.company_analyses FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.company_analyses FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.company_analyses FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.financial_analyses ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.financial_analyses;
DROP POLICY IF EXISTS staff_shared_insert ON public.financial_analyses;
DROP POLICY IF EXISTS staff_shared_update ON public.financial_analyses;
DROP POLICY IF EXISTS owner_select ON public.financial_analyses;
DROP POLICY IF EXISTS owner_insert ON public.financial_analyses;
DROP POLICY IF EXISTS owner_update ON public.financial_analyses;

CREATE POLICY owner_select ON public.financial_analyses FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.financial_analyses FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.financial_analyses FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.inspection_results ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.inspection_results;
DROP POLICY IF EXISTS staff_shared_insert ON public.inspection_results;
DROP POLICY IF EXISTS staff_shared_update ON public.inspection_results;
DROP POLICY IF EXISTS owner_select ON public.inspection_results;
DROP POLICY IF EXISTS owner_insert ON public.inspection_results;
DROP POLICY IF EXISTS owner_update ON public.inspection_results;

CREATE POLICY owner_select ON public.inspection_results FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.inspection_results FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.inspection_results FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.review_opinions ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.review_opinions;
DROP POLICY IF EXISTS staff_shared_insert ON public.review_opinions;
DROP POLICY IF EXISTS staff_shared_update ON public.review_opinions;
DROP POLICY IF EXISTS owner_select ON public.review_opinions;
DROP POLICY IF EXISTS owner_insert ON public.review_opinions;
DROP POLICY IF EXISTS owner_update ON public.review_opinions;

CREATE POLICY owner_select ON public.review_opinions FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.review_opinions FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.review_opinions FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.inspections ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.inspections;
DROP POLICY IF EXISTS staff_shared_insert ON public.inspections;
DROP POLICY IF EXISTS staff_shared_update ON public.inspections;
DROP POLICY IF EXISTS owner_select ON public.inspections;
DROP POLICY IF EXISTS owner_insert ON public.inspections;
DROP POLICY IF EXISTS owner_update ON public.inspections;

CREATE POLICY owner_select ON public.inspections FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.inspections FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.inspections FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS staff_shared_select ON public.reports;
DROP POLICY IF EXISTS staff_shared_insert ON public.reports;
DROP POLICY IF EXISTS staff_shared_update ON public.reports;
DROP POLICY IF EXISTS owner_select ON public.reports;
DROP POLICY IF EXISTS owner_insert ON public.reports;
DROP POLICY IF EXISTS owner_update ON public.reports;

CREATE POLICY owner_select ON public.reports FOR SELECT TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_insert ON public.reports FOR INSERT TO authenticated
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));
CREATE POLICY owner_update ON public.reports FOR UPDATE TO authenticated
USING (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
))
WITH CHECK (EXISTS (
  SELECT 1 FROM public.companies AS c
  WHERE c.id = company_id AND c.user_id = (SELECT auth.uid())
));

-- Fail-safe: no anon table access, no DELETE policies for authenticated users.
-- Restrict legacy public SECURITY DEFINER routine if not used by app.
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;
COMMIT;
