-- Phase 1: additive schema only. Existing six tables and their RLS are unchanged.
-- Run in Supabase SQL Editor after reviewing the existing data and backup.
BEGIN;
CREATE TABLE IF NOT EXISTS public.company_memberships (
    company_id uuid NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role text NOT NULL DEFAULT 'analyst' CHECK (role IN ('analyst', 'manager')),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (company_id, user_id)
);
CREATE INDEX IF NOT EXISTS company_memberships_user_id_idx
    ON public.company_memberships(user_id);
ALTER TABLE public.company_memberships ENABLE ROW LEVEL SECURITY;
-- No public policies yet: users cannot directly read or write memberships.
-- A later reviewed migration will add SELECT policies and company-scoped RLS.
COMMIT;

-- Optional read-only verification:
-- SELECT COUNT(*) FROM public.company_memberships;
