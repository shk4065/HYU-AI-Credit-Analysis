import csv, io, re, urllib.request, zipfile
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook

# Pinned mirror of the published 11th-revision classification workbook.
url="https://raw.githubusercontent.com/urbanjj/KSIC/db70a93738166a9e8ea92eefd00d2cedebba465c/data-raw/11th.zip"
with urllib.request.urlopen(url, timeout=30) as response:
    raw=response.read(3_000_001)
assert len(raw)<=3_000_000
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    names=[n for n in z.namelist() if n.rsplit("/",1)[-1]=="KSIC_11th.xlsx"]
    assert len(names)==1, names
    xlsx=z.read(names[0])
wb=load_workbook(io.BytesIO(xlsx),read_only=True,data_only=True)
rows={}
for code,name,*_ in wb.active.iter_rows(values_only=True):
    code=str(code or "").strip()
    name=str(name or "").strip()
    if not re.fullmatch(r"[0-9]{2,5}",code) or not name: continue
    assert code not in rows or rows[code]==name, code
    rows[code]=name
counts=Counter(map(len,rows))
print("KSIC COUNTS", dict(counts))
assert counts[3]==234 and counts[4]==501, counts
assert rows["661"]=="금융 지원 서비스업",rows["661"]
with Path("data/ksic11_parent.csv").open("w",encoding="utf-8",newline="") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["코드","분류명"])
    w.writerows((code,rows[code]) for code in sorted(rows) if len(code) in (3,4))
print("WROTE 735 verified classification entries")
