"""格納庫のランキング・実績のボタンとレビューのお願い（ios-kobo#67・12/7）
- python3 tools/test/gcbtn67.py [index.html] [撮るフォルダ]
- ボタン：APP_GAMECENTER===true のときだけ（あとから 'app-gamecenter' でも出る）・案内（チュートリアル）の間は出ない・押すと APP_RANKING／APP_ACHIEVEMENTS
- 6つの大きさで：ほかのボタン・字・装備のマスと重ならない・画面の外に出ない・ボタンが出ても、ほかの部品が動かない
- レビュー：3回以上出撃して自己ベスト（たおした数）の結果の画面で、落ち着いてから APP_REVIEW を1回。自己ベストでない・撤退では呼ばない
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness14 import write_build, SRC
from playwright.sync_api import sync_playwright
src = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else SRC
OUT = sys.argv[2] if len(sys.argv) > 2 else None
SIZES = [(375, 667), (393, 852), (430, 932), (768, 1024), (820, 1180), (1032, 1376)]
STUB = "window.__calls=[];window.APP_RANKING=()=>__calls.push('rank');window.APP_ACHIEVEMENTS=()=>__calls.push('ach');window.APP_REVIEW=()=>__calls.push('review');"
ng = []
def ok(c, m):
    print(('ok  ' if c else 'NG  ') + m)
    if not c: ng.append(m)
HANGAR = "t=>{const T=window.__T;document.getElementById('sortie').hidden=true;T.save=T.freshSave();T.save.howto=1;T.save.tut=t;T.save.gold=9999999;T.save.rec.runs=5;T.save.rec.bestKills=10;T.setShip('standard');T.toHangarFromTitle();}"
POS = """()=>[...document.querySelectorAll('#hangar button:not(#gcRank):not(#gcAchB),#hangar .shipcap,#hangar .gold,#hangar h1,#slots > *')].filter(e=>e.offsetParent!==null).map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)].join(',')}).join('|')"""
MEAS = """()=>{const bs=['gcRank','gcAchB'].map(i=>document.getElementById(i)).filter(e=>e.offsetParent!==null).map(e=>e.getBoundingClientRect());
 const others=[...document.querySelectorAll('#hangar button:not(#gcRank):not(#gcAchB),#hangar .shipcap b,#hangar .shipcap small,#slots > *,#hangar .dots')].filter(e=>e.offsetParent!==null&&!e.hidden).map(e=>e.getBoundingClientRect()).filter(r=>r.width&&r.height);
 const hit=(a,b)=>a.left<b.right-0.5&&b.left<a.right-0.5&&a.top<b.bottom-0.5&&b.top<a.bottom-0.5;
 let over=0,out=0;for(const a of bs){if(a.left<0||a.top<0||a.right>innerWidth||a.bottom>innerHeight)out++;for(const o of others)if(hit(a,o))over++}
 return {n:bs.length,over,out,sw:document.documentElement.scrollWidth>innerWidth+1?1:0}}"""
pp = write_build(src)
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in SIZES:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
        ctx.add_init_script('window.__NOFX=true;' + STUB)
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + pp); pg.wait_for_timeout(600)
        pg.evaluate(HANGAR, 1); pg.wait_for_timeout(300)
        has = pg.evaluate("()=>!!document.getElementById('gcBtns')")
        before = pg.evaluate(POS)
        if OUT: pg.screenshot(path=os.path.join(OUT, f'{w}-off.png'))
        if not has:
            print('old', w, 'no buttons'); ctx.close(); continue
        m0 = pg.evaluate(MEAS)
        pg.evaluate("()=>{window.APP_GAMECENTER=true;window.dispatchEvent(new Event('app-gamecenter'))}"); pg.wait_for_timeout(200)
        m1 = pg.evaluate(MEAS); after = pg.evaluate(POS)
        if OUT: pg.screenshot(path=os.path.join(OUT, f'{w}-on.png'))
        ok(m0['n'] == 0 and m1['n'] == 2, f'{w}x{h}：ログイン前は出ない・app-gamecenter のあとに2つ出る')
        ok(m1['over'] == 0 and m1['out'] == 0 and m1['sw'] == 0, f'{w}x{h}：重なり・はみ出しなし {m1}')
        ok(before == after, f'{w}x{h}：ボタンが出ても、ほかの部品は動かない')
        pg.click('#gcRank'); pg.click('#gcAchB')
        c = pg.evaluate('__calls'); ok(c == ['rank', 'ach'], f'{w}x{h}：押すと APP_RANKING・APP_ACHIEVEMENTS {c}')
        pg.evaluate(HANGAR, 0); pg.wait_for_timeout(300)
        ok(pg.evaluate("()=>document.getElementById('gcBtns').hidden"), f'{w}x{h}：案内（チュートリアル）の間は出ない')
        ok(errs == [], f'{w}x{h}：エラーなし {errs[:1]}')
        ctx.close()
    # レビュー
    for kills, retreat, want, msg in ((20, 'false', 1, '自己ベスト（20体）で1回'), (5, 'false', 0, '自己ベストでないときは呼ばない'), (20, 'true', 0, '撤退では呼ばない')):
        ctx = b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=1)
        ctx.add_init_script('window.__NOFX=true;' + STUB)
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('file://' + pp); pg.wait_for_timeout(600)
        pg.evaluate(HANGAR, 1); pg.wait_for_timeout(200)
        pg.evaluate(f"()=>{{const T=window.__T;window.__HOLD=true;const s=T.save,t0=T.TYPES[0];s.load[0]={{t:t0,d:0}};s.owned[t0]=9;T.startRun();const R=T.R;R.kills={kills};R.t=40;T.endRun(false,{retreat});}}")
        pg.wait_for_timeout(1200); early = pg.evaluate("__calls.filter(x=>x==='review').length")
        pg.wait_for_timeout(1500); n = pg.evaluate("__calls.filter(x=>x==='review').length")
        ok(early == 0 and n == want, f'{msg}（1.2秒 {early}・2.7秒 {n}）')
        ok(errs == [], 'エラーなし ' + ' '.join(errs[:1]))
        ctx.close()
    b.close()
print('NG', len(ng))
sys.exit(1 if ng else 0)
