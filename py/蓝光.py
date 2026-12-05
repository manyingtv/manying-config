# 蓝光 v4.0 · 2026-11-15（诊断升全程分步版、放简介末尾，与自研四站统一；播放逻辑与 v3.2 一致）
# -*- coding: utf-8 -*-
"""
蓝光资源 TVBox Python 爬虫 (type=3)
站点: https://lgzyz.xyz/   接口: https://lgapi.xyz/api.php/provide/vod/

为什么以前的 py 能进页面、点播放却不出画面?
  详情接口给的播放地址是 https://lgvideo.xyz/player/xxxx
  那不是视频文件, 只是一个播放页, 而且直接请求它会 403。
  以前的 py 把这个地址当直链 parse=0 返回, 播放器拿到的只是一个
  几十 KB 的网页, 所以测速只有几十~100+KB/s, 永远不出画面。

这个版本 (v3) 的做法:
  0) 第一线路"蓝光直链": 在 py 里模拟播放器验证流程取真流 parse=0 播
     (详见文件后半段 _resolve_direct 的注释), 失败自动回退线路2。
  1) 列表/分类/详情/搜索全部走官网公开的 MacCMS JSON 接口 (ac=detail)。
  2) v1 走 vv00 解析页单独嗅探会失败: 那个播放器不是独立工作的,
     它要靠外层 CMS 页面里装好的播放器组件配合完成验证, 单独打开
     它, 盒子就会报 "播放页打不开, 或者页面里没有找到视频"。
  3) v2 改走站点官方演示站的播放页:
     https://yanshi.lgzyz.xyz/index.php/vod/play/id/<vod_id>/sid/1/nid/<集数>.html
     演示站是装好官方播放器的 MacCMS 站, vod_id 和集数序号与采集
     接口完全一致 (已实测对上)。详情里给两条线路:
       线路1 蓝光演示站: 上面的演示站播放页, 优先用这条嗅探;
       线路2 蓝光解析页: https://vv00.xyz/?url=<播放页地址>, 备用。
     两条都以 parse=1 / jx=1 返回, 让 TVBox 在盒子本机的
     WebView(真实浏览器环境)里打开页面嗅探真正的 m3u8。
  4) manualVideoCheck 已把站点的 playback 跳转地址也认作视频,
     避免嗅探到了真流却因为地址不带 .m3u8 后缀被丢掉。

协议/域名又换了怎么办? 只改下面 CONFIG 三行即可, 逻辑不用动。

v3.2 (2026-11-13): 直链验证失败自动换新会话重试 3 次 (治"有时打不开");
详情只留蓝光直链一条线 (演示站/解析页嗅探线路在盒子上从未成功, 去掉防误点,
仅保留为直链全失败时的内部自动回退)。v3.1 为上一版盒子实测通过版。

v3.3 (2026-11-13): 专治盒子实测症状"验证成功, 播放地址加载失败"——boom 验证
能过, 坏在取流/交给播放器之后 (分片 CDN 防盗链按 Referer 拒绝、或节点已死)。
改法只动播放后半段, 列表/详情/验证前 3 步不动: 每次拿到 m3u8 不再直接交
播放器, 先在盒子本机体检 (见 _probe_stream): 三种 header 变体
(A=UA+vv00 Referer / B=只 UA 无 Referer / C=UA+lgvideo Referer) 依次探
列表+第一个分片, 哪种全通就用哪种 header 返回, 不再写死 vv00 Referer;
体检不过就换新会话重试 (=顺带换节点), DIAG 里记录每次的体检结果和胜出
变体的分片首字节耗时 (ms), 多次体检通过时返回最快的一条, 顺带治"卡"。

v3.4 (2026-11-13) 极速版: v3.3 在盒子上实测第一次体检能过、能拿到可用直链,
但播放器接着仍报"链接超时"; 且 v3.3 为挑最快要多跑尝试, 起播等待偏长。
一次性会话/链接有时效, 验证通过后拖得越久越容易超时掉线, 本版专压耗时:
1) 首通即播: 第一次尝试验证+体检一过立刻返回, 不再收集候选、比耗时;
2) 超时压缩: 验证每步 25s→12s, 体检单请求 8s→5s、整轮 24s→12s,
   重试间隔 1.5s→0.8s (仍最多 3 次);
3) 直链成功时把"点播到返回总耗时 (秒)"拼进 DIAG, 盒子上能核对多快。
协议、验证算法、体检的三种 header 变体逻辑与判定标准均与 v3.3 相同。

v3.5 (2026-11-13) 速度门槛版已试并撤回: 给体检加过 1000ms 速度门槛
(慢节点自动换), 但盒子实测当晚节点普遍慢, 每次都要跑满 3 次才返回,
起播反而比 v3.4 久, Kevin 感觉没 v3.4 好, 2026-11-13 21:59 拍板换回
v3.4。门槛版另存为 languang_v35_门槛版备份.py, 需要时再取。

v3.6 (2026-11-14) 自动换源版: Kevin 次日网络好时复测, 仍是 v3.2 的
播放速度最好, 拍板以 v3.2 取流方式为底 (验证成功直接给地址, 不体检、
不挑节点), 只加一样: 自动换源。点播时连跑最多 3 次独立验证 (每次新
会话多半落到不同 CDN 节点), 凑齐互不相同的直链后以多地址形式一次
交给播放器 (蓝光①②③), 当前一条卡死/报错时播放器自动跳下一条,
效果等同手动退出重进换节点, 但不用退出。只凑到 1 条时按 v3.2 原样
返回单地址; 3 次全失败仍回退演示站嗅探。凑后备期间总耗时超过约
7 秒就收手, 不无限拖起播。_resolve_direct/_probe_stream (v3.3/v3.4
的体检路径) 自本版起不再被 playerContent 调用, 保留备查。

v3.7 (2026-11-14) 并行快起版: Kevin 强调要起播速度快——v3.6 的串行
备线把起播拖慢了。本版把 3 路验证改为同时并行跑 (_resolve_once 每
次自带独立会话/cookie、无共享状态, 可安全并发), 谁先成功谁排前面
(蓝光①=最快返回的那路), 第一条到手后只再等 1.2 秒收尾其余路,
总等待封顶 10 秒。效果: 起播约等于单次验证的时间 (通常比 v3.2 串
行单试还稳), 后备线同时就位、自动换源不变。线程起不来时自动退回
单次验证 (等同 v3.2)。

退回 v3.2 (2026-11-14): Kevin 盒子实测 v3.7——播放器里根本没有
蓝光①②③选项、也不会自动跳线 (他的 App 不认 playerContent 返回
多地址这套), 拍板退回 v3.2。本文件已恢复 v3.2 的行为: 单趟验证、
失败换新会话重试 3 次 (间隔 1.5 秒)、每步超时 25 秒、header 写死
UA + vv00 Referer、无体检、无并行、无多地址; _probe_stream 与
_resolve_multi 已删除, v3.7 另存 languang_v37_备份.py 备查。
当前文件即 v3.2 (恢复版)。
"""
import json
import re
import socket
import sys
import threading
import urllib.parse
import urllib.request

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:  # 本地调试时没有 TVBox 环境
    class BaseSpider(object):
        def log(self, msg):
            print(msg)

