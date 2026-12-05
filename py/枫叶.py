# -*- coding: utf-8 -*-
"""枫叶4K: 分类/首页走站内 ajax 数据口(/index.php/ajax/data, 无需过墙);
详情/播放页有 pddf_t 验证墙——壳页脚本里明文给令牌, 取令牌塞进
Cookie(pddf_t=令牌)重取即真页, 本文件自动处理;
播放页 player_aaaa: 直链线 url 即 m3u8; 解析型线(蓝光等) url 是令牌,
按站方播放器配置(/static/js/playerconfig.js)的解析口换链——
取播放器页 data-te 后 POST 同域 /player/mplayer.php 换回真地址。
分类表运行时向站方现拉(与官方同步), 拉不到用内置兜底表。
第一个分类固定为「🔧检测」: 逐项查域名/首页/分类/详情/播放。"""

HOSTS = ['https://zzztool.com', 'https://cadkssb.com']

import base64
import json
import math
import re
import socket
import ssl
import threading
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _Base
except Exception:
    _Base = object

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
      "Mobile/15E148 Safari/604.1")
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE
_LOCK = threading.Lock()
_HOST = {'v': ''}
_COOKIE = {'v': ''}
_CLASSES = {'v': None}
_PAGE_SIZE = 10


def _fetch(url, timeout=8, cookie='', referer='', data=None):
    if referer:
        ref = referer
    elif '//' in url:
        ref = url.split('/')[0] + '//' + url.split('/')[2] + '/'
    else:
        ref = ''
    headers = {'User-Agent': UA, 'Referer': ref}
    if cookie:
        headers['Cookie'] = cookie
    if data is not None:
        headers['X-Requested-With'] = 'XMLHttpRequest'
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
    req = urllib.request.Request(url, headers=headers, data=data)
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return r.read(900000).decode('utf-8', 'ignore')


def _host():
    if _HOST['v']:
        return _HOST['v']
    for h in HOSTS:
        try:
            d = json.loads(_fetch(
                h + '/index.php/ajax/data?mid=1&tid=1&page=1&limit=1'))
            if d.get('list'):
                _HOST['v'] = h
                return h
        except Exception:
            continue
    _HOST['v'] = HOSTS[0]
    return _HOST['v']


def _ajax(params):
    q = urllib.parse.urlencode(params)
    txt = _fetch(_host() + '/index.php/ajax/data?' + q)
    return json.loads(txt)


def _html(url):
    """过墙取 HTML: 是验证壳就抠令牌、带 Cookie 重取。"""
    html = _fetch(url, cookie=_COOKIE['v'])
    if 'pddf_t' in html and len(html) < 6000:
        m = re.search(r'var\s+t\s*=\s*"([0-9a-fA-F]{16,})"', html)
        if m:
            _COOKIE['v'] = 'pddf_t=' + m.group(1)
            html = _fetch(url, cookie=_COOKIE['v'])
    return html


_FALLBACK_CLASSES = [{'type_id': '1', 'type_name': '电影'},
                     {'type_id': '2', 'type_name': '连续剧'},
                     {'type_id': '3', 'type_name': '综艺'},
                     {'type_id': '4', 'type_name': '动漫'},
                     {'type_id': '5', 'type_name': '纪录片'}]
_DISC = {'started': False, 'thread': None}


def _classes(wait=False):
    if _CLASSES['v'] is not None:
        return _CLASSES['v']
    if not _DISC['started']:
        _DISC['started'] = True
        t = threading.Thread(target=_discover, daemon=True)
        _DISC['thread'] = t
        t.start()
    if wait and _DISC['thread'] is not None:
        _DISC['thread'].join(5)
    return _CLASSES['v'] or _FALLBACK_CLASSES


