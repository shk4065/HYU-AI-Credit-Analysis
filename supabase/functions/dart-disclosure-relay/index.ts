// Proxies two fixed public Open DART disclosure requests; the caller supplies
// their Open DART key, and the platform service key stays server-side.
const db = Deno.env.get("SUPABASE_URL") || "";
const service = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
const noStore = { "Cache-Control": "no-store" };
const valid = (value: unknown, pattern: RegExp): value is string =>
  typeof value === "string" && pattern.test(value);
const reject = (status: number, message: string) =>
  Response.json({ error: message }, { status, headers: noStore });

Deno.serve(async (request: Request) => {
  if (request.method !== "POST") return reject(405, "Unsupported method");
  const key = request.headers.get("x-dart-key");
  if (!valid(key, /^[A-Za-z0-9]{32,64}$/)) return reject(401, "Invalid DART credential format");
  let input: Record<string, unknown>;
  try {
    const raw = await request.text();
    if (raw.length > 512) return reject(400, "Request too large");
    input = JSON.parse(raw);
    if (!input || typeof input !== "object" || Array.isArray(input)) return reject(400, "Invalid request");
  } catch {
    return reject(400, "Invalid request");
  }
  let payload: Record<string, unknown> = { p_kind: input.kind, p_dart_key: key };
  if (input.kind === "list" && valid(input.corp_code, /^\d{8}$/)
      && valid(input.from, /^\d{8}$/) && valid(input.to, /^\d{8}$/) && input.from <= input.to) {
    payload = { ...payload, p_corp_code: input.corp_code, p_from: input.from, p_to: input.to };
  } else if (input.kind === "document" && valid(input.receipt, /^\d{14}$/)) {
    payload.p_receipt = input.receipt;
  } else {
    return reject(400, "Unsupported DART request");
  }
  if (!db || !service) return reject(503, "Relay unavailable");
  try {
    const upstream = await fetch(db + "/rest/v1/rpc/dart_disclosure_fetch_v1", {
      method: "POST", redirect: "error", signal: AbortSignal.timeout(12000),
      headers: { "Content-Type": "application/json", apikey: service, Authorization: "Bearer " + service },
      body: JSON.stringify(payload),
    });
    if (!upstream.ok) return reject(502, "DART upstream unavailable");
    const data = await upstream.json();
    if (input.kind === "list" && data?.list_body && typeof data.list_body === "object") {
      return Response.json(data.list_body, { headers: noStore });
    }
    if (input.kind === "document" && typeof data?.document_b64 === "string"
        && data.document_b64.length > 0 && data.document_b64.length <= 16000000) {
      return Response.json({ document_b64: data.document_b64 }, { headers: noStore });
    }
    return reject(502, "DART upstream unavailable");
  } catch {
    return reject(502, "DART upstream unavailable");
  }
});

