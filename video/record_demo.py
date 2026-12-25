#!/usr/bin/env python3
"""GenRank 개발 시연 영상 초안 녹화 (mock 데이터, 실제 화면 조작).

방식: 앱 서버 + 드라이버 주입 프록시 + Xvfb + Chromium + ffmpeg x11grab.
드라이버 JS가 실제 버튼 클릭/스크롤/체크/타이핑을 수행하므로 전 장면 실제 움직임이다.
LLM 장면은 UI 미구현이라 자리표시 오버레이(타이핑 애니메이션)로 표시한다.
사용법: python3 record_demo.py [출력.mp4]   (기본 dev-demo-draft-v1-raw.mp4)
"""
import http.server, os, subprocess, sys, threading, time, urllib.request

APP_PORT, PROXY_PORT, DISPLAY = 8765, 8766, ":99"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "dev-demo-draft-v1-raw.mp4")
DURATION = 74

DRIVER = r"""
<script>
(function(){
  const cap=document.createElement('div');
  cap.style.cssText='position:fixed;left:0;right:0;bottom:0;z-index:99998;background:rgba(10,14,24,.88);color:#fff;'
    +'font:700 30px/1.35 "Noto Sans CJK KR",sans-serif;text-align:center;padding:16px 40px;pointer-events:none';
  const badge=document.createElement('div');
  badge.style.cssText='position:fixed;top:12px;right:12px;z-index:99998;background:rgba(10,14,24,.85);color:#ffd166;'
    +'font:700 17px "Noto Sans CJK KR",sans-serif;padding:7px 14px;border-radius:999px;pointer-events:none';
  badge.textContent='초안 DRAFT · 예시 데이터 · 출처: GenRank.com';
  const flash=document.createElement('div');
  flash.style.cssText='position:fixed;inset:0;background:#fff;z-index:99999;pointer-events:none';
  function ready(){document.body.append(flash,cap,badge);}
  if(document.body)ready();else document.addEventListener('DOMContentLoaded',ready);
  const t0=performance.now();
  const at=(s,fn)=>setTimeout(fn,Math.max(0,s*1000-(performance.now()-t0)));
  function say(txt){cap.textContent=txt;}
  function scrollToEl(el,ms,done){
    if(!el){done&&done();return;}
    const y0=window.scrollY, y1=Math.max(0,el.getBoundingClientRect().top+window.scrollY-70), st=performance.now();
    (function step(now){const p=Math.min(1,(now-st)/ms),e=p<.5?2*p*p:1-Math.pow(-2*p+2,2)/2;
      window.scrollTo(0,y0+(y1-y0)*e); if(p<1)requestAnimationFrame(step); else done&&done();})(st);
  }
  function scrollBySlow(dy,ms){const y0=window.scrollY,st=performance.now();
    (function step(now){const p=Math.min(1,(now-st)/ms);window.scrollTo(0,y0+dy*p);
      if(p<1)requestAnimationFrame(step);})(st);}
  const $=id=>document.getElementById(id);
  const firstBtn=(root,txt)=>[...(root||document).querySelectorAll('button')].find(b=>b.textContent.includes(txt));

  at(0.0,()=>{flash.style.display='block';});
  at(0.4,()=>{flash.remove();say('뺏긴 질문 되찾기 — 이번 주 미션 보드');scrollBySlow(420,2600);});
  at(3.2,()=>{say('예시 데이터로 바로 체험합니다 (가상 브랜드)');const b=$('btn-demo-omission');b&&b.click();});
  at(5.0,()=>{say('뺏긴 질문 수와 4주 포함률 격차 — 분모까지 병기');scrollToEl($('board-header-card'),1800);});
  at(8.5,()=>{say('전국에선 뒤져도 동네에선 앞서는 지역 역전 배지');scrollBySlow(360,3000);});
  at(12.5,()=>{say('빠지는 질문 1개 = 미션 카드 1장');scrollToEl($('mission-board-section'),1800);});
  at(16.0,()=>{say('우리 0/10회, 경쟁사 7/10회 — 근거 수치가 붙은 이번 주 행동 1개');scrollBySlow(520,4200);});
  at(21.0,()=>{const b=firstBtn($('mission-list'),'이번 주 미션 담기');
    if(b){b.scrollIntoView({block:'center'});setTimeout(()=>b.click(),700);}say('이번 주 미션 담기');});
  at(23.5,()=>{const c=document.querySelector('#mission-list .mission-checkbox');
    if(c){c.scrollIntoView({block:'center'});setTimeout(()=>{c.checked=true;c.dispatchEvent(new Event('change',{bubbles:true}));},700);}
    say('실행 완료 체크 — 다음 주 재측정으로 승패 판정');});
  at(26.5,()=>{say('AI가 실제로 읽은 페이지 역추적');scrollToEl($('cited-pages-section'),1800);});
  at(30.0,()=>{say('경쟁사만 인용된 페이지가 이번 주 점검 타깃');scrollBySlow(560,4200);});
  at(35.0,()=>{ // LLM 자리표시 (UI 미구현 — 최종본에서 실제 화면으로 교체)
    const ov=document.createElement('div');ov.id='llm-placeholder';
    ov.style.cssText='position:fixed;inset:0;z-index:99997;background:#0d1526;color:#e8eefc;display:flex;'
      +'flex-direction:column;align-items:center;justify-content:center;gap:22px;font-family:"Noto Sans CJK KR",sans-serif';
    ov.innerHTML='<div style="font-size:21px;color:#ffd166;font-weight:700">자리표시 — LLM UI 구현 후 실제 화면으로 교체</div>'
      +'<div style="font-size:38px;font-weight:800">LLM 판단 · 초안 생성</div>'
      +'<div id="llm-type" style="font-size:24px;min-height:36px;color:#9fd0ff"></div>'
      +'<div style="font-size:19px;color:#aab6d3">근거 ID에 묶인 원인 가설 + 반론 → 미션 우선순위 재조정 → FAQ·비교표·보고서 초안</div>';
    document.body.appendChild(ov);say('LLM이 근거에 묶여 가설을 세우고 실행 초안을 만듭니다');
    const lines=['원인 가설 분석 중… (근거 E1·E2 인용)','반론 검토 중…','FAQ 초안 생성 중… [확인 필요: 가격]'];
    let li=0,ci=0;const el=ov.querySelector('#llm-type');
    const iv=setInterval(()=>{const s=lines[li];el.textContent=s.slice(0,++ci);
      if(ci>=s.length){li=(li+1)%lines.length;ci=0;}},90);
    setTimeout(()=>{clearInterval(iv);ov.remove();},9500);
  });
  at(45.0,()=>{say('결과는 VS 카드 한 장으로 팀에 공유');scrollToEl($('share-card-section'),1800);});
  at(49.0,()=>{say('출처와 측정 주가 카드 안에 박혀 있어 퍼져도 정확성 유지');scrollBySlow(420,3600);});
  at(53.5,()=>{say('근거를 더 파고 싶으면 상세 패널');scrollToEl($('evidence-panel-section'),1600);
    setTimeout(()=>{const t=$('btn-evidence-toggle');t&&t.click();},1700);});
  at(57.5,()=>{say('4주 추세와 AI 서비스별 수치 확인');scrollBySlow(480,3600);});
  at(62.0,()=>{const t=$('tab-btn-surfaces');t&&t.click();say('특정 AI에서만 빠지는 사각지대도 확인');});
  at(65.5,()=>{say('다음 주 재측정으로 되찾기 판정 · AI 추천 순위는 품질·판매 순위가 아닙니다');
    scrollToEl($('report-notices'),2200);});
  at(69.5,()=>{say('뺏긴 질문 되찾기 — 출처: GenRank.com');window.scrollTo({top:0,behavior:'smooth'});});
})();
</script>
"""

