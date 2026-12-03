#!/usr/bin/env python3
"""src/ 를 _site/ 로 복사하면서 index.html 의 다운로드 링크를 Google Drive 바로 다운로드 주소로 바꾼다.

- drive-map.json : {"img/트랙스/A01_1.png": "<Drive 파일 ID>", ...}  (tools/drive-map.gs 가 만들어 줌)
- Drive ID 가 없는 파일은 FALLBACK_BASE(기본: 원본 사이트)로 연결해 링크가 끊기지 않게 한다.

사용: python3 tools/build.py            (결과: _site/)
      python3 tools/build.py --strict   (Drive ID 가 빠진 파일이 있으면 실패)
"""
import html, json, os, re, shutil, sys, unicodedata
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, "src"), os.path.join(ROOT, "_site")
FALLBACK_BASE = os.environ.get("FALLBACK_BASE", "https://gmkorea-image-library.vercel.app/")
DRIVE_DL = "https://drive.usercontent.google.com/download?id={id}&export=download&confirm=t"


FORCE_DL_JS = """<script>(function(){
function save(a){var u=a.href,n=decodeURIComponent(u.split("?")[0].split("/").pop()),t=a.textContent;
a.textContent="받는 중…";a.style.pointerEvents="none";
fetch(u).then(function(r){if(!r.ok)throw 0;return r.blob();}).then(function(b){
var o=URL.createObjectURL(b),x=document.createElement("a");x.href=o;x.download=n;document.body.appendChild(x);x.click();x.remove();
setTimeout(function(){URL.revokeObjectURL(o);},60000);}).catch(function(){location.href=u;})
.then(function(){a.textContent=t;a.style.pointerEvents="";});}
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a.dl,a.dlbtn");
if(!a||e.ctrlKey||e.metaKey||e.shiftKey||e.button)return;
if(/^https:\\/\\/drive\\.usercontent\\.google\\.com\\//.test(a.href))return;
e.preventDefault();save(a);});})();</script>
"""


def nfc(s):
    # macOS 에서 올린 한글 파일명은 자모가 분리된 NFD 일 수 있어 NFC 로 맞춰 비교한다
    return unicodedata.normalize("NFC", s).strip("/")


def main():
    strict = "--strict" in sys.argv
    with open(os.path.join(ROOT, "drive-map.json"), encoding="utf-8") as f:
        dmap = {nfc(k): v for k, v in json.load(f).items()}

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(SRC, OUT)

    with open(os.path.join(SRC, "index.html"), encoding="utf-8") as f:
        page = f.read()

    hit, miss = [], []

    def repl(m):
        raw = m.group(2)
        path = html.unescape(raw)
        # 페이지 안 이동(#), 홈, 외부 주소, 화면용 파일(썸네일·로고)은 그대로 둔다
        if path.startswith(("#", "http:", "https:", "mailto:")) or path == "index.html":
            return m.group(0)
        key = nfc(path)
        if key in dmap:
            hit.append(key)
            url = DRIVE_DL.format(id=dmap[key])
        else:
            miss.append(key)
            url = FALLBACK_BASE + quote(key)
        return m.group(1) + html.escape(url, quote=True) + '"'

    # <a> 링크만 바꾼다(스타일시트 <link> 등은 그대로)
    page = re.sub(r'(<a\b[^>]*?\bhref=")([^"]*)"', repl, page)
    # Drive 주소는 Google 이 '첨부파일'로 보내 바로 저장된다.
    # 원본 사이트로 대신 연결된 파일(PNG·JPG·SVG 등)은 브라우저가 화면에 열어 버리므로,
    # 클릭하면 파일을 받아 원래 이름으로 저장하게 한다(원본 사이트가 CORS 를 허용함).
    page = page.replace("</body>", FORCE_DL_JS + "<!-- mirror build: drive=%d fallback=%d -->\n</body>" % (len(hit), len(miss)))

    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    print("Drive 연결: %d개 / 원본 사이트로 대체: %d개" % (len(hit), len(miss)))
    for k in miss:
        print("  [Drive ID 없음] " + k)
    unused = sorted(set(dmap) - set(hit))
    if unused:
        print("참고: drive-map.json 에는 있지만 페이지에서 쓰지 않는 파일 %d개" % len(unused))
    if strict and miss:
        sys.exit(1)


if __name__ == "__main__":
    main()
