"""Browser-only recovery handler for the default Supabase reset email.

Supabase implicit recovery tokens arrive in URL fragments. Python and
st.query_params cannot read fragments. Use a SAME-ORIGIN Streamlit HTML iframe and explicitly reach the parent
window for its URL fragment. Never send recovery tokens to the Python server.
"""
import json

import streamlit as st


def render_recovery_overlay():
    settings = st.secrets["supabase"]
    url = json.dumps(str(settings["url"]).rstrip("/")).replace("<", "\\u003c")
    publishable = json.dumps(str(settings["publishable_key"])).replace("<", "\\u003c")

    html = r"""
<div id="ai-recovery-root"></div>
<script>
(() => {
  const SUPABASE_URL = __SUPABASE_URL__;
  const PUBLIC_KEY = __PUBLIC_KEY__;
  const STORE_KEY = "ai-credit-password-recovery-v1";
  // st.iframe runs in a same-origin child document. The email redirects to
  // the parent Streamlit page; reading the child's own location.hash fails.
  let host;
  try {
    host = window.parent;
    void host.location.href; // Verify same-origin access before proceeding.
  } catch (_) { return; }
  const hash = new URLSearchParams(host.location.hash.replace(/^#/, ""));
  const isRecovery = hash.get("type") === "recovery";

  // Recover credentials locally and remove them from the browser address bar.
  if (isRecovery) {
    const accessToken = hash.get("access_token");
    if (accessToken && hash.get("token_type") !== "error") {
      host.sessionStorage.setItem(STORE_KEY, JSON.stringify({
        accessToken,
        expiresAt: Date.now() + 10 * 60 * 1000
      }));
    }
    host.history.replaceState(host.history.state, "", host.location.pathname + host.location.search);
  }

  let record = null;
  try { record = JSON.parse(host.sessionStorage.getItem(STORE_KEY) || "null"); }
  catch (_) { host.sessionStorage.removeItem(STORE_KEY); }

  if (!record || !record.accessToken || Date.now() >= record.expiresAt) {
    host.sessionStorage.removeItem(STORE_KEY);
    return;
  }

  // Re-render safely if Streamlit reruns while the reset is in progress.
  host.document.getElementById("ai-credit-reset-overlay")?.remove();
  const overlay = host.document.createElement("div");
  overlay.id = "ai-credit-reset-overlay";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-label", "비밀번호 재설정");
  overlay.innerHTML = `
    <style>
      #ai-credit-reset-overlay {position:fixed;inset:0;z-index:2147483000;
        display:grid;place-items:center;background:rgba(12,20,34,.72);
        font-family:system-ui,-apple-system,sans-serif;padding:16px;}
      #ai-credit-reset-overlay .reset-card {max-width:440px;width:100%;
        background:#fff;color:#18202b;border-radius:16px;padding:28px;
        box-shadow:0 18px 55px rgba(0,0,0,.27);}
      #ai-credit-reset-overlay h2 {font-size:22px;font-weight:700;margin:0 0 10px;}
      #ai-credit-reset-overlay p {font-size:14px;line-height:1.5;color:#4a5568;}
      #ai-credit-reset-overlay label {display:block;font-size:14px;margin:14px 0 6px;font-weight:600;}
      #ai-credit-reset-overlay input {display:block;box-sizing:border-box;width:100%;
        padding:12px;border-radius:8px;border:1px solid #a7b0bc;color:#111;background:#fff;}
      #ai-credit-reset-overlay button {width:100%;border:0;border-radius:8px;
        background:#097b55;color:#fff;font-weight:700;margin-top:18px;padding:13px;cursor:pointer;}
      #ai-credit-reset-overlay button:disabled {opacity:.6;cursor:wait;}
      #ai-credit-reset-overlay #ai-reset-message {min-height:20px;}
    </style>
    <div class="reset-card">
      <h2>새 비밀번호 설정</h2>
      <p>이메일 인증이 완료되었습니다. 새 비밀번호를 입력해 주세요.</p>
      <form id="ai-reset-form">
        <label for="ai-new-password">새 비밀번호 (8자 이상)</label>
        <input id="ai-new-password" type="password" minlength="8" required autocomplete="new-password">
        <label for="ai-confirm-password">새 비밀번호 확인</label>
        <input id="ai-confirm-password" type="password" minlength="8" required autocomplete="new-password">
        <button type="submit">비밀번호 변경하기</button>
      </form>
      <p id="ai-reset-message" aria-live="polite"></p>
      <button id="ai-reset-close" style="display:none;background:#4b5563" type="button">로그인 화면으로 돌아가기</button>
    </div>`;
  host.document.body.appendChild(overlay);
  const form = overlay.querySelector("#ai-reset-form");
  const message = overlay.querySelector("#ai-reset-message");
  const close = overlay.querySelector("#ai-reset-close");
  close.addEventListener("click", () => {
    host.sessionStorage.removeItem(STORE_KEY);
    overlay.remove();
    host.location.assign(host.location.origin + host.location.pathname);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const password = overlay.querySelector("#ai-new-password").value;
    const confirm = overlay.querySelector("#ai-confirm-password").value;
    if (password.length < 8 || password !== confirm) {
      message.textContent = "8자 이상의 동일한 비밀번호를 입력해 주세요.";
      return;
    }
    const button = form.querySelector("button");
    button.disabled = true;
    message.textContent = "비밀번호를 변경하고 있습니다.";
    try {
      const result = await fetch(SUPABASE_URL + "/auth/v1/user", {
        method: "PUT",
        headers: {
          "apikey": PUBLIC_KEY,
          "Authorization": "Bearer " + record.accessToken,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({password})
      });
      if (!result.ok) throw Error("update failed");
      host.sessionStorage.removeItem(STORE_KEY);
      // Attempt session revocation without delaying the success UI.
      fetch(SUPABASE_URL + "/auth/v1/logout", {
        method: "POST",
        headers: {"apikey": PUBLIC_KEY, "Authorization": "Bearer " + record.accessToken}
      }).catch(() => {});
      form.style.display = "none";
      message.textContent = "비밀번호를 변경했습니다. 새 비밀번호로 로그인해 주세요.";
      close.style.display = "block";
    } catch (_) {
      message.textContent = "변경에 실패했습니다. 복구 링크가 만료되었을 수 있습니다. 새 복구 메일을 요청해 주세요.";
      button.disabled = false;
    }
  });
})();
</script>
"""
    st.iframe(
        html.replace("__SUPABASE_URL__", url).replace("__PUBLIC_KEY__", publishable),
        height=1,
        tab_index=-1,
    )