# ================= CONFIG: 协议变了只改这里 =================
CONFIG = {
    # 采集接口域名 (主站 lgzyz.xyz, 接口是单独的 lgapi.xyz)
    'api': 'https://lgapi.xyz/api.php/provide/vod/',
    # 官网公告的视频解析/播放页 (主站首页公告: https://vv00.xyz?url=)
    'parse': 'https://vv00.xyz/?url=',
    # 播放页域名, 详情里 vod_play_url 给的就是这个域名下的 /player/xxxx
    'player_host': 'https://lgvideo.xyz/',
    # 官方演示站 (装好官方播放器的 MacCMS 站, 播放页靠它嗅探)
    'demo': 'https://yanshi.lgzyz.xyz',
    'referer': 'https://lgzyz.xyz/',
}
DIAG = {'msg': '尚未播放过'}
# v4.0: 全程分步诊断(与自研四站统一标准): 每步一条, 详情页「简介」末尾展示
DIAG_STEPS = []


def _diag(step, ok, note=''):
    entry = '%s %s %s' % (step, 'OK' if ok else '失败', note or '')
    DIAG_STEPS.append(entry.strip())
    del DIAG_STEPS[:-12]

UA = ('Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36')
HEADER = {'User-Agent': UA, 'Referer': CONFIG['referer']}
# ===========================================================



