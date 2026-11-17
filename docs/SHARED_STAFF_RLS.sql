-- Shared staff access: ALL Supabase Auth users can SELECT, INSERT, UPDATE.
-- No DELETE permission. Run only when ready to switch the app to user JWT.
-- Back up the database first. Do not put a service/secret key in a user client.
BEGIN;

GRANT USAGE ON SCHEMA public TO authenticated;
-- These grants are required in addition to RLS; do not grant to anon.
GRANT SELECT, INSERT, UPDATE ON TABLE
  public.companies,
  public.documents,
  public.company_analyses,
  public.financial_analyses,
  public.inspection_results,
  public.review_opinions
TO authenticated;

-- Explicitly remove direct anonymous grants for the six business tables.
REVOKE ALL ON TABLE
  public.companies,
  public.documents,
  public.company_analyses,
  public.financial_analyses,
  public.inspection_results,
  public.review_opinions
FROM anon;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'companies','documents','company_analyses',
    'financial_analyses','inspection_results','review_opinions'
  ] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS staff_shared_select ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS staff_shared_insert ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS staff_shared_update ON public.%I', t);
    EXECUTE format(
      'CREATE POLICY staff_shared_select ON public.%I FOR SELECT TO authenticated USING (auth.uid() IS NOT NULL)', t
    );
    EXECUTE format(
      'CREATE POLICY staff_shared_insert ON public.%I FOR INSERT TO authenticated WITH CHECK (auth.uid() IS NOT NULL)', t
    );
    EXECUTE format(
      'CREATE POLICY staff_shared_update ON public.%I FOR UPDATE TO authenticated USING (auth.uid() IS NOT NULL) WITH CHECK (auth.uid() IS NOT NULL)', t
    );
  END LOOP;
END $$;
COMMIT;

-- Verification (read-only):
-- SELECT tablename, policyname, cmd, roles FROM pg_policies
-- WHERE schemaname='public' AND tablename IN
-- ('companies','documents','company_analyses','financial_analyses','inspection_results','review_opinions')
-- ORDER BY tablename, policyname;
--
-- Note: existing privileged SQL Editor access bypasses RLS. Validate using
-- authenticated user tokens and an unauthenticated client separately.
-- Review other existing roles/grants and storage bucket policies before
-- treating the deployment as production-secure.
