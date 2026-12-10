"""Chromium tests for real Streamlit DOM; no production account or network data."""
import json
import os
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

SIZES = [(360, 640), (390, 844), (412, 915)]
out = Path("mobile-qa")
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    executable = shutil.which("google-chrome") or shutil.which("chromium")
    browser = pw.chromium.launch(executable_path=executable, headless=True, args=["--no-sandbox"])
    for w, h in SIZES:
        page = browser.new_page(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=1)
        page.goto("http://127.0.0.1:8501/", wait_until="domcontentloaded")
        shell = page.locator(".st-key-workflow_sticky_shell")
        shell.wait_for(timeout=30000)
        page.locator(".workflow-company").get_by_text("미선택").wait_for(timeout=15000)
        for stage in ("initial", "analysis", "calculation"):
            if stage == "analysis":
                page.get_by_role("button", name="테스트 기업 선택").click()
                page.locator(".workflow-company").get_by_text("삼성전자").wait_for(timeout=15000)
                shell.get_by_role("link", name="재무·기업", exact=True).click(timeout=15000)
                page.locator(".workflow-detail").wait_for(timeout=15000)
            if stage == "calculation":
                page.get_by_role("button", name="테스트 금액 반영").click()
                page.locator(".workflow-detail").get_by_text("세부 3/7 · 재무비율 계산", exact=True).wait_for(timeout=15000)
            page.wait_for_timeout(700)
            data = shell.evaluate("""el => {
                const rect = e => {const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}};
                const head=el.querySelector('.workflow-nav-heading');
                const tiles=[...el.querySelectorAll('[data-testid="stPageLink"]')];
                const detail=el.querySelector('.workflow-detail');
                return {shell:rect(el), head:rect(head), tiles:tiles.map(rect),
                    detail:detail?rect(detail):null,
                    detailParts:detail?[...detail.children].map(e=>({rect:rect(e),font:parseFloat(getComputedStyle(e).fontSize),color:getComputedStyle(e).color,text:e.innerText,scroll:e.scrollWidth,client:e.clientWidth})):[],
                    scrollHeight:el.scrollHeight, clientHeight:el.clientHeight,
                    ancestry:[head,tiles[0],tiles[2],detail].filter(Boolean).map(n=>{let a=[];for(let e=n;e&&e!==el;e=e.parentElement){const c=getComputedStyle(e);a.push({tag:e.tagName,test:e.getAttribute("data-testid"),cls:e.className,rect:rect(e),height:c.height,minHeight:c.minHeight,position:c.position,display:c.display,flex:c.flex,margin:c.margin,gap:c.gap});}return a;}),
                    text:[...tiles].map(t=>{const p=[...t.querySelectorAll("p")].find(p=>p.getBoundingClientRect().width>0)||t;const range=document.createRange();range.selectNodeContents(p);const tr=range.getBoundingClientRect();return {text:p.innerText,width:t.getBoundingClientRect().width,scroll:tr.width,color:getComputedStyle(t).backgroundColor}})};
            }""")
            print(json.dumps({"viewport":[w,h],"stage":stage,**data},ensure_ascii=False),flush=True)
            page.screenshot(path=str(out / f"{w}x{h}-{stage}.png"))
            assert len(data["tiles"])==4, data
            a,b,c,d=data["tiles"]
            assert all(t["h"]>0 and t["w"]>0 for t in data["tiles"]), data
            assert data["head"]["bottom"] <= min(t["y"] for t in data["tiles"])+1, data
            assert max(t["y"] for t in data["tiles"])-min(t["y"] for t in data["tiles"]) <= 1, data
            assert all(l["right"] <= r["x"]+1 for l,r in zip(data["tiles"],data["tiles"][1:])), data
            assert a["x"] >= data["shell"]["x"] and d["right"] <= data["shell"]["right"]+1, data
            expected = ["rgb(132, 41, 47)", "rgb(225, 229, 235)", "rgb(225, 229, 235)", "rgb(225, 229, 235)"] if stage=="initial" else ["rgb(35, 118, 83)", "rgb(132, 41, 47)", "rgb(225, 229, 235)", "rgb(225, 229, 235)"]
            assert [t["color"] for t in data["text"]] == expected, data
            if data["detail"]:
                assert max(t["bottom"] for t in data["tiles"]) <= data["detail"]["y"]+1, data
                left,right=data["detailParts"]
                assert abs(left["rect"]["y"]-right["rect"]["y"]) <= 5, data
                assert left["rect"]["right"] <= right["rect"]["x"]+1, data
                assert left["font"] > right["font"] and left["color"] != right["color"], data
                assert abs(right["rect"]["right"]-data["detail"]["right"]) <= 3, data
                if stage=="calculation":
                    assert all(p["scroll"] <= p["client"]+1 for p in data["detailParts"]), data
            assert data["shell"]["h"] <= h*.33+4, data
            assert all(0 < t["scroll"] <= t["width"]-8 for t in data["text"]), data
            assert all("\\u00a0" not in t["text"] for t in data["text"]), data
            if stage=="calculation":
                page.evaluate("""() => {const m=document.querySelector('[data-testid="stMain"]'); if(m)m.scrollTop=600; window.scrollTo(0,600);}""")
                page.wait_for_timeout(400)
                page.screenshot(path=str(out / f"{w}x{h}-scroll.png"))
                after=shell.bounding_box()
                assert after and after["y"] >= -2 and after["y"] < 120, after
        page.close()
    browser.close()
print("Mobile geometry checks passed")
