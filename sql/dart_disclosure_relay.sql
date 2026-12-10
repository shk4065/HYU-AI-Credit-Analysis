begin;
create schema if not exists dart_disclosure_net;
revoke all on schema dart_disclosure_net from public, anon, authenticated;
create extension if not exists http with schema dart_disclosure_net;
grant usage on schema dart_disclosure_net to service_role;

create or replace function public.dart_disclosure_fetch_v1(
  p_kind text, p_dart_key text, p_corp_code text default null,
  p_from text default null, p_to text default null, p_receipt text default null
) returns jsonb
language plpgsql security invoker set search_path = pg_catalog as $fn$
declare
  url text;
  result dart_disclosure_net.http_response;
  raw bytea;
begin
  if coalesce(p_dart_key, '') !~ '^[A-Za-z0-9]{32,64}$' then
    return jsonb_build_object('error','invalid_request');
  end if;
  if p_kind = 'list' and coalesce(p_corp_code,'') ~ '^[0-9]{8}$'
      and coalesce(p_from,'') ~ '^[0-9]{8}$'
      and coalesce(p_to,'') ~ '^[0-9]{8}$' and p_from <= p_to then
    url := 'https://opendart.fss.or.kr/api/list.json?crtfc_key=' || p_dart_key
       || '&corp_code=' || p_corp_code || '&bgn_de=' || p_from || '&end_de=' || p_to
       || '&pblntf_ty=A&pblntf_detail_ty=A001&last_reprt_at=N&sort=date&sort_mth=desc&page_no=1&page_count=100';
  elsif p_kind = 'document' and coalesce(p_receipt,'') ~ '^[0-9]{14}$' then
    url := 'https://opendart.fss.or.kr/api/document.xml?crtfc_key=' || p_dart_key || '&rcept_no=' || p_receipt;
  else
    return jsonb_build_object('error','invalid_request');
  end if;
  perform set_config('http.curlopt_timeout_ms', '8500', true);
  perform set_config('http.curlopt_connecttimeout_ms', '4000', true);
  select * into result from dart_disclosure_net.http_get(url);
  if result.status <> 200 then
    return jsonb_build_object('error','upstream_http','http_status',result.status);
  end if;
  if p_kind = 'list' and octet_length(result.content) between 1 and 2000000 then
    return jsonb_build_object('list_body', result.content::jsonb);
  elsif p_kind = 'document' then
    raw := dart_disclosure_net.text_to_bytea(result.content);
    if octet_length(raw) between 1 and 12000000 then
      return jsonb_build_object('document_b64', replace(encode(raw, 'base64'), E'\n', ''));
    end if;
  end if;
  return jsonb_build_object('error','upstream_size');
exception when others then
  return jsonb_build_object('error','upstream_unavailable');
end;
$fn$;

revoke all on function public.dart_disclosure_fetch_v1(text,text,text,text,text,text) from public, anon, authenticated;
grant execute on function public.dart_disclosure_fetch_v1(text,text,text,text,text,text) to service_role;
commit;
