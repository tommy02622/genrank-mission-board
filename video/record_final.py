#!/usr/bin/env python3
"""GenRank 개발 시연 최종본 녹화: 라이브 사이트 실제 화면 조작 (프록시 드라이버 주입)."""
import http.server, os, subprocess, sys, threading, time, urllib.request, urllib.error
PROXY_PORT, DISPLAY = 8767, ":98"
LIVE = "https://genrank-production-74298654.up.railway.app"
OUT = sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "dev-demo-final-raw.mp4")
DURATION = 86
DRIVER = r"""
<script>
(function(){
 const cap=document.createElement('div');
 cap.style.cssText='position:fixed;left:0;right:0;bottom:0;z-index:99998;background:rgba(8,12,22,.9);color:#fff;font:700 34px/1.35 "Noto Sans CJK KR",sans-serif;text-align:center;padding:18px 60px;pointer-events:none';
 const badge=document.createElement('div');
 badge.style.cssText='position:fixed;top:14px;right:14px;z-index:99998;background:rgba(8,12,22,.85);color:#ffd166;font:700 19px "Noto Sans CJK KR",sans-serif;padding:8px 16px;border-radius:999px;pointer-events:none';
 badge.textContent='실데이터 · 2026-12-20 주 측정 · 출처: GenRank.com';
 const flash=document.createElement('div');flash.style.cssText='position:fixed;inset:0;background:#fff;z-index:99999;pointer-events:none';
 function ready(){document.body.append(flash,cap,badge);}
 if(document.body)ready();else document.addEventListener('DOMContentLoaded',ready);
 const t0=performance.now(); const at=(s,fn)=>setTimeout(fn,Math.max(0,s*1000-(performance.now()-t0)));
 const say=t=>cap.textContent=t; const $=id=>document.getElementById(id);
 function scrollToEl(el,ms){if(!el)return;const y0=window.scrollY,y1=Math.max(0,el.getBoundingClientRect().top+window.scrollY-80),st=performance.now();
  (function step(now){const p=Math.min(1,(now-st)/ms),e=p<.5?2*p*p:1-Math.pow(-2*p+2,2)/2;window.scrollTo(0,y0+(y1-y0)*e);if(p<1)requestAnimationFrame(step);})(st);}
 function scrollBySlow(dy,ms){const y0=window.scrollY,st=performance.now();
  (function step(now){const p=Math.min(1,(now-st)/ms);window.scrollTo(0,y0+dy*p);if(p<1)requestAnimationFrame(step);})(st);}
 const firstBtn=(root,txt)=>[...(root||document).querySelectorAll('button')].find(b=>b.textContent.includes(txt));
 at(0.3,()=>{flash.remove();say('뺏긴 질문 되찾기 — 이번 주 미션 보드');scrollBySlow(500,3000);});
 at(3.8,()=>{say('실존 브랜드 교촌치킨 vs BBQ, 실데이터로 바로 봅니다');const b=[...document.querySelectorAll('button')].find(x=>x.textContent.includes('교촌치킨'));b&&b.click();});
 at(8.0,()=>{say('뺏긴 질문 수와 포함률 격차 — 분모까지 병기');scrollToEl($('board-header-card'),2000);});
 at(13.0,()=>{say('빠지는 질문 1개 = 미션 카드 1장, 이번 주 행동은 딱 하나');scrollToEl($('mission-board-section'),2000);});
 at(18.0,()=>{scrollBySlow(650,4500);say('근거 수치와 4주 이력이 카드마다 붙습니다');});
 at(23.5,()=>{const b=firstBtn($('mission-list'),'이번 주 미션 담기');if(b){b.scrollIntoView({block:'center'});setTimeout(()=>b.click(),800);}say('이번 주 미션 담기');});
 at(27.0,()=>{const c=document.querySelector('#mission-list .mission-checkbox');if(c){c.scrollIntoView({block:'center'});setTimeout(()=>{c.checked=true;c.dispatchEvent(new Event('change',{bubbles:true}));},800);}say('실행 완료 체크 — 다음 주 재측정으로 승패 판정');});
 at(31.0,()=>{say('AI가 실제로 읽은 페이지 역추적 — 경쟁사만 인용된 도메인이 타깃');scrollToEl($('cited-pages-section'),2000);});
 at(36.0,()=>{scrollBySlow(650,4500);});
 at(41.0,()=>{say('LLM 판단: 규칙 엔진 근거에 묶인 원인 가설과 반론');scrollToEl($('ai-coach-section'),2000);
   setTimeout(()=>{const b=$('btn-llm-analyze');b&&!b.disabled&&b.click();},2200);});
 at(52.0,()=>{scrollBySlow(700,6000);say('근거 ID 인용, 미션 우선순위 재조정, 월~금 계획');});
 at(59.0,()=>{say('결과는 VS 카드 한 장으로 공유 — 출처와 측정 주 내장');scrollToEl($('share-card-section'),2000);});
 at(64.0,()=>{scrollBySlow(550,4500);});
 at(69.0,()=>{say('상세 근거: 4주 추세와 AI 서비스별 수치');scrollToEl($('evidence-panel-section'),1800);
   setTimeout(()=>{const t=$('btn-evidence-toggle');t&&t.click();},1900);});
 at(74.0,()=>{scrollBySlow(600,4500);});
 at(79.0,()=>{say('다음 주 재측정으로 판정 · AI 추천 순위는 품질·판매 순위가 아닙니다');scrollToEl($('report-notices'),2200);});
 at(83.0,()=>{say('뺏긴 질문 되찾기 — 출처: GenRank.com');window.scrollTo({top:0,behavior:'smooth'});});
})();
</script>
"""
class Proxy(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _fwd(self,method):
        body=self.rfile.read(int(self.headers.get('Content-Length') or 0)) or None
        req=urllib.request.Request(LIVE+self.path,data=body,method=method,
            headers={k:v for k,v in self.headers.items() if k.lower() not in ('host','accept-encoding')})
        try:
            with urllib.request.urlopen(req,timeout=60) as r:
                data,code,ctype=r.read(),r.status,r.headers.get('Content-Type','text/html')
        except urllib.error.HTTPError as e:
            data,code,ctype=e.read(),e.code,e.headers.get('Content-Type','application/json')
        if self.path in ('/','/index.html') and b'</body>' in data:
            data=data.replace(b'</body>',DRIVER.encode()+b'</body>')
        self.send_response(code);self.send_header('Content-Type',ctype)
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self): self._fwd('GET')
    def do_POST(self): self._fwd('POST')
