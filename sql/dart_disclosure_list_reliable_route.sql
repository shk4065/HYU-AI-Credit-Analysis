-- Restricted alternate list route using the same pg_net transport as financial data.
create or replace function public.dart_disclosure_list_enqueue_v2(p_dart_key text, p_corp_code text, p_from text, p_to text)
returns bigint language plpgsql security invoker set search_path = pg_catalog as $fn$
begin
  if coalesce(p_dart_key,'') !~ '^[A-Za-z0-9]{32,64}$'
    or coalesce(p_corp_code,'') !~ '^[0-9]{8}$'
    or coalesce(p_from,'') !~ '^[0-9]{8}$'
    or coalesce(p_to,'') !~ '^[0-9]{8}$' or p_from > p_to then
    raise exception 'invalid DART request';
  end if;
  return net.http_get(
    url := 'https://opendart.fss.or.kr/api/list.json',
    params := jsonb_build_object('crtfc_key',p_dart_key,'corp_code',p_corp_code,
      'bgn_de',p_from,'end_de',p_to,'pblntf_ty','A','pblntf_detail_ty','A001',
      'last_reprt_at','N','sort','date','sort_mth','desc','page_no','1','page_count','100'),
    timeout_milliseconds := 6500);
end;
$fn$;
revoke all on function public.dart_disclosure_list_enqueue_v2(text,text,text,text) from public, anon, authenticated;
grant execute on function public.dart_disclosure_list_enqueue_v2(text,text,text,text) to service_role;
