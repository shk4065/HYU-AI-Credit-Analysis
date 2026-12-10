create or replace function public.dart_disclosure_document_v2(p_dart_key text,p_receipt text,p_english boolean default false)
returns jsonb language plpgsql security invoker set search_path = pg_catalog as $fn$
declare
  target text;
  response dart_disclosure_net.http_response;
  raw bytea;
  size_bytes integer;
begin
  if coalesce(p_dart_key,'') !~ '^[A-Za-z0-9]{32,64}$' or coalesce(p_receipt,'') !~ '^[0-9]{14}$' then
    return jsonb_build_object('error','invalid_request');
  end if;
  target := case when p_english then 'https://engopendart.fss.or.kr/engapi/document.xml' else 'https://opendart.fss.or.kr/api/document.xml' end
    || '?crtfc_key=' || p_dart_key || '&rcept_no=' || p_receipt;
  perform set_config('http.curlopt_timeout_ms','18000',true);
  perform set_config('http.curlopt_connecttimeout_ms','5000',true);
  select * into response from dart_disclosure_net.http_get(target);
  if response.status <> 200 then
    return jsonb_build_object('error','upstream_http','http_status',response.status);
  end if;
  raw := dart_disclosure_net.text_to_bytea(response.content);
  size_bytes := octet_length(raw);
  if size_bytes is null or size_bytes < 1 or size_bytes > 25000000 then
    return jsonb_build_object('error','upstream_size','size_bytes',size_bytes);
  end if;
  return jsonb_build_object('document_b64',translate(encode(raw,'base64'),chr(10)||chr(13),''));
exception when others then
  return jsonb_build_object('error','upstream_unavailable','sqlstate',SQLSTATE);
end;
$fn$;
revoke all on function public.dart_disclosure_document_v2(text,text,boolean) from public,anon,authenticated;
grant execute on function public.dart_disclosure_document_v2(text,text,boolean) to service_role;
