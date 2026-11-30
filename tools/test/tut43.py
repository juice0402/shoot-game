"""はじめの案内を連打しても止まらない（#43・11/30 App Store の審査 2.1(a)「先に進めなかった」・しょーくん「連打しまくったら進めなくなった」）
- python3 tools/test/tut43.py        … ぜんぶ（3分くらい）
- 見ること
  1. 連打（2本指と横に払う指もまぜる＝multi。Chromium は2本指が重なるとタップにならないので、そのあとふつうに押す）：新しいセーブで タイトル → 遊び方 → あいさつ → ①〜④ → 出撃 を、iPad の縦（アプリの拡大のあと 631×908）と横（1180×820）で
     押す所を連打（target）・画面のあちこちもまぜて連打（rand）・2本指で交互に（multi）して、40秒以内に出撃できる。エラーなし
     出撃のときに、スタンダード機にレーザーがついている（ほかの機体に切りかわっていない）
  1b. 最初から＋連打：案内を終えたセーブで「最初から」→ 同じように連打して出撃まで（穴が画面の外に出たままにならない）
  2. 最初から：案内を終えたあと「最初から」→ あいさつ → ①の幕と穴が出る（前は毎フレームの案内が止まったままだった）
  3. 案内の中でエラーが出ても、毎フレームの案内が止まらず、最後まで進める
  4. 押す所が画面の外やほかの物の下なら幕を出さない（押せない幕で止めない）
- 動きの飾り（fx）は止めない（実機と同じ）。WebKit はここにないので Chromium のタッチ（iPad の大きさ）で見る
"""
import os, sys, time, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness14 import write_build
from playwright.sync_api import sync_playwright
ng = []
def ok(c, m):
    print(('ok  ' if c else 'NG  ') + m);
    if not c: ng.append(m)

STATE = """()=>{const v=id=>{const e=document.getElementById(id);return !!e&&!e.hidden&&getComputedStyle(e).display!=='none'};
 const d=document.getElementById('tutDim'),c=document.getElementById('comm');const h=v('tutDim')?d.children[0].getBoundingClientRect():null;
 return {title:v('title'),how:v('howto'),sortie:v('sortie'),wait:v('comm')&&/wait/.test(c.className),sheet:v('sheetBg'),
  hole:h?[h.left+h.width/2,h.top+h.height/2]:null,load:JSON.stringify(save.load),st:tutStep(),view:view}}"""
EXPOSE = [("showTitle();gcSync();", "showTitle();gcSync();Object.defineProperty(window,'save',{get:()=>save});Object.defineProperty(window,'view',{get:()=>view});window.tutStep=tutStep;")]

def page(b, pp, w, h):
    ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=True, is_mobile=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto('file://' + pp); pg.wait_for_timeout(400)
    return pg, errs

def mash(b, pp, w, h, seed, mode, burst=8, reset=False):
    random.seed(seed); pg, errs = page(b, pp, w, h)
    if reset:  # 案内を終えたあと「最初から」（11/30 しょーくんの iPad で止まった形）
        pg.evaluate("localStorage.setItem('shoot-proto-v1',JSON.stringify({tut:1,howto:1}))"); pg.reload(); pg.wait_for_timeout(400)
        pg.click('#resetBtn'); pg.click('#resetYes'); pg.click('#resetYes'); pg.wait_for_timeout(150)
    cdp = pg.context.new_cdp_session(pg) if mode == 'multi' else None
    def tap(x, y):
        if mode == 'multi':  # 2本指（1本目をおろす → 2本目をおろす → 2本目 → 1本目の順で上げる）と横に払う指をまぜてから、ふつうに押す
            x2, y2 = random.randint(20, w - 20), random.randint(20, h - 20)
            T = lambda pts: [{'x': px, 'y': py, 'id': i} for i, (px, py) in pts]
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': T([(1, (x, y))])})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': T([(1, (x, y)), (2, (x2, y2))])})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': T([(2, (x2, y2))])})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            if random.random() < 0.3:  # 横に払う（機体の切りかえのスワイプ）
                dx = random.choice([-90, 90])
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': T([(3, (x, y))])})
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': T([(3, (x + dx / 2, y))])})
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': T([(3, (x + dx, y))])})
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        pg.touchscreen.tap(x, y)
    t0 = time.time(); last = None; lastchg = time.time(); out = 0
    while time.time() - t0 < 40:
        s = pg.evaluate(STATE)
        if s['hole'] and not (0 <= s['hole'][0] < w and 0 <= s['hole'][1] < h):
            out += 1
            if out > 40: pg.context.close(); return ('HOLE-OUT', round(time.time() - t0, 1), s, errs)
        if s['sortie']:
            r = ('ok', round(time.time() - t0, 1), s); pg.context.close(); return r + (errs,)
        key = json.dumps(s, sort_keys=True)
        if key != last: last = key; lastchg = time.time()
        elif time.time() - lastchg > 8:
            pg.context.close(); return ('STUCK', round(time.time() - t0, 1), s, errs)
        if s['how']: tgt = pg.locator('#howNext').bounding_box(); tgt = (tgt['x'] + tgt['width'] / 2, tgt['y'] + tgt['height'] / 2) if tgt else None
        elif s['title']: tgt = pg.locator('#startBtn').bounding_box(); tgt = (tgt['x'] + tgt['width'] / 2, tgt['y'] + tgt['height'] / 2) if tgt else None
        elif s['wait']: tgt = (w / 2 + random.randint(-150, 150), h / 2 + random.randint(-200, 200))
        elif s['hole']: tgt = tuple(s['hole'])
        else: tgt = (random.randint(20, w - 20), random.randint(20, h - 20))
        for _ in range(burst):
            x, y = tgt if tgt else (w / 2, h / 2)
            if mode == 'rand' and random.random() < 0.3: x, y = random.randint(20, w - 20), random.randint(20, h - 20)
            try: tap(x, y)
            except Exception: pass
            pg.wait_for_timeout(random.choice([0, 5, 15, 30]))
        pg.wait_for_timeout(random.choice([0, 20, 60]))
    pg.context.close(); return ('TIMEOUT', 40, None, errs)