def main():
    proxy=http.server.ThreadingHTTPServer(('127.0.0.1',PROXY_PORT),Proxy)
    threading.Thread(target=proxy.serve_forever,daemon=True).start()
    xvfb=subprocess.Popen(['Xvfb',DISPLAY,'-screen','0','1920x1080x24'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    chrome=subprocess.Popen(['/opt/meta-chromium/chrome','--no-sandbox','--disable-dev-shm-usage','--no-first-run',
        '--disable-extensions','--user-data-dir=/tmp/genrank-demo-final-profile','--window-size=1920,1080',
        '--window-position=0,0','--kiosk',f'http://127.0.0.1:{PROXY_PORT}/'],
        env=dict(os.environ,DISPLAY=DISPLAY),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(3)
    rec=subprocess.run(['ffmpeg','-y','-f','x11grab','-video_size','1920x1080','-framerate','30','-i',DISPLAY,
        '-t',str(DURATION),'-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',OUT],
        env=dict(os.environ,DISPLAY=DISPLAY),capture_output=True,text=True)
    for p in (chrome,xvfb): p.terminate()
    proxy.shutdown()
    print('ffmpeg rc',rec.returncode,'->',OUT)
    if rec.returncode: print(rec.stderr[-2000:])
if __name__=='__main__': main()