# ================= 自检(分类版) =================
_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_check_host(u):
    from urllib.parse import urlparse
    p = urlparse(u if "://" in u else "http://" + u)
    host = p.hostname or ""
    port = p.port or (443 if p.scheme == "https" else 80)
    s = socket.create_connection((host, port), timeout=6)
    s.close()
    return "%s:%d" % (host, port)


def _jc_run(sp):
    lines = []

    def add(t):
        lines.append(t)

    # 1) 域名连通
    try:
        hosts = ["https://lgapi.xyz", "https://lgzyz.xyz"]
    except Exception:
        hosts = []
    for u in hosts:
        if not u:
            continue
        try:
            hp = _jc_check_host(u)
            add("✅ 域名连通: %s 能连上" % hp)
        except Exception as e:
            add("❌ 域名连通: %s (%s)" % (u, str(e)[:60]))
    # 2) 分类表
    cls = []
    try:
        home = sp.homeContent(False)
        cls = [c for c in (home.get("class") or [])
               if str(c.get("type_id")) != "jc"]
        if cls:
            add("✅ 分类表: %d 个分类" % len(cls))
        else:
            add("❌ 分类表: 没取到分类")
    except Exception as e:
        add("❌ 分类表: " + str(e)[:100])
    # 3) 分类片单
    vids = []
    if cls:
        tid = str(cls[0].get("type_id"))
        tname = cls[0].get("type_name", "")
        try:
            cat = sp.categoryContent(tid, "1", False, None)
            vids = cat.get("list") or []
            if vids:
                add("✅ 分类片单: 「%s」第1页 %d 条" % (tname, len(vids)))
            else:
                add("❌ 分类片单: 「%s」第1页没取到" % tname)
        except Exception as e:
            add("❌ 分类片单: " + str(e)[:100])
    else:
        add("❌ 分类片单: 无分类可测")
    # 4) 详情
    det = None
    if vids:
        vid = str(vids[0].get("vod_id") or "")
        vname = vids[0].get("vod_name", "")
        try:
            d = sp.detailContent([vid])
            dl = d.get("list") or []
            if dl and (dl[0].get("vod_play_url") or dl[0].get("vod_play_from")):
                det = dl[0]
                add("✅ 详情: 《%s》有播放线路" % vname)
            else:
                add("❌ 详情: 《%s》没取到线路" % vname)
        except Exception as e:
            add("❌ 详情: " + str(e)[:100])
    else:
        add("❌ 详情: 无片单可测")
    # 5) 播放
    if det:
        try:
            fu = det.get("vod_play_url", "") or ""
            first = fu.split("#")[0]
            ep = first.split("$", 1)[1] if "$" in first else first
            flag = (det.get("vod_play_from", "") or "").split("$$$")[0]
            pr = sp.playerContent(flag, ep, None)
            u = (pr.get("url") or "") if isinstance(pr, dict) else ""
            if u:
                add("✅ 播放: 第一线第一集取到地址")
            else:
                msg = str(pr.get("msg", ""))[:60] if isinstance(pr, dict) else ""
                add("❌ 播放: 第一线第一集没取到" + (": " + msg if msg else ""))
        except Exception as e:
            add("❌ 播放: " + str(e)[:100])
    else:
        add("❌ 播放: 无详情可测")
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    threading.Thread(target=_jc_run, args=(sp,), daemon=True).start()


