# -*- coding: utf-8 -*-
"""轮播回退探针2：现行轮播模块原样跑，只加一页水位日志。

骨架照轮播回退探针1（init 后台起本机服务、home 带 class+list、
category 返回卡片、detail 源一探针/源二中转对照）。拼接/选节点/
看门狗不另写一份：运行时拉仓库 模块/轮播.py 原样 exec，
只给拼接器套记录层，测的就是现行46版同一套代码，不会探针
一套、正式一套。拉不到模块时报告里明说、播放回502，不悄悄
跳中转；正式代码自己跳中转时日志记★跳中转。

用法：先点豆瓣站让18977起来（探针从合并名单认26台房号），
进本探针点轮播台播源一，出现回退重复后回「一页日志」截图，
只截一图。汇总页只出短行：段数/零放行/重置/空洞/看门狗/
最大重复秒数一眼看全，不再出长行截断。判定：重置多=换节点
清掉水位从旧关键帧出画重复；零放行多但重置0=落后水位在追，
不回退。首放行相对上段水位差为负=放行了已播时间戳。
"""
from __future__ import annotations
import re, threading, time, types, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 18998
MOD_URL = ('https://manyingtv.github.io/manying-config/'
           + urllib.parse.quote('模块/轮播.py'))
MERGED_URL = 'http://127.0.0.1:18977/merged.m3u'
HY_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
         '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')
# 合并名单拉不到时的兜底房号（现行26台里已核对的几台+旧探针21台）
FALLBACK_ROOMS = [('女神系列', '11336571'), ('女神系列2', '11342429'),
                  ('周润发电影', '11342387'), ('洪金宝电影', '11279251'),
                  ('吴京电影', '11602041'), ('成龙电影', '11342386'),
                  ('刘德华电影', '11342424'), ('李连杰电影', '11342390'),
                  ('林正英电影', '11342421'), ('甄子丹电影', '11352935')]
_log = ['探针2启动：点轮播台播源一，回退后回本页截图',
        '看★重置/★空洞段和首放行差，负数=重复已播']
_lock = threading.Lock()
_mod = [None]
_mod_err = ['']
_cur = ['']            # 当前播放台名，拼接器记录用
_rooms_cache = [0, []]
# 汇总统计：短行一页看全，不靠长日志逐段翻
_stats = {'name': '', 'segs': 0, 'zero': 0, 'resets': 0, 'gaps': 0,
          'watchdog': 0, 'fallback': 0, 'connects': 0,
          'max_repeat_ms': 0, 'last_lag_ms': None,
          'in': 0, 'out': 0, 'key': 0}
_seg_lines = []        # 每段一行短话，最近12段
_last_splicer = [None]


def _note(line):
    with _lock:
        _log.append(time.strftime('%H:%M:%S ') + line)
        del _log[:-40]