def hole_tap_through(pg, w, h, steps=6):
    """あいさつを進めて、穴を順に押して出撃まで（ふつうの速さ）"""
    for _ in range(8):
        if not pg.evaluate("document.getElementById('comm').className.includes('wait')&&!document.getElementById('comm').hidden"): break
        pg.mouse.click(w // 2, h // 2); pg.wait_for_timeout(350)
    for _ in range(steps):
        pg.wait_for_timeout(600); s = pg.evaluate(STATE)
        if s['sortie'] or not s['hole']: break
        pg.touchscreen.tap(*s['hole'])
    pg.wait_for_timeout(500); return pg.evaluate(STATE)

pp = write_build(patch=EXPOSE)
with sync_playwright() as p:
    b = p.chromium.launch()
    # 1. 連打
    for (w, h) in [(631, 908), (1180, 820)]:
        for mode in ('target', 'rand', 'multi'):
            for seed in range(3):
                r = mash(b, pp, w, h, seed, mode)
                good = r[0] == 'ok' and not r[3] and '"laser"' in r[2]['load'] and r[2]['view'] == 'standard'
                ok(good, f'連打 {w}x{h} {mode} {seed}：{r[0]} {r[1]}秒' + ('' if good else ' ' + json.dumps(r[2], ensure_ascii=False)[:300] + ' ' + ' '.join(r[3][:2])))
    # 1b. 最初から のあとに連打（しょーくんの iPad：砲台をつける画面で、吹き出しが前にあるのにどこも押せなくなった）
    for (w, h) in [(631, 908), (1180, 820)]:
        for mode in ('target', 'rand'):
            for seed in range(3):
                r = mash(b, pp, w, h, seed, mode, reset=True)
                good = r[0] == 'ok' and not r[3] and '"laser"' in r[2]['load']
                ok(good, f'最初から＋連打 {w}x{h} {mode} {seed}：{r[0]} {r[1]}秒' + ('' if good else ' ' + json.dumps(r[2], ensure_ascii=False)[:300] + ' ' + ' '.join(r[3][:2])))
    # 2. 最初から（案内を終えたセーブ → 最初から → あいさつ → ①）
    pg, errs = page(b, pp, 631, 908)
    pg.evaluate("localStorage.setItem('shoot-proto-v1',JSON.stringify({tut:1,howto:1}))"); pg.reload(); pg.wait_for_timeout(500)
    pg.click('#resetBtn'); pg.click('#resetYes'); pg.click('#resetYes'); pg.wait_for_timeout(200)
    pg.click('#startBtn')
    for _ in range(4): pg.click('#howNext'); pg.wait_for_timeout(60)
    pg.wait_for_timeout(700)
    ok(pg.evaluate("document.getElementById('comm').className.includes('wait')&&!document.getElementById('comm').hidden"), '最初から：整備士のあいさつがもう一度出る')
    for _ in range(6): pg.mouse.click(315, 450); pg.wait_for_timeout(300)
    pg.wait_for_timeout(500); s = pg.evaluate(STATE)
    ok(bool(s['hole']) and s['st'] == 1, '最初から：あいさつのあと①の幕と穴が出る')
    s = hole_tap_through(pg, 631, 908)
    ok(s['sortie'] and not errs, '最初から：穴を押して出撃まで進める ' + ' '.join(errs[:2]))
    pg.context.close()
    # 3. 案内の中でエラー（5〜8回目の tutGuide で投げる）→ 止まらない
    pe = write_build(patch=EXPOSE + [("function tutGuide(){\n", "function tutGuide(){window.__tg=(window.__tg||0)+1;if(window.__tg>=5&&window.__tg<9)throw new Error('test');\n")])
    pg, errs = page(b, pe, 631, 908)
    pg.click('#startBtn')
    for _ in range(4): pg.click('#howNext'); pg.wait_for_timeout(60)
    pg.wait_for_timeout(700); s = hole_tap_through(pg, 631, 908)
    ok(s['sortie'] and pg.evaluate('window.__tg') > 20, f"案内の中でエラーが出ても止まらない（tutGuide {pg.evaluate('window.__tg')} 回）")
    pg.context.close()
    # 4. 押す所がほかの物の下なら幕を出さない
    pg, errs = page(b, pp, 631, 908)
    pg.click('#startBtn')
    for _ in range(4): pg.click('#howNext'); pg.wait_for_timeout(60)
    pg.wait_for_timeout(700)
    for _ in range(6): pg.mouse.click(315, 450); pg.wait_for_timeout(300)
    pg.wait_for_timeout(400)
    pg.evaluate("(()=>{const c=document.createElement('div');c.id='cover43';c.style.cssText='position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,.1)';document.body.appendChild(c)})()")
    pg.wait_for_timeout(300)
    ok(pg.evaluate("document.getElementById('tutDim').hidden"), '押す所がほかの物の下なら幕を出さない')
    pg.evaluate("document.getElementById('cover43').remove()"); pg.wait_for_timeout(300)
    ok(not pg.evaluate("document.getElementById('tutDim').hidden"), 'ほかの物がなくなれば幕がもどる')
    pg.context.close()
    b.close()
print('NG', len(ng))
sys.exit(1 if ng else 0)