class Spider(BaseSpider):
    def getName(self):
        return '蓝光资源'

    def init(self, extend=''):
        pass

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        if '.m3u8' in u or '.mp4' in u or '.mkv' in u or '.ts' in u:
            return True
        # 播放页验证通过后跳转的 playback 地址不带后缀, 也要认作视频
        if 'action=playback' in u or '/playback' in u:
            return True
        return False

    def manualVideoCheck(self):
        return True

    # ---------- 基础请求 ----------
    def _get_json(self, params):
        url = CONFIG['api'] + '?' + urllib.parse.urlencode(params)
        try:
            if hasattr(self, 'fetch'):
                r = self.fetch(url, headers=HEADER)
                text = r.text
            else:
                raise RuntimeError('no fetch')
        except Exception:
            req = urllib.request.Request(url, headers=HEADER)
            with urllib.request.urlopen(req, timeout=20) as resp:
                text = resp.read().decode('utf-8', 'ignore')
        return json.loads(text)

    def _vod_brief(self, v):
        return {
            'vod_id': str(v.get('vod_id', '')),
            'vod_name': v.get('vod_name', ''),
            'vod_pic': v.get('vod_pic', ''),
            'vod_remarks': v.get('vod_remarks', '') or v.get('vod_time', ''),
        }

    # ---------- 首页 ----------
    def homeContent(self, filter):
        try: _jc_start(self)
        except Exception: pass
        result = {}
        try:
            data = self._get_json({'ac': 'list', 'pg': 1})
            classes = []
            seen = set()
            for c in data.get('class', []):
                tid = str(c.get('type_id', ''))
                if tid and tid not in seen:
                    seen.add(tid)
                    classes.append({'type_id': tid,
                                    'type_name': c.get('type_name', '')})
            result['class'] = classes
            _diag('首页分类', True, '%d类' % len(classes))
        except Exception as e:
            self.log('homeContent class error: %s' % e)
            _diag('首页分类', False, str(e)[:40])
            result['class'] = []
        try:
            data = self._get_json({'ac': 'detail', 'pg': 1})
            result['list'] = [self._vod_brief(v) for v in data.get('list', [])]
            _diag('首页列表', True, '%d条' % len(result['list']))
        except Exception as e:
            self.log('homeContent list error: %s' % e)
            _diag('首页列表', False, str(e)[:40])
            result['list'] = []
        try:
            result['class'] = [{'type_id': 'jc', 'type_name': '🔧检测'}] + (result.get('class') or [])
        except Exception:
            pass
        return result

    def homeVideoContent(self):
        try:
            data = self._get_json({'ac': 'detail', 'pg': 1})
            return {'list': [self._vod_brief(v) for v in data.get('list', [])]}
        except Exception:
            return {'list': []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        try:
            data = self._get_json({'ac': 'detail', 't': tid, 'pg': pg})
            _diag('分类', True, '第%s页 %d条' % (pg, len(data.get('list', []))))
            return {
                'list': [self._vod_brief(v) for v in data.get('list', [])],
                'page': int(data.get('page', pg)),
                'pagecount': int(data.get('pagecount', 1)),
                'limit': int(data.get('limit', 20)),
                'total': int(data.get('total', 0)),
            }
        except Exception as e:
            self.log('categoryContent error: %s' % e)
            _diag('分类', False, str(e)[:40])
            return {'list': [], 'page': int(pg), 'pagecount': 1,
                    'limit': 20, 'total': 0}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "蓝光检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        try:
            data = self._get_json({'ac': 'detail', 'ids': vid})
            lst = data.get('list', [])
            if not lst:
                _diag('详情接口', False, '无数据')
                return {'list': []}
            _diag('详情接口', True, '')
            v = lst[0]
            vod = {
                'vod_id': str(v.get('vod_id', '')),
                'vod_name': v.get('vod_name', ''),
                'vod_pic': v.get('vod_pic', ''),
                'vod_remarks': v.get('vod_remarks', ''),
                'vod_year': v.get('vod_year', ''),
                'vod_area': v.get('vod_area', ''),
                'vod_lang': v.get('vod_lang', ''),
                'vod_actor': v.get('vod_actor', ''),
                'vod_director': v.get('vod_director', ''),
                'type_name': v.get('type_name', '') or v.get('vod_class', ''),
                'vod_content': re.sub(r'<[^>]+>', '', v.get('vod_content', '') or v.get('vod_blurb', '')),
                'vod_play_from': '',
                'vod_play_url': '',
            }
            # 原始播放列表: 第1集$https://lgvideo.xyz/player/xxxx#第2集$...
            raw = (v.get('vod_play_url', '') or '').split('$$$')[0]
            eps = []
            for part in raw.split('#'):
                if '$' in part:
                    name, purl = part.split('$', 1)
                    eps.append((name.strip(), purl.strip()))
                elif part.strip():
                    eps.append((part.strip(), ''))
            vod_id = str(v.get('vod_id', ''))
            # v3.2: 详情只留"蓝光直链"一条线。演示站/解析页线路靠盒子嗅探,
            # 在盒子上从未成功过, 留着只会误点; id 里仍带 @@@演示站地址,
            # 直链验证重试 3 次全失败时, playerContent 内部自动回退嗅探兜底。
            line_direct = []
            for i, (name, purl) in enumerate(eps, start=1):
                if not purl:
                    continue
                demo_url = '%s/index.php/vod/play/id/%s/sid/1/nid/%d.html' % (
                    CONFIG['demo'], vod_id, i)
                line_direct.append('%s$%s@@@%s' % (name, purl, demo_url))
            if line_direct:
                # v4.0: 全程分步诊断放简介末尾(步骤列表+播放最近结果),
                # 不做线路不做集, 主线路保持单线, 集名只剩"第N集"。
                _diag('详情', True, '集数%d' % len(line_direct))
                steps = list(DIAG_STEPS) + ['播放：' + DIAG['msg']]
                vod['vod_content'] = (vod['vod_content'] + '\n\n【诊断】' + '；'.join(steps)).strip()
                vod['vod_play_from'] = '蓝光直链'
                vod['vod_play_url'] = '#'.join(line_direct)
            return {'list': [vod]}
        except Exception as e:
            self.log('detailContent error: %s' % e)
            _diag('详情', False, str(e)[:40])
            return {'list': []}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg='1'):
        try:
            data = self._get_json({'ac': 'detail', 'wd': key, 'pg': pg})
            _diag('搜索', True, '%d条' % len(data.get('list', [])))
            return {'list': [self._vod_brief(v) for v in data.get('list', [])],
                    'page': int(data.get('page', 1))}
        except Exception as e:
            self.log('searchContent error: %s' % e)
            _diag('搜索', False, str(e)[:40])
            return {'list': [], 'page': 1}

    # ---------- 播放 (关键) ----------
    # v3: 线路"蓝光直链"在 py 里模拟播放器的验证流程, 拿到真流后 parse=0 直播。
    # 验证协议要点 (实测自站点的播放器流程):
    #   1. GET vv00 播放页 -> session, videoUrl(带session的 playback 地址), deviceToken
    #   2. GET /godoo/hishow.php?session= -> NONCE, VERIFY_CHANNEL, 本次会话专属的
    #      proof 算法 (每次随机, 必须从这次的 JS 里现解析, 不能写死)
    #   3. 按父页面(演示站)的身份组装指纹 payload POST /godoo/boom.php
    #   4. 验证通过后 GET playback 地址, 从返回里提取 m3u8
    # 全部请求必须同 IP 同 UA 串行走完 (session 绑 IP), 所以用一个 Session。
    # 任一步失败都回退到演示站嗅探, 不让用户吃白屏。

    _CANVAS_FP = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAARgAAAA8CAIAAAAypjJPAADFNklEQVR4nAAFQPq/AOfu52Fe818w5JtILhXK51AHIB4SYXsP7afhZHeW/wIr6o7QKoKhdZMPIzfNN5TFIggAbWsa8MDL1iVliqwsn6oH0TxEfjMFHu75WmDlYUPWxDvK12'
    _CANVAS_NOISE = 'RMvhsO7Qt5UCH2vXuc6vVoEWejUSPQ0YzPxAJj7/kDHgBMcZa8i+dHt3KSwO93BWeBr1RSi3gC3N5cD6pVZ3isroJ9GLOxt98TSNncFnnLbCugh7EtxO3HQeEOhu9Sj3mvwXs+5GBhRzruMAAAAASUVORK5CYII='
    _GPU = 'ANGLE (ARM, Mali-G78, OpenGL ES 3.2)'
    _SCREEN = '1080x2400x24'

    def _proof_fn(self, js):
        m = re.search(r'proof:\s*\(function\(\)\{(.*?)\}\)\(\)', js, re.S)
        if not m:
            return None
        code = m.group(1)
        seedm = re.search(r'var\s+(\w+)\s*=\s*(0x[0-9a-fA-F]+)', code)
        if not seedm:
            return None
        var, seed = seedm.group(1), int(seedm.group(2), 16)
        body = code[seedm.end():]
        retm = re.search(r'return\s*\(\((\w+)\s*\^\s*(0x[0-9a-fA-F]+)\)', body)
        final_xor = int(retm.group(2), 16) if retm else 0
        if 'return' in body:
            body = body[:body.find('return')]
        ops = []
        for stmt in body.split(';'):
            mm = re.search(re.escape(var) + r'\s*=\s*(.*)$', stmt.strip(), re.S)
            if not mm:
                continue
            rhs = mm.group(1)
            if 'charCodeAt' in rhs:
                ops.append(('char', 0))
            elif 'Math.imul' in rhs:
                ops.append(('mul', int(re.search(r'Math\.imul\([^,]+,\s*(0x[0-9a-fA-F]+)\)', rhs).group(1), 16)))
            elif '<<' in rhs and '>>>' in rhs:
                ops.append(('rotl', int(re.search(r'<<\s*(\d+)', rhs).group(1))))
            elif re.search(re.escape(var) + r'\s*\+\s*0x', rhs):
                ops.append(('add', int(re.search(r'\+\s*(0x[0-9a-fA-F]+)', rhs).group(1), 16)))
            elif re.search(re.escape(var) + r'\s*-\s*0x', rhs):
                ops.append(('sub', int(re.search(r'-\s*(0x[0-9a-fA-F]+)', rhs).group(1), 16)))
            elif '^' in rhs:
                v = 0
                for c in re.findall(r'0x[0-9a-fA-F]+', rhs):
                    v ^= int(c, 16)
                ops.append(('xor', v))
        M = 0xffffffff

        def run(host):
            s = seed
            for ch in host:
                for op, val in ops:
                    if op == 'char':
                        s = (s ^ (ord(ch) & 255)) & M
                    elif op == 'mul':
                        s = (s * val) & M
                    elif op == 'add':
                        s = (s + val) & M
                    elif op == 'sub':
                        s = (s - val) & M
                    elif op == 'xor':
                        s = (s ^ val) & M
                    elif op == 'rotl' and val:
                        s = (((s << val) | (s >> (32 - val))) & M)
            return format((s ^ final_xor) & M, 'x')
        return run

    def _device_id(self):
        raw = '%s|%s|%s|8|-480' % (self._CANVAS_FP, 'ARM, Mali-G78, OpenGL ES 3.2', self._SCREEN)
        h = 0
        for ch in raw:
            h = ((h << 5) - h) + ord(ch)
            h = ((h + 2 ** 31) % 2 ** 32) - 2 ** 31
        return str(h)

    def _resolve_once(self, player_url):
        """单次模拟验证取真流 (urllib 会话版, 不依赖 requests), 成功返回 m3u8, 失败返回 None.
        每一步结果写入 DIAG, 详情页「简介」末尾会显示, 方便在盒子上定位卡点。
        v3.2 起由 _resolve_direct 包一层重试, 本函数只管跑一趟完整会话。"""
        import urllib.request, urllib.error, http.cookiejar
        diag = []

        def fetch_raw(opener, url, method='GET', data=None, headers=None):
            h = {'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'}
            if headers:
                h.update(headers)
            req = urllib.request.Request(url, data=data, headers=h, method=method)
            try:
                with opener.open(req, timeout=25) as r:
                    return r.status, dict(r.headers), r.geturl(), r.read().decode('utf-8', 'ignore')
            except urllib.error.HTTPError as e:
                try:
                    body = e.read().decode('utf-8', 'ignore')
                except Exception:
                    body = ''
                return e.code, dict(e.headers or {}), url, body

        try:
            host = 'yanshi.lgzyz.xyz'
            origin = 'https://' + host
            page_url = 'https://vv00.xyz/?url=' + player_url
            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            # 1. 播放页
            st, hd, eff, html = fetch_raw(opener, page_url, headers={'Accept': 'text/html,application/xhtml+xml'})
            diag.append('页%s' % st)
            if st != 200:
                DIAG['msg'] = ' '.join(diag) + ' 播放页被拒'
                self.log('v31 ' + DIAG['msg'])
                return None
            msess = re.search(r'hishow\.php\?session=([a-f0-9]+)', html)
            mvideo = re.search(r'videoUrl:\s*"([^"]+)"', html)
            if not msess or not mvideo:
                DIAG['msg'] = ' '.join(diag) + ' 页里无session'
                return None
            session = msess.group(1)
            video_rel = mvideo.group(1).replace('\\/', '/')
            # 2. 验证脚本
            st, hd, eff, js = fetch_raw(opener, 'https://vv00.xyz/godoo/hishow.php?session=' + session,
                                   headers={'Accept': '*/*', 'Sec-Fetch-Dest': 'script',
                                            'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Site': 'same-origin',
                                            'Referer': page_url})
            diag.append('脚本%s/%d' % (st, len(js)))
            if st != 200 or len(js) < 1000:
                DIAG['msg'] = ' '.join(diag) + ' 验证脚本被拒'
                return None

            def grab(pat):
                mm = re.search(pat, js)
                return mm.group(1) if mm else ''
            nonce = grab(r"var NONCE = '([^']+)'")
            channel = grab(r"var VERIFY_CHANNEL = '([^']+)'")
            devtok = grab(r"var DEVICE_TOKEN\s*=\s*['\"]([^'\"]+)['\"]") or grab(r'"deviceToken":"([a-f0-9]{64})"')
            try:
                rand_keys = json.loads(grab(r'var RANDOM_INDICATORS = (\[[^]]*\])'))
            except Exception:
                rand_keys = []
            try:
                core_keys = json.loads(grab(r'var CORE_INDICATORS = (\[[^]]*\])'))
            except Exception:
                core_keys = []
            proof_fn = self._proof_fn(js)
            if not nonce or not channel or proof_fn is None:
                DIAG['msg'] = ' '.join(diag) + ' 脚本解析失败'
                return None
            all_ind = {
                'webglRenderer': 'Google Inc. (ARM) / ' + self._GPU,
                'webglVendor': 'Google Inc. (ARM)',
                'platform': 'Linux armv8l', 'language': 'zh-CN',
                'touchSupport': 1, 'screenInfo': self._SCREEN,
                'fontList': 'Roboto', 'plugins': '', 'mimeTypes': 2,
                'timezone': -480, 'deviceMemory': 8, 'hardwareConcurrency': 8,
                'audioFingerprint': '48000:2', 'canvasNoise': self._CANVAS_NOISE,
            }
            payload = {
                'sessionId': session, 'isTop': True, 'isRealBrowser': True,
                'isTrusted': False, 'deviceId': self._device_id(),
                'deviceToken': devtok, 'domain': host, 'channel': channel,
                'proof': proof_fn(host), 'origin': origin, 'ancestors': origin,
                'coreIndicators': {k: all_ind.get(k, '') for k in core_keys},
                'randomIndicators': {k: all_ind.get(k, '') for k in rand_keys},
                'probe': {
                    'webdriver': False, 'cdp': False, 'autoGlobals': '', 'brave': False,
                    'uaBrands': 'Not/A)Brand/8,Chromium/126,Google Chrome/126',
                    'uaPlatform': 'Android', 'featMissing': 0, 'canvasKat': 'ok',
                    'fonts': 'Roboto,Noto Sans CJK SC', 'tzOff': -480,
                    'tzName': 'Asia/Shanghai', 'h264': 'probably', 'cores': 8,
                    'glHash': '9f3ac41d',
                },
            }
            # 3. 验证
            st, hd, eff, resp = fetch_raw(opener, 'https://vv00.xyz/godoo/boom.php', method='POST',
                                     data=json.dumps({'payload': payload, 'nonce': nonce}).encode('utf-8'),
                                     headers={'Content-Type': 'application/json', 'Referer': page_url,
                                              'Origin': 'https://vv00.xyz', 'Accept': '*/*',
                                              'Sec-Fetch-Dest': 'empty', 'Sec-Fetch-Mode': 'cors',
                                              'Sec-Fetch-Site': 'same-origin'})
            ok = False
            try:
                ok = bool(json.loads(resp).get('success'))
            except Exception:
                pass
            diag.append('验证%s%s' % (st, '成功' if ok else '失败' + resp[:40].replace('\n', ' ')))
            if not ok:
                DIAG['msg'] = ' '.join(diag)
                self.log('v31 ' + DIAG['msg'])
                return None
            # 4. 取播放流
            pb = urllib.parse.urljoin('https://vv00.xyz/', video_rel)
            st, hd, eff, body = fetch_raw(opener, pb, headers={'Accept': '*/*', 'Referer': page_url})
            diag.append('流%s' % st)
            mm = re.search(r'https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', body)
            if mm:
                DIAG['msg'] = ' '.join(diag) + ' 找到m3u8@' + urllib.parse.urlparse(mm.group(0)).netloc
                return mm.group(0).replace('\\/', '/')
            if '.m3u8' in eff:
                DIAG['msg'] = ' '.join(diag) + ' 跳转m3u8@' + urllib.parse.urlparse(eff).netloc
                return eff
            if body.lstrip().startswith('#EXTM3U'):
                DIAG['msg'] = ' '.join(diag) + ' 流本身是m3u8'
                return pb
            mm = re.search(r'["\'](https?://[^"\']+?\.m3u8[^"\']*)["\']', body)
            if mm:
                DIAG['msg'] = ' '.join(diag) + ' 二段m3u8@' + urllib.parse.urlparse(mm.group(1)).netloc
                return mm.group(1).replace('\\/', '/')
            DIAG['msg'] = ' '.join(diag) + ' 流里无m3u8:' + body[:40].replace('\n', ' ')
            self.log('v31 ' + DIAG['msg'])
            return None
        except Exception as e:
            DIAG['msg'] = (' '.join(diag) + ' 异常:' + repr(e)[:60]).strip()
            self.log('v31 ' + DIAG['msg'])
            return None

    def _resolve_direct(self, player_url):
        """v3.2: 直链入口。_resolve_once 单趟验证, 失败自动换全新会话
        重试, 最多 3 次, 间隔 1.5 秒; 成功即返回 (m3u8, header),
        header 写死 UA + vv00 Referer (不体检、不挑节点); 3 次全失败
        返回 None (playerContent 回退演示站嗅探)。每次尝试结果拼进
        DIAG。(2026-11-14 由 v3.7 恢复回本版, 详见文件头。)"""
        import time
        notes = []
        for attempt in range(1, 4):
            r = self._resolve_once(player_url)
            base = DIAG.get('msg', '')
            notes.append('第%d次[%s]' % (attempt, base))
            if r:
                DIAG['msg'] = ' '.join(notes)
                self.log('v32 resolve ok: ' + DIAG['msg'])
                hdr = {'User-Agent': UA, 'Referer': 'https://vv00.xyz/'}
                return r, hdr
            if attempt < 3:
                time.sleep(1.5)
        DIAG['msg'] = ' '.join(notes)
        self.log('v32 resolve failed: ' + DIAG['msg'])
        return None

    def playerContent(self, flag, id, vipFlags):
        if str(id or "").startswith("jc"):
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': HEADER,
                    'msg': '这是检测结果，不是播放地址'}
        raw = (id or '').strip()
        fallback_demo = ''
        url = raw
        if '@@@' in raw:
            url, fallback_demo = raw.split('@@@', 1)
        low = url.lower()
        if '.m3u8' in low or '.mp4' in low or '.mkv' in low:
            _diag('播放', True, '地址本身是直链')
            return {'parse': 0, 'playUrl': '', 'url': url, 'header': HEADER}
        # 蓝光直链线路: 原始 /player/xxxx 地址, 先走 v3 验证取直链
        if 'lgvideo.' in low or '蓝光直链' in (flag or ''):
            res = self._resolve_direct(url)
            if res:
                direct, direct_header = res
                _diag('播放', True, '验证取直链成功')
                return {'parse': 0, 'playUrl': '', 'url': direct,
                        'header': direct_header}
            _diag('播放', False, '直链失败, 回退嗅探兜底')
            self.log('v32 direct failed after retries, fallback demo sniff')
            if fallback_demo:
                url = fallback_demo
                low = url.lower()
        header = dict(HEADER)
        if 'yanshi.' in low or '/index.php/vod/play/' in low:
            play_page = url
            header['Referer'] = CONFIG['demo'] + '/'
        elif 'vv00.' in low:
            play_page = url
        elif url.startswith('http'):
            play_page = CONFIG['parse'] + url
        elif url:
            play_page = CONFIG['parse'] + CONFIG['player_host'] + 'player/' + url.lstrip('/')
        else:
            play_page = ''
        return {
            'parse': 1,
            'jx': 1,
            'playUrl': '',
            'url': play_page,
            'flag': flag,
            'header': header,
        }

    def localProxy(self, param):
        return [200, 'video/MP2T', b'']
