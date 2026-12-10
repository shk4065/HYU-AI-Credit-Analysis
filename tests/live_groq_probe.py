"""One nonpersistent public deployment smoke test; never log secrets or documents."""
import re
from playwright.sync_api import sync_playwright
URL="https://hyu-ai-credit-analysis.streamlit.app/"
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1280,"height":900})
    page.set_default_timeout(20000)
    stage="landing"
    try:
        page.goto(URL,wait_until="domcontentloaded",timeout=45000)
        page.get_by_role("button",name=re.compile("비로그인 체험")).first.click(timeout=90000)
        stage="guest start"
        page.get_by_role("button",name=re.compile("파일 업로드로 시작")).click()
        stage="synthetic company"
        page.get_by_role("textbox",name="기업명",exact=True).fill("QA 연결 확인용 가상기업")
        page.get_by_role("button",name=re.compile("체험 분석 준비")).click()
        page.get_by_role("button",name=re.compile("다음 단계.*분석 결과")).click()
        stage="synthetic financial form"
        for label,older,newer in [("매출액","1000","1100"),("영업이익","100","120"),("부채총계","400","420"),("자본총계","600","680"),("유동자산","500","550"),("유동부채","200","210")]:
            page.get_by_role("textbox",name="전기 "+label,exact=True).fill(older)
            page.get_by_role("textbox",name="당기 "+label,exact=True).fill(newer)
        page.get_by_role("button",name=re.compile("재무비율 계산하기")).click()
        stage="diagnostics"
        page.get_by_text("다시 분석·AI 설정",exact=True).click(timeout=45000)
        page.get_by_text("AI 연결 진단 보기",exact=True).click()
        page.get_by_text("예비 Groq: 설정됨",exact=True).wait_for(timeout=20000)
        print("PROBE_CONFIGURED",flush=True)
        stage="one minimal request"
        page.get_by_role("button",name="예비 AI 최소 호출 테스트",exact=True).click()
        success=page.get_by_text("예비 Groq 연결 성공",exact=True)
        fail=page.get_by_text(re.compile(r"예비 AI 연결 실패 \(HTTP"))
        success.or_(fail).first.wait_for(timeout=80000)
        if success.is_visible():
            print("PROBE_GROQ_SUCCESS",flush=True)
        else:
            match=re.search(r"HTTP (\d{3}|확인 불가)", fail.first.inner_text())
            print("PROBE_GROQ_FAILURE_HTTP_"+(match.group(1) if match else "UNKNOWN"),flush=True)
            raise SystemExit(1)
    except Exception as e:
        print("PROBE_BLOCKED_AT="+stage+" TYPE="+type(e).__name__,flush=True)
        raise SystemExit(2)
    finally:
        browser.close()