def _rooms():
    """从合并名单认轮播台房号（源一 /hplay/<房号>），60秒缓存。"""
    now = time.time()
    if now - _rooms_cache[0] < 60:
        return _rooms_cache[1] or FALLBACK_ROOMS
    rooms = []
    try:
        req = urllib.request.Request(MERGED_URL,
                                     headers={'User-Agent': HY_UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            txt = r.read(4194304).decode('utf-8', 'ignore')
        name = ''
        for line in txt.splitlines():
            line = line.strip()
            if line.startswith('#EXTINF'):
                name = line.rsplit(',', 1)[-1].strip()
            elif '/hplay/' in line and name:
                m = re.search(r'/hplay/(\d+)', line)
                if m and (name, m.group(1)) not in rooms:
                    rooms.append((name, m.group(1)))
                name = ''
    except Exception as e:
        _note('合并名单拉不到 %s 用兜底房号' % type(e).__name__)
    _rooms_cache[0] = now
    _rooms_cache[1] = rooms
    return rooms or FALLBACK_ROOMS


def _load_mod():
    """拉现行轮播模块原样 exec，套记录层；失败记明原因。"""
    if _mod[0] is not None:
        return _mod[0]
    try:
        url = MOD_URL + '?v=%d' % int(time.time())
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'})
        with urllib.request.urlopen(req, timeout=20) as r:
            code = r.read().decode('utf-8')
        mod = types.ModuleType('lunbo_probe_mod')
        exec(compile(code, '模块/轮播.py', 'exec'), mod.__dict__)
        _instrument(mod)
        _mod[0] = mod
        _note('现行轮播模块已加载 %d字节' % len(code.encode('utf-8')))
    except Exception as e:
        _mod_err[0] = '%s %s' % (type(e).__name__, str(e)[:60])
        _note('轮播模块拉不到 ' + _mod_err[0])
    return _mod[0]


def _instrument(mod):
    base = mod._HyFlvSplicer

    class ProbeSplicer(base):
        """现行拼接器+记录：每段一行，★标重置/空洞。"""

        def __init__(self):
            base.__init__(self)
            self._name = _cur[0] or '?'
            self._seg_no = 0
            self._seg_t0 = time.time()
            self._prev_in = {}
            self._prev_offset = None
            self._in_media = 0
            self._first_in = {}
            self._first_pass = {}
            self._buf2 = bytearray()
            self._head2 = False
            self._resets0 = 0
            self._gaps0 = 0
            self._media0 = 0
            self._key0 = 0
            self._max_in = None
            self._reported = True
            _last_splicer[0] = self
            with _lock:
                _stats['name'] = self._name

        def new_segment(self):
            if self._seg_no:
                self._report()
            base.new_segment(self)
            self._seg_no += 1
            self._seg_t0 = time.time()
            self._prev_in = dict(self.last_in)
            self._prev_offset = self.offset
            self._in_media = 0
            self._max_in = None
            self._reported = False
            self._first_in = {}
            self._first_pass = {}
            self._buf2 = bytearray()
            self._head2 = False
            self._resets0 = self.resets
            self._gaps0 = self.gaps
            self._media0 = self.media_out
            self._key0 = self.key_out

        def _scan_in(self, data):
            self._buf2 += data
            if not self._head2:
                if len(self._buf2) < 13:
                    return
                del self._buf2[:13]
                self._head2 = True
            while len(self._buf2) >= 11:
                t = self._buf2[0]
                size = int.from_bytes(self._buf2[1:4], 'big')
                if t not in (8, 9, 18) or size > 10485760:
                    del self._buf2[0]
                    continue
                total = 11 + size + 4
                if len(self._buf2) < total:
                    break
                ts = int.from_bytes(self._buf2[4:7], 'big') \
                    | (self._buf2[7] << 24)
                is_seq = size > 1 and self._buf2[12] == 0 and \
                    ((t == 9 and self._buf2[11] & 0x0F in (7, 12, 13))
                     or (t == 8 and self._buf2[11] == 0xAF))
                del self._buf2[:total]
                if t in (8, 9) and not is_seq:
                    self._in_media += 1
                    if self._max_in is None or ts > self._max_in:
                        self._max_in = ts
                    if t not in self._first_in:
                        self._first_in[t] = ts

        def feed(self, data):
            self._scan_in(data)
            out = base.feed(self, data)
            for tag in out:
                if len(tag) > 12 and tag[0] in (8, 9) \
                        and tag[12] != 0:
                    ts = int.from_bytes(tag[4:7], 'big') \
                        | (tag[7] << 24)
                    if tag[0] not in self._first_pass:
                        self._first_pass[tag[0]] = ts
            return out

        def _report(self):
            pa, pv = self._prev_in.get(8), self._prev_in.get(9)
            fa = self._first_in.get(8)
            fv = self._first_in.get(9)
            # 首放行 in_ts 估算：out_ts - 本段 offset
            off = self.offset or 0
            pva = self._first_pass.get(9)
            paa = self._first_pass.get(8)
            dv = (pva - off - pv) if (pva is not None
                                       and pv is not None) else None
            da = (paa - off - pa) if (paa is not None
                                       and pa is not None) else None
            flags = ''
            if self.resets > self._resets0:
                flags += ' ★重置%d' % (self.resets - self._resets0)
            if self.gaps > self._gaps0:
                flags += ' ★空洞%d' % (self.gaps - self._gaps0)
            if dv is not None and dv < 0:
                flags += ' ★视频重复%dms' % (-dv)
            if da is not None and da < 0:
                flags += ' ★音频重复%dms' % (-da)
            _note('%s 段%d %.0f秒 上水位音%s视%s 首tag音%s视%s '
                  '首放行差音%s视%s 入%d放行%d关键%d 未放行%d '
                  '偏移%s->%s%s' % (
                      self._name, self._seg_no,
                      time.time() - self._seg_t0, pa, pv, fa, fv,
                      da, dv, self._in_media,
                      self.media_out - self._media0,
                      self.key_out - self._key0,
                      self._in_media - (self.media_out - self._media0),
                      self._prev_offset, self.offset, flags))
            # 汇总统计 + 一行短话（卡片不截断）
            out_n = self.media_out - self._media0
            key_n = self.key_out - self._key0
            prev_max = max([x for x in (pa, pv) if x is not None],
                           default=None)
            lag = (prev_max - self._max_in) if (
                prev_max is not None and self._max_in is not None) \
                else None
            repeat = max([0] + [-d for d in (da, dv)
                                if d is not None and d < 0])
            short = '段%d 入%d 放%d 关键%d' % (
                self._seg_no, self._in_media, out_n, key_n)
            if self.resets > self._resets0:
                short += ' ★重置'
            if self.gaps > self._gaps0:
                short += ' ★空洞'
            if repeat:
                short += ' ★重复%.1f秒' % (repeat / 1000.0)
            elif out_n == 0 and lag is not None and lag > 0:
                short += ' 落后%.1f秒' % (lag / 1000.0)
            with _lock:
                _stats['segs'] += 1
                _stats['zero'] += 1 if out_n == 0 else 0
                _stats['resets'] += self.resets - self._resets0
                _stats['gaps'] += self.gaps - self._gaps0
                _stats['in'] += self._in_media
                _stats['out'] += out_n
                _stats['key'] += key_n
                _stats['last_lag_ms'] = lag
                if repeat > _stats['max_repeat_ms']:
                    _stats['max_repeat_ms'] = repeat
                _seg_lines.append(short)
                del _seg_lines[:-12]
            self._reported = True

        def flush(self):
            # 播放结束把最后一段也报进汇总，不等下一段
            if self._seg_no and not self._reported:
                self._report()

    mod._HyFlvSplicer = ProbeSplicer

    orig_open = mod._hy_open_flv

    def open_logged(url, timeout=8):
        resp, first = orig_open(url, timeout=timeout)
        with _lock:
            _stats['connects'] += 1
        _note('%s 连节点 %s 编码%s' % (
            _cur[0] or '?', urllib.parse.urlparse(url).netloc,
            mod._hy_flv_first_codec(first) or '?'))
        return resp, first
    mod._hy_open_flv = open_logged

    orig_abort = mod._hy_abort_resp

    def abort_logged(resp):
        with _lock:
            _stats['watchdog'] += 1
        _note('%s ★看门狗掐段(6秒无放行)' % (_cur[0] or '?'))
        return orig_abort(resp)
    mod._hy_abort_resp = abort_logged


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_response(self, code, message=None):
        if code == 302:
            with _lock:
                _stats['fallback'] += 1
            _note('%s ★跳中转(正式代码回退)' % (_cur[0] or '?'))
        return BaseHTTPRequestHandler.send_response(self, code, message)

    def do_GET(self):
        m = re.match(r'/hflv/(\d+)', self.path)
        if not m:
            self.send_response(404)
            self.end_headers()
            return
        rid = m.group(1)
        names = dict((r, n) for n, r in _rooms())
        _cur[0] = names.get(rid, rid)
        mod = _load_mod()
        if mod is None:
            body = ('轮播模块拉不到 %s' % _mod_err[0]).encode('utf-8')
            self.send_response(502)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        _note('%s 开始播源一 房号%s' % (_cur[0], rid))
        mod.flv_proxy(self, rid)
        if _last_splicer[0] is not None:
            _last_splicer[0].flush()
        _note('%s 播放结束' % _cur[0])


_server = [None]


def _serve():
    try:
        _server[0] = ThreadingHTTPServer(('127.0.0.1', PORT), _Handler)
        _note('本机服务127.0.0.1:%d已起' % PORT)
        _server[0].serve_forever()
    except Exception as e:
        _note('本机服务失败 %s %s' % (type(e).__name__, str(e)[:40]))


def _summary_lines():
    with _lock:
        st = dict(_stats)
        segs = list(_seg_lines)
    lag = st['last_lag_ms']
    lines = [
        '汇总 %s 段%d 零放行%d' % (st['name'] or '未播',
                                   st['segs'], st['zero']),
        '重置%d 空洞%d 看门狗%d 跳中转%d' % (
            st['resets'], st['gaps'], st['watchdog'],
            st['fallback']),
        '最大重复%.1f秒 最近落后%s' % (
            st['max_repeat_ms'] / 1000.0,
            ('%.1f秒' % (max(lag, 0) / 1000.0))
            if lag is not None else '-'),
        '入%d 放行%d 关键%d 连节点%d' % (
            st['in'], st['out'], st['key'], st['connects']),
    ]
    return lines, segs


def _cards():
    # 一页短行：汇总卡在前，每段一行短话，卡片不截断
    lines, segs = _summary_lines()
    cards = [{'vod_id': 'report', 'vod_name': lines[0],
              'vod_pic': '', 'vod_remarks': lines[1]},
             {'vod_id': 'report', 'vod_name': lines[2],
              'vod_pic': '', 'vod_remarks': lines[3]}]
    cards += [{'vod_id': 'report', 'vod_name': l, 'vod_pic': '',
               'vod_remarks': ''} for l in segs]
    return cards


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_serve, daemon=True).start()
        threading.Thread(target=_load_mod, daemon=True).start()

    def getName(self):
        return '轮播回退探针2'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'report', 'type_name': '一页日志'},
                          {'type_id': 'hy', 'type_name': '轮播台'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        if tid == 'hy':
            lst = [{'vod_id': 'hy:%s' % rid, 'vod_name': name,
                    'vod_pic': '', 'vod_remarks': '源一拼接探针'}
                   for name, rid in _rooms()]
        else:
            lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        if vid.startswith('hy:'):
            rid = vid[3:]
            names = dict((r, n) for n, r in _rooms())
            return {'list': [{'vod_id': vid,
                              'vod_name': names.get(rid, rid),
                              'vod_pic': '',
                              'vod_remarks': '源一拼接探针 源二中转对照',
                              'vod_content': '播到回退重复后回一页日志截图',
                              'vod_play_from': '探针$$$对照',
                              'vod_play_url':
                                  '拼接$' + vid + '$$$中转$mt:' + rid}]}
        lines, segs = _summary_lines()
        txt = '\n'.join(lines + segs[-6:])
        return {'list': [{'vod_id': 'report', 'vod_name': lines[0],
                          'vod_pic': '',
                          'vod_remarks': lines[1],
                          'vod_content': txt, 'vod_play_from': '探针',
                          'vod_play_url': '报告$report'}]}

    def playerContent(self, flag, id, vipFlags=None):
        if id.startswith('hy:'):
            return {'parse': 0, 'format': 'flv',
                    'url': 'http://127.0.0.1:%d/hflv/%s' % (PORT, id[3:]),
                    'header': {}}
        if id.startswith('mt:'):
            return {'parse': 0, 'format': 'flv',
                    'url': 'https://live.metshop.top/huya/' + id[3:],
                    'header': {'User-Agent': HY_UA,
                               'Referer': 'https://www.huya.com/'}}
        return {'parse': 0, 'format': 'flv', 'url': '', 'header': {}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