class Proxy(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _fwd(self, method):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)) or None
        req = urllib.request.Request(f'http://127.0.0.1:{APP_PORT}{self.path}', data=body, method=method,
                                     headers={k: v for k, v in self.headers.items() if k.lower() != 'host'})
        try:
            with urllib.request.urlopen(req) as r:
                data, code, ctype = r.read(), r.status, r.headers.get('Content-Type', 'text/html')
        except urllib.error.HTTPError as e:
            data, code, ctype = e.read(), e.code, e.headers.get('Content-Type', 'application/json')
        if self.path in ('/', '/index.html') and b'</body>' in data:
            data = data.replace(b'</body>', DRIVER.encode() + b'</body>')
        self.send_response(code); self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self): self._fwd('GET')
    def do_POST(self): self._fwd('POST')

def main():
    env = dict(os.environ, PORT=str(APP_PORT), HOST='127.0.0.1')
    app = subprocess.Popen([sys.executable, '-m', 'app.server'], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    proxy = http.server.ThreadingHTTPServer(('127.0.0.1', PROXY_PORT), Proxy)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    xvfb = subprocess.Popen(['Xvfb', DISPLAY, '-screen', '0', '1280x720x24'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    chrome = subprocess.Popen(['/opt/meta-chromium/chrome', '--no-sandbox', '--disable-dev-shm-usage',
        '--no-first-run', '--disable-extensions', '--user-data-dir=/tmp/genrank-demo-profile',
        '--window-size=1280,720', '--window-position=0,0', '--kiosk',
        f'http://127.0.0.1:{PROXY_PORT}/'],
        env=dict(os.environ, DISPLAY=DISPLAY), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.5)
    rec = subprocess.run(['ffmpeg', '-y', '-f', 'x11grab', '-video_size', '1280x720', '-framerate', '30',
        '-i', DISPLAY, '-t', str(DURATION), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
        '-pix_fmt', 'yuv420p', OUT], env=dict(os.environ, DISPLAY=DISPLAY),
        capture_output=True, text=True)
    for p in (chrome, xvfb, app):
        p.terminate()
    proxy.shutdown()
    print('ffmpeg rc', rec.returncode, '->', OUT)
    if rec.returncode: print(rec.stderr[-2000:])

if __name__ == '__main__':
    main()