def _discover():
    found = {}

    def probe(tid):
        try:
            d = _ajax({'mid': 1, 'tid': tid, 'page': 1, 'limit': 1})
            lst = d.get('list') or []
            if not lst:
                return
            v = lst[0]
            name = ''
            t1 = v.get('type_1')
            if isinstance(t1, dict) and str(t1.get('type_id')) == str(tid):
                name = str(t1.get('type_name') or '')
            if not name:
                t = v.get('type')
                if isinstance(t, dict):
                    name = str(t.get('type_name') or '')
                elif t:
                    name = str(t)
            if name:
                found[tid] = name
        except Exception:
            pass

    ths = [threading.Thread(target=probe, args=(t,), daemon=True)
           for t in range(1, 11)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(8)
    out = [{'type_id': str(t), 'type_name': found[t]}
           for t in sorted(found)]
    if out:
        _CLASSES['v'] = out


def _card(v):
    pic = str(v.get('vod_pic') or '')
    if pic.startswith('/'):
        pic = _host() + pic
    return {'vod_id': str(v.get('vod_id') or ''),
            'vod_name': str(v.get('vod_name') or ''),
            'vod_pic': pic,
            'vod_remarks': str(v.get('vod_remarks') or '')}


def _ep_groups(html):
    groups, order = {}, []
    for m in re.finditer(
            r'href="([^"]*?(\d+)-(\d+)-(\d+)\.html)"[^>]*>([^<]*)</a>', html):
        href, _v, sid, nid, name = m.groups()
        if sid not in groups:
            groups[sid] = []
            order.append(sid)
        groups[sid].append((int(nid) if nid.isdigit() else 0,
                            name.strip(), href))
    out = []
    for sid in order:
        eps = sorted(groups[sid], key=lambda x: x[0])
        out.append((sid, [(name, href) for _n, name, href in eps]))
    return out


def _line_names(html, count):
    cands = []
    pats = (r'href="javascript:[^"]*"[^>]*>([^<]{1,16})<',
            r'role="tab"[^>]*>([^<]{1,16})<',
            r'class="[^"]*(?:tab|line)[^"]*"[^>]*>\s*(?:<[^>]+>\s*)*'
            r'([^<>\s][^<]{0,15})<')
    for pat in pats:
        for m in re.finditer(pat, html):
            t = m.group(1).strip()
            if not t:
                continue
            if re.search(r'集|排序|播放|详情|简介|收藏|分享|下载|更多|全部|'
                         r'更新|完结|连载|状态|首页|上一|下一|评论|报错', t):
                continue
            if re.fullmatch(r'[\d\s\.\-]+', t):
                continue
            cands.append(t)
        if len(cands) >= count:
            break
    names = cands[:count]
    while len(names) < count:
        names.append('线路%d' % (len(names) + 1))
    # 同名线路加序号区分: 壳按名字认选中线路, 两个同名会一起亮
    seen = {}
    out = []
    for nm in names:
        seen[nm] = seen.get(nm, 0) + 1
        out.append(nm if seen[nm] == 1 else '%s%d' % (nm, seen[nm]))
    return out


_PCFG = {'v': None}


def _player_config():
    """站方播放器配置: 线路代码 -> {ps(0直链/1解析), parse(解析口模板)}。"""
    if _PCFG['v'] is not None:
        return _PCFG['v']
    cfg = {}
    try:
        txt = _fetch(_host() + '/static/js/playerconfig.js', timeout=8)
        for m in re.finditer(r'"([A-Za-z0-9_]+)"\s*:\s*\{([^{}]*)\}', txt):
            body = m.group(2)
            ps = re.search(r'"ps"\s*:\s*"(\d+)"', body)
            pa = re.search(r'"parse"\s*:\s*"([^"]*)"', body)
            cfg[m.group(1)] = {
                'ps': ps.group(1) if ps else '',
                'parse': pa.group(1).replace('\\/', '/') if pa else ''}
    except Exception:
        pass
    _PCFG['v'] = cfg
    return cfg


def _resolve_token(parse_tpl, token, play_page):
    """换链带一次重试: 首次冷连接失败时, 换新 te 再试一遍。"""
    for _ in range(2):
        try:
            r = _resolve_once(parse_tpl, token, play_page)
        except Exception:
            r = ''
        if r:
            return r
    return ''


def _resolve_once(parse_tpl, token, play_page):
    """解析型线路换链: 播放器页拿 data-te, POST mplayer.php 换真地址。"""
    purl = parse_tpl + token
    origin = '/'.join(purl.split('/')[:3])
    html = _fetch(purl, timeout=10, referer=play_page)
    mu = re.search(r'data-u="([^"]+)"', html)
    mt = re.search(r'data-te="([^"]+)"', html)
    if not mt:
        return ''
    data = urllib.parse.urlencode(
        {'url': mu.group(1) if mu else token,
         'token': mt.group(1)}).encode('utf-8')
    txt = _fetch(origin + '/player/mplayer.php', timeout=10,
                 referer=purl, data=data)
    try:
        d = json.loads(txt)
    except Exception:
        return ''
    if str(d.get('code')) != '200':
        return ''
    return str(d.get('url') or '')


def _is_media(u):
    return bool(re.search(r'\.(m3u8|mp4|flv|mp3|m4a)(\?|$)', u)) or \
        '.m3u8' in u


# ---------------- 🔧检测 ----------------
_CK = {'started': False, 'done': False, 'items': [], 'thread': None}
_CK_TITLES = ['域名检测', '首页检测', '分类检测', '详情检测', '播放检测']


def _ck_add(ok, text):
    idx = len(_CK['items'])
    title = _CK_TITLES[idx] if idx < len(_CK_TITLES) else '检测'
    _CK['items'].append({'ok': ok, 'title': title, 'text': text})


def _ck_start(sp):
    if not _CK['started']:
        _CK['started'] = True
        t = threading.Thread(target=_ck_run, args=(sp,), daemon=True)
        _CK['thread'] = t
        t.start()


def _ck_run(sp):
    try:
        _ck_body()
    except Exception as e:
        while len(_CK['items']) < 5:
            _ck_add(False, '检测中断(%s)' % type(e).__name__)
    _CK['done'] = True


def _ck_body():
    # 1 域名: 逐个 TCP 握手
    outs = []
    for h in HOSTS:
        m = re.match(r'https?://([^/:]+)(?::(\d+))?', h)
        host, port = m.group(1), int(m.group(2) or 443)
        t0 = time.time()
        try:
            s = socket.create_connection((host, port), timeout=5)
            s.close()
            outs.append('%s → 通 %.1fs' % (host, time.time() - t0))
        except Exception as e:
            outs.append('%s → 不通(%s)' % (host, type(e).__name__))
    _ck_add(any('通' in o and '不通' not in o for o in outs),
            '；'.join(outs))
    # 2 首页: ajax 最新
    home = _ajax({'mid': 1, 'page': 1, 'limit': 10})
    hl = home.get('list') or []
    _ck_add(bool(hl), '最新列表 %d 条，总库 %s' % (len(hl), home.get('total')))
    # 3 分类: 第一个官方分类
    cls = _classes(wait=True)
    tid = cls[0]['type_id'] if cls else '1'
    cat = _ajax({'mid': 1, 'tid': tid, 'page': 1, 'limit': 10})
    cl = cat.get('list') or []
    _ck_add(bool(cl), '分类「%s」第一页 %d 条' % (
        cls[0]['type_name'] if cls else tid, len(cl)))
    # 4 详情: 过墙拿选集
    if not hl:
        _ck_add(False, '首页无数据，跳过')
        _ck_add(False, '首页无数据，跳过')
        return
    vid = str(hl[0].get('vod_id'))
    html = _html(_host() + '/detail/%s.html' % vid)
    groups = _ep_groups(html)
    nep = sum(len(g[1]) for g in groups)
    _ck_add(bool(groups), '《%s》%d 条线路共 %d 集' % (
        hl[0].get('vod_name'), len(groups), nep))
    # 5 播放: 第一集播放页取直链
    if not groups:
        _ck_add(False, '详情无线，跳过')
        return
    href = groups[0][1][0][1]
    purl = href if href.startswith('http') else _host() + href
    phtml = _html(purl)
    m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', phtml, re.S)
    if m:
        try:
            d = json.loads(m.group(1))
            u = str(d.get('url') or '')
            if _is_media(u):
                _ck_add(True, '线路代码 %s 直链可播 %s' % (d.get('from'),
                                                           u[:60]))
            else:
                ent = _player_config().get(str(d.get('from') or '')) or {}
                if ent.get('ps') == '1' and ent.get('parse') and u:
                    real = _resolve_token(ent['parse'], u, purl)
                    _ck_add(bool(real), '线路代码 %s 解析型，换链%s %s' % (
                        d.get('from'), '成功' if real else '失败',
                        real[:60]))
                else:
                    _ck_add(bool(u), '线路代码 %s，取址%s %s' % (
                        d.get('from'), '成功' if u else '为空', u[:60]))
        except Exception:
            _ck_add(False, 'player_aaaa 解析失败')
    else:
        _ck_add(False, '播放页无 player_aaaa（长度%d）' % len(phtml))


class Spider(_Base):
    def getName(self):
        return '枫叶'

    def init(self, extend=''):
        return None

    def homeContent(self, filter=True):
        cls = [{'type_id': '__check__', 'type_name': '🔧检测'}] + _classes()
        lst = []
        try:
            d = _ajax({'mid': 1, 'page': 1, 'limit': 10})
            lst = [_card(v) for v in (d.get('list') or [])]
        except Exception:
            pass
        return {'class': cls, 'list': lst}

    def homeVideoContent(self):
        try:
            d = _ajax({'mid': 1, 'page': 1, 'limit': 10})
            return {'list': [_card(v) for v in (d.get('list') or [])]}
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg='1', filter=False, extend=None):
        if str(tid) == '__check__':
            _ck_start(self)
            t = _CK.get('thread')
            if t is not None and t.is_alive():
                t.join(25)
            cards = []
            for i, it in enumerate(_CK['items']):
                cards.append({
                    'vod_id': '__ck_%d' % i,
                    'vod_name': ('✅ ' if it['ok'] else '❌ ') + it['title'],
                    'vod_pic': '', 'vod_remarks': it['text'][:60]})
            if not _CK['done']:
                cards.append({'vod_id': '__ck_run', 'vod_name': '⏳ 检测进行中…',
                              'vod_pic': '', 'vod_remarks': '还没跑完，稍后再进来看'})
            return {'list': cards, 'page': 1, 'pagecount': 1,
                    'limit': 20, 'total': len(cards)}
        try:
            page = int(pg)
        except Exception:
            page = 1
        d = _ajax({'mid': 1, 'tid': tid, 'page': page, 'limit': _PAGE_SIZE})
        lst = d.get('list') or []
        total = d.get('total') or len(lst)
        pc = int(math.ceil(total / float(_PAGE_SIZE))) if total else 1
        return {'list': [_card(v) for v in lst], 'page': page,
                'pagecount': pc, 'limit': _PAGE_SIZE, 'total': total}

    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids)
        if vid.startswith('__ck_'):
            try:
                it = _CK['items'][int(vid[5:])]
                content = ('✅ ' if it['ok'] else '❌ ') + it['title'] + '\n' + it['text']
            except Exception:
                content = '检测还在后台跑，稍等一会儿再进「🔧检测」看。'
            return {'list': [{'vod_id': vid, 'vod_name': '检测结果',
                              'vod_pic': '', 'vod_content': content}]}
        html = _html(_host() + '/detail/%s.html' % vid)
        if _PCFG['v'] is None:
            # 预热播放器配置, 省得第一次点解析型线路时现拉、超时失败
            threading.Thread(target=_player_config, daemon=True).start()
        mt = re.search(r'<title>([^<]+)</title>', html)
        title = mt.group(1) if mt else ''
        mn = re.search(r'《([^》]+)》', title)
        name = mn.group(1) if mn else title.split('-')[0].strip()
        pic = ''
        mp = re.search(r'property="og:image"\s+content="([^"]+)"', html) or \
            re.search(r'content="([^"]+)"\s+property="og:image"', html)
        if mp:
            pic = mp.group(1)
            if pic.startswith('/'):
                pic = _host() + pic
        desc = ''
        md = re.search(r'property="og:description"\s+content="([^"]+)"',
                       html) or re.search(
                           r'name="description"\s+content="([^"]+)"', html)
        if md:
            desc = md.group(1)
        text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))
        info = {}
        for k, pat in (('vod_year', r'(?:年份|上映)[：:]\s*(\d{4})'),
                       ('vod_area', r'地区[：:]\s*([^\s<]{2,10})'),
                       ('vod_actor', r'主演[：:]\s*([^\n<]{2,80})'),
                       ('vod_director', r'导演[：:]\s*([^\n<]{2,40})'),
                       ('vod_remarks', r'状态[：:]\s*([^\s<]{2,12})')):
            mm = re.search(pat, text)
            if mm:
                info[k] = mm.group(1).strip()
        groups = _ep_groups(html)
        names = _line_names(html, len(groups))
        play_from, play_url = [], []
        for (sid, eps), nm in zip(groups, names):
            play_from.append(nm)
            play_url.append('#'.join('%s$%s' % (en, href)
                                     for en, href in eps))
        vod = {'vod_id': vid, 'vod_name': name, 'vod_pic': pic,
               'vod_content': desc,
               'vod_play_from': '$$$'.join(play_from),
               'vod_play_url': '$$$'.join(play_url)}
        vod.update(info)
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags=None):
        purl = str(id)
        if not purl.startswith('http'):
            purl = _host() + (purl if purl.startswith('/') else '/' + purl)
        try:
            html = _html(purl)
        except Exception:
            return {'parse': 1, 'url': purl}
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', html, re.S)
        if not m:
            return {'parse': 1, 'url': purl}
        try:
            d = json.loads(m.group(1))
        except Exception:
            return {'parse': 1, 'url': purl}
        u = str(d.get('url') or '')
        enc = d.get('encrypt')
        try:
            if enc == 1 or enc == '1':
                u = urllib.parse.unquote(u)
            elif enc == 2 or enc == '2':
                u = urllib.parse.unquote(
                    base64.b64decode(u).decode('utf-8', 'ignore'))
        except Exception:
            pass
        if _is_media(u):
            return {'parse': 0, 'url': u,
                    'header': {'User-Agent': UA, 'Referer': _host() + '/'}}
        # 非直链(令牌): 按站方播放器配置换链
        ent = _player_config().get(str(d.get('from') or '')) or {}
        tpl = ent.get('parse') or ''
        if ent.get('ps') == '1' and tpl and u:
            if '/player/' in tpl:
                real = ''
                try:
                    real = _resolve_token(tpl, u, purl)
                except Exception:
                    real = ''
                if real.startswith('http'):
                    return {'parse': 0, 'url': real,
                            'header': {'User-Agent': UA,
                                       'Referer': _host() + '/'}}
                return {'parse': 1, 'url': tpl + u}
            return {'parse': 1, 'url': tpl + u}
        if u.startswith('http'):
            return {'parse': 1, 'url': u}
        return {'parse': 1, 'url': purl}

    def searchContent(self, key, quick=False, pg='1'):
        out = []
        try:
            html = _html(_host() + '/search/-------------.html?wd=' +
                         urllib.parse.quote(str(key)))
            seen = set()
            for m in re.finditer(
                    r'href="([^"]*/detail/(\d+)\.html)"[^>]*'
                    r'(?:title="([^"]+)")?', html):
                vid = m.group(2)
                if vid in seen:
                    continue
                seen.add(vid)
                out.append({'vod_id': vid,
                            'vod_name': m.group(3) or str(key),
                            'vod_pic': '', 'vod_remarks': ''})
        except Exception:
            pass
        if not out:
            # 站内搜索页无结果时, 在最新入库里按片名兜底找一遍
            try:
                kw = str(key)
                for p in range(1, 7):
                    d = _ajax({'mid': 1, 'page': p, 'limit': 10})
                    for v in (d.get('list') or []):
                        if kw in str(v.get('vod_name') or ''):
                            out.append(_card(v))
                    if len(out) >= 20:
                        break
            except Exception:
                pass
        return {'list': out}

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None

    def destroy(self):
        return None
