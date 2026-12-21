# -*- coding: utf-8 -*-
"""调度探针2：读 模块/浙江.py 宁夏.py 新疆.py 直签.py 生成名单，报告一页。
本地停不发布，不改豆瓣。改台只换对应模块文件。"""
from __future__ import annotations
import base64, importlib.util, os, threading, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = 18978
UA = 'Mozilla/5.0'
_lock = threading.Lock(); _report = ['测中…']
def _load(name):
    try:
        import types as _t
        url = 'https://raw.githubusercontent.com/manyingtv/manying-config/main/模块/' + urllib.parse.quote(name + '.py')
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        src = urllib.request.urlopen(req, timeout=15).read().decode('utf-8')
        m = _t.ModuleType('mod_' + name); exec(compile(src, name + '.py', 'exec'), m.__dict__)
        return m
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, name + '.py'),
              os.path.join(here, '模块', name + '.py'),
              os.path.join(os.getcwd(), name + '.py'),
              os.path.join(os.getcwd(), '模块', name + '.py')):
        if os.path.exists(p):
            spec = importlib.util.spec_from_file_location('mod_' + name, p)
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            return m
    return None
MODS = {}
for _n in ('浙江', '宁夏', '新疆', '直签'):
    try: MODS[_n] = _load(_n)
    except Exception: MODS[_n] = None
def _entries():
    out = []
    for modname, m in MODS.items():
        if m:
            for ch in m.channels():
                out.append((modname, ch))
    return out
def _fetch(url, timeout=10, limit=262144):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(limit), r.geturl()
def _test(modname, ch):
    m = MODS.get(modname)
    if not m: return '%s模块 没加载' % modname
    if modname == '直签': return '%s 直签15台 探针不现签' % ch
    try:
        url = m.resolve(ch)
        if not url: return '%s %s resolve空' % (modname, ch)
        code, body, final = _fetch(url)
        segs = [l.strip() for l in body.decode('utf-8', 'ignore').splitlines()
                if l.strip() and not l.startswith('#')]
        if not segs: return '%s 清单%d无分片' % (ch, code)
        seg = urllib.parse.urljoin(final, segs[-1])
        if seg.endswith('.m3u8'):
            code, body, final = _fetch(seg)
            segs = [l.strip() for l in body.decode('utf-8', 'ignore').splitlines()
                    if l.strip() and not l.startswith('#')]
            seg = urllib.parse.urljoin(final, segs[-1]) if segs else seg
        sc, sb, _ = _fetch(seg)
        return '%s 清单%d分片%d 同步%s' % (ch, code, sc, sb[:1] == b'\x47')
    except Exception as e:
        return '%s %s' % (ch, type(e).__name__)
def _run():
    lines = []
    for modname in ('浙江', '宁夏', '新疆'):
        m = MODS.get(modname)
        if m:
            for ch in m.channels()[:3]:
                lines.append(_test(modname, ch))
    lines.append('直签15台 探针不现签')
    with _lock: _report[:] = lines + ['测完逐台点播2分钟']
def _cards():
    lst = [{'vod_id': 'report', 'vod_name': '调度报告2', 'vod_pic': '',
            'vod_remarks': '只截这一页', 'vod_content': ' | '.join(_report)}]
    for i, (modname, ch) in enumerate(_entries()):
        lst.append({'vod_id': 'ch:%d' % i, 'vod_name': ch, 'vod_pic': '',
                    'vod_remarks': modname + '模块'})
    return lst
def _b64e(s): return base64.urlsafe_b64encode(s.encode()).decode().rstrip('=')
def _b64d(s): return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode()
class _H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ct='text/plain'):
        if isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header('Content-Type', ct)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        try:
            p = urllib.parse.urlsplit(self.path)
            if p.path.startswith('/play/'):
                modname, ch = _entries()[int(p.path[6:])]
                url = MODS[modname].resolve(ch)
                if not url: return self._send(502, 'resolve empty')
                code, body, final = _fetch(url, limit=4194304)
                out = []
                for line in body.decode('utf-8', 'ignore').splitlines():
                    s = line.strip()
                    out.append('http://127.0.0.1:%d/seg?u=%s' % (
                        PORT, _b64e(urllib.parse.urljoin(final, s)))
                        if s and not s.startswith('#') else line)
                return self._send(200, '\n'.join(out) + '\n',
                                  'application/vnd.apple.mpegurl')
            if p.path == '/seg':
                q = dict(urllib.parse.parse_qsl(p.query))
                code, body, _ = _fetch(_b64d(q.get('u', '')), limit=8388608)
                return self._send(code, body, 'video/mp2t')
            return self._send(404, 'no')
        except Exception as e:
            return self._send(502, type(e).__name__)
_server = None
def _start():
    global _server
    if _server: return
    _server = ThreadingHTTPServer(('127.0.0.1', PORT), _H)
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    threading.Thread(target=_run, daemon=True).start()
class Spider:
    def init(self, extend=''): _start(); return ''
    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'all', 'type_name': '调度探针2'}],
                'list': _cards()}
    def categoryContent(self, tid, pg, filter=False, extend=None):
        return {'list': _cards(), 'page': 1, 'pagecount': 1, 'limit': 50,
                'total': len(_cards())}
    def detailContent(self, ids):
        vid = str(ids[0]) if ids else 'report'
        if vid == 'report':
            return {'list': [{'vod_id': 'report', 'vod_name': '调度报告2',
                              'vod_content': ' | '.join(_report),
                              'vod_play_from': '报告',
                              'vod_play_url': '报告$http://127.0.0.1:%d/play/0' % PORT}]}
        i = int(vid.split(':')[1]); modname, ch = _entries()[i]
        return {'list': [{'vod_id': vid, 'vod_name': ch,
                          'vod_play_from': modname + '模块',
                          'vod_play_url': '播放$http://127.0.0.1:%d/play/%d' % (PORT, i)}]}
    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'url': id, 'header': {'User-Agent': UA}}
    def searchContent(self, key, quick=False, pg=1): return {'list': []}
