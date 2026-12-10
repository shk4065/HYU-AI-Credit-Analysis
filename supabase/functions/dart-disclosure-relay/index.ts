// Proxies two fixed public Open DART disclosure requests; the caller supplies
// their Open DART key, and the platform service key stays server-side.
const db = Deno.env.get("SUPABASE_URL") || "";
const service = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
const noStore = { "Cache-Control": "no-store" };
const valid = (value: unknown, pattern: RegExp): value is string =>
  typeof value === "string" && pattern.test(value);
const reject = (status: number, message: string) =>
  Response.json({ error: message }, { status, headers: noStore });

// Use the same independently verified pg_net path as the finance relay for
// JSON lists. ZIP documents retain the binary-safe synchronous RPC.
async function rpc(name: string, payload: Record<string, unknown>, timeout = 2500) {
  const response = await fetch(db + "/rest/v1/rpc/" + name, {
    method: "POST", redirect: "error", signal: AbortSignal.timeout(timeout),
    headers: { "Content-Type": "application/json", apikey: service, Authorization: "Bearer " + service },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error("RPC unavailable");
  return await response.json();
}
async function queuedList(payload: Record<string, unknown>) {
  const deadline = Date.now() + 8500;
  const requestId = await rpc("dart_disclosure_list_enqueue_v2", {
    p_dart_key: payload.p_dart_key, p_corp_code: payload.p_corp_code,
    p_from: payload.p_from, p_to: payload.p_to,
  });
  if (!Number.isSafeInteger(requestId) || requestId <= 0) return null;
  while (Date.now() < deadline) {
    const result = await rpc("dart_relay_result", { p_request_id: requestId }, 1500);
    if (result?.ready) {
      if (result.error || result.http_status !== 200 || typeof result.body !== "string"
          || !result.body || result.body.length > 2000000) return null;
      const data = JSON.parse(result.body);
      return data && typeof data.status === "string" ? data : null;
    }
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  return null;
}

// Keep binary ZIP bytes on the binary-safe database route. The English Open
// DART host also provides the official document API for the same receipt.
async function originalDocument(key: string, receipt: unknown) {
  for (const english of [false, true]) {
    try {
      const data = await rpc("dart_disclosure_document_v2", {
        p_dart_key: key, p_receipt: receipt, p_english: english,
      }, 21000);
      if (typeof data?.document_b64 === "string" && data.document_b64.length > 0
          && data.document_b64.length <= 33333336) {
        return Response.json({ document_b64: data.document_b64 }, { headers: noStore });
      }
      console.warn("DART document relay:", english ? "alternate" : "primary",
        ["invalid_request","upstream_http","upstream_size","upstream_unavailable"].includes(data?.error)
          ? data.error : "unexpected_response",
        /^[0-9A-Z]{5}$/.test(String(data?.sqlstate || "")) ? data.sqlstate : "");
    } catch {
      console.warn("DART document relay:", english ? "alternate" : "primary", "rpc_failed");
    }
  }
  return reject(502, "DART original document unavailable");
}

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
  if (input.kind === "document") return originalDocument(key, input.receipt);
  if (input.kind === "list") {
    try {
      const data = await queuedList(payload);
      if (data) return Response.json(data, { headers: noStore });
    } catch {
      // The synchronous route below remains independent of the queue.
    }
  }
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

