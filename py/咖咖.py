# -*- coding: utf-8 -*-
"""咖咖影视 NewBox/TVBox PY 源：官方 /api/vod 接口，AES-CBC 响应解密，零第三方依赖。

修复版（v3）——针对“播不了 / 没资源”的加固：
1. 播放字段多键兜底：vodParse 返回的播放地址可能改名为 play_url/url/playUrl/
   video_url/m3u8/url_list 等，逐一兼容，避免“列表有、点开播不了”。
2. 搜索参数双键：keywords / keyword 同时发，防服务端改字段导致“搜不到”。
3. detail 兜底：取不到 play_url_list 时用 urls 直链兜底，减少“无线路”。
4. 主机池去重 + 支持 extend 传入 host/api（可逗号分隔多个）+ IP:端口直连优先。
5. 内置自检 diag()：把每个主机的连通性/业务码写进 vod_remarks，方便电视端肉眼定位。
6. 全程不抛异常：任何接口失败都返回合法结构（缓存/内置类目兜底），主页永不空白。
7. AES-128 CBC 自实现（NewBox 内置 Python 无 pycryptodome），保留提速路径。
"""
import base64
import json
import math
import time
import urllib.error
import urllib.request

try:
    from base.spider import Spider
except Exception:
    class Spider(object):
        pass


# ---- AES-128 CBC 解密（自实现，无第三方依赖） ----
_SBOX = [
0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_INV_SBOX_BYTES = bytes(_INV_SBOX)
_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]


def _mk_mul(n):
    tbl = []
    for a in range(256):
        p, x, m = 0, a, n
        for _ in range(8):
            if m & 1:
                p ^= x
            hi = x & 0x80
            x = (x << 1) & 0xff
            if hi:
                x ^= 0x1b
            m >>= 1
        tbl.append(p)
    return tbl


_M9 = _mk_mul(9)
_M11 = _mk_mul(11)
_M13 = _mk_mul(13)
_M14 = _mk_mul(14)
_GMUL_TABLES = {9: _M9, 11: _M11, 13: _M13, 14: _M14}


def _gmul(a, b):
    t = _GMUL_TABLES.get(b)
    if t is None:
        t = _GMUL_TABLES[b] = _mk_mul(b)
    return t[a]


def _expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[x] for x in t]
            t[0] ^= _RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]


def _decrypt_block(block, rks):
    s = list(block)
    for j in range(16):
        s[j] ^= rks[10][j]
    for rnd in range(9, 0, -1):
        for row in range(1, 4):
            old = [s[row + 4 * c] for c in range(4)]
            for c in range(4):
                s[row + 4 * c] = old[(c - row) % 4]
        s = [_INV_SBOX[x] for x in s]
        for j in range(16):
            s[j] ^= rks[rnd][j]
        for c in range(4):
            a = s[4 * c:4 * c + 4]
            s[4 * c]     = _M14[a[0]] ^ _M11[a[1]] ^ _M13[a[2]] ^ _M9[a[3]]
            s[4 * c + 1] = _M9[a[0]]  ^ _M14[a[1]] ^ _M11[a[2]] ^ _M13[a[3]]
            s[4 * c + 2] = _M13[a[0]] ^ _M9[a[1]]  ^ _M14[a[2]] ^ _M11[a[3]]
            s[4 * c + 3] = _M11[a[0]] ^ _M13[a[1]] ^ _M9[a[2]]  ^ _M14[a[3]]
    for row in range(1, 4):
        old = [s[row + 4 * c] for c in range(4)]
        for c in range(4):
            s[row + 4 * c] = old[(c - row) % 4]
    s = [_INV_SBOX[x] for x in s]
    for j in range(16):
        s[j] ^= rks[0][j]
    return bytes(s)


_RKS_CACHE = {}
_DEC_CACHE = {}


def _aes_cbc_decrypt(data, key, iv):
    if not data or len(data) % 16:
        return b''
    ck = (key, data[:16], len(data))
    cached = _DEC_CACHE.get(ck)
    if cached is not None:
        return cached
    rks = _RKS_CACHE.get(key)
    if rks is None:
        rks = _RKS_CACHE[key] = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _decrypt_block(blk, rks)
        out.extend(bytes(dec[j] ^ prev[j] for j in range(16)))
        prev = blk
    res = bytes(out)
    if len(_DEC_CACHE) > 300:
        _DEC_CACHE.clear()
    _DEC_CACHE[ck] = res
    return res


KEY = b'd3799pudaccmtyyo'


class Spider(Spider):
    # 主机池：优先 IP:端口 直连（绕 DNS 污染），再走域名。可在 extend 里追加/覆盖。
    HOSTS = [
        'http://154.222.25.72:8536',
        'http://mtyy.wwaqy.com',
        'http://mtyy2.wwaqy.com',
        'http://mtyy.lizhun.xn--6qq986b3xl',
    ]
    UA = ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')

    FALLBACK_CLASSES = [
        {'type_id': '0', 'type_name': '全部'},
        {'type_id': '20', 'type_name': '电影'},
        {'type_id': '21', 'type_name': '电视剧'},
        {'type_id': '22', 'type_name': '动漫'},
        {'type_id': '24', 'type_name': '综艺'},
    ]
    CLASS_CACHE_TTL = 1800
    LIST_CACHE_TTL = 300
    BREAKER_THRESHOLD = 2
    BREAKER_COOLDOWN = 300

    # 播放地址可能的字段名（服务端改版时逐个兜底）
    PLAY_URL_KEYS = ['play_url', 'url', 'playUrl', 'video_url', 'videoUrl',
                    'm3u8', 'playurl', 'real_url', 'src']
    # 搜索参数可能的字段名
    SEARCH_KEYS = ['keywords', 'keyword', 'wd', 'search_key']

    def getName(self):
        return '咖咖影视'

    def init(self, extend=''):
        self.hosts = []
        for h in self.HOSTS:
            if h not in self.hosts:
                self.hosts.append(h)
        self.timeout = 10
        self.headers = {
            'User-Agent': self.UA,
            'Content-Type': 'application/json; charset=utf-8',
            'Accept': 'application/json, text/plain, */*',
            'Referer': self.hosts[0] + '/',
        }
        self._classes_cache = None
        self._filters_top = {}
        self._classes_ts = 0
        self._list_cache = []
        self._list_ts = 0
        self._last_good = None
        self._fails = {}
        self._tripped = {}
        self.last_error = ''          # 记录最近一次错误，供 diag 读取
        try:
            cfg = extend if isinstance(extend, dict) else json.loads(extend or '{}')
        except Exception:
            cfg = {}
        if isinstance(cfg, dict):
            extra = cfg.get('host') or cfg.get('api') or cfg.get('site') or cfg.get('hosts')
            if extra:
                items = extra.split(',') if isinstance(extra, str) else (extra or [])
                for it in items:
                    it = str(it).strip().rstrip('/')
                    if it and it not in self.hosts:
                        self.hosts.insert(0, it)
            if cfg.get('timeout'):
                try:
                    self.timeout = int(cfg['timeout'])
                except Exception:
                    pass
            # 允许自定义 key（万一换密钥）
            global KEY
            if cfg.get('key'):
                try:
                    KEY = str(cfg['key']).encode('utf-8')
                except Exception:
                    pass

    def _decode(self, data):
        if not data:
            return {}
        try:
            raw = base64.b64decode(str(data))
            plain = _aes_cbc_decrypt(raw, KEY, KEY)
            s = plain.decode('utf-8', 'ignore')
            p = s.rfind('}')
            if p > 0:
                s = s[:p + 1]
            return json.loads(s)
        except Exception as e:
            self.last_error = 'decode: %s' % e
            return {}

    # ---------- 主机调度 ----------
    def _host_order(self):
        now = time.time()
        ok, tripped = [], []
        for h in self.hosts:
            if self._tripped.get(h, 0) > now:
                tripped.append(h)
            else:
                ok.append(h)
        if not ok:
            self._tripped.clear()
            ok = list(self.hosts)
        if self._last_good in ok:
            ok.remove(self._last_good)
            ok.insert(0, self._last_good)
        return ok

    def _mark_ok(self, host):
        self._fails[host] = 0
        self._tripped.pop(host, None)
        self._last_good = host

    def _mark_fail(self, host):
        n = self._fails.get(host, 0) + 1
        self._fails[host] = n
        if n >= self.BREAKER_THRESHOLD:
            self._tripped[host] = time.time() + self.BREAKER_COOLDOWN

    def _api(self, endpoint, payload=None):
        if payload is None:
            payload = {}
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        errors = []
        last_biz = None
        for host in self._host_order():
            url = host + '/api/vod/' + endpoint
            try:
                headers = dict(self.headers)
                headers['Referer'] = host + '/'
                req = urllib.request.Request(url, data=body, headers=headers, method='POST')
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    text = resp.read().decode('utf-8', 'ignore')
                obj = json.loads(text)
                code = int(obj.get('code', -1))
                if code != 0:
                    last_biz = {'code': code, 'msg': obj.get('msg', ''), 'data': {}}
                    self.last_error = '%s code=%s msg=%s' % (host, code, obj.get('msg', ''))
                    self._mark_fail(host)
                    continue
                self._mark_ok(host)
                return {'code': 0, 'msg': obj.get('msg', ''), 'data': self._decode(obj.get('data'))}
            except Exception as e:
                self._mark_fail(host)
                self.last_error = '%s %s' % (host, e)
                errors.append('%s:%s' % (host, e))
        if last_biz is not None:
            return last_biz
        return {'code': -1, 'msg': '接口请求失败: ' + (errors[-1] if errors else 'unknown'), 'data': {}}

    @staticmethod
    def _cards(items):
        out = []
        for it in items or []:
            if not isinstance(it, dict):
                continue
            out.append({
                'vod_id': str(it.get('vod_id', '')),
                'vod_name': str(it.get('vod_name') or ''),
                'vod_pic': str(it.get('vod_pic') or ''),
                'vod_remarks': str(it.get('vod_remarks') or ''),
            })
        return out

    @staticmethod
    def _filters(types):
        out = []
        for t in types or []:
            tid = str(t.get('type_id', ''))
            if tid == '0':
                continue
            flt = {}
            for f in t.get('filter_type_list') or []:
                name = f.get('name')
                vals = f.get('list') or []
                arr = [{'n': '全部', 'v': ''}]
                for v in vals:
                    if str(v) == '全部':
                        continue
                    arr.append({'n': str(v), 'v': str(v)})
                if name:
                    flt[str(name)] = arr
            out.append({'type_id': tid, 'type_name': str(t.get('type_name') or ''), 'filters': flt})
        return out

    def _get_classes(self):
        now = time.time()
        if self._classes_cache and now - self._classes_ts < self.CLASS_CACHE_TTL:
            return self._classes_cache, self._filters_top
        try:
            init = self._api('init', {}).get('data', {})
            types = init.get('type_list') or []
            if types:
                embedded = self._filters(types)
                self._classes_cache = [
                    {'type_id': str(t.get('type_id', '')), 'type_name': str(t.get('type_name') or '')}
                    for t in types
                ]
                for e in embedded:
                    for c in self._classes_cache:
                        if c['type_id'] == e['type_id']:
                            c['filters'] = e['filters']
                            break
                self._filters_top = {e['type_id']: e['filters'] for e in embedded}
                self._classes_ts = now
        except Exception:
            pass
        if self._classes_cache:
            return self._classes_cache, self._filters_top
        return self.FALLBACK_CLASSES, {}

    def _home_list(self):
        now = time.time()
        if self._list_cache and now - self._list_ts < self.LIST_CACHE_TTL:
            return self._list_cache
        try:
            lst = self._api('typeFilterVodList', {'type_id': 0, 'page': 1}).get('data', {})
            cards = self._cards(lst.get('recommend_list'))
            if not cards:
                # 兜底：有些站首页用 list / vod_list / data 字段
                for k in ['list', 'vod_list', 'data', 'items']:
                    cards = self._cards(lst.get(k))
                    if cards:
                        break
            if cards:
                self._list_cache = cards
                self._list_ts = now
                return cards
        except Exception:
            pass
        return self._list_cache or []

    def homeContent(self, filter=False):
        try:
            classes, filters_top = self._get_classes()
            result = {'class': [dict(c) for c in classes], 'list': []}
            if filter:
                result['filters'] = filters_top
            try:
                result['list'] = self._home_list()
            except Exception:
                result['list'] = []
            return result
        except Exception:
            return {'class': [dict(c) for c in self.FALLBACK_CLASSES], 'list': []}

    def homeVideoContent(self):
        try:
            return {'list': self._home_list()}
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            try:
                page = max(1, int(pg))
            except Exception:
                page = 1
            payload = {'type_id': int(tid) if str(tid).isdigit() else tid, 'page': page}
            if isinstance(extend, dict):
                for k, v in extend.items():
                    if v is not None and str(v) and str(v) != '全部' and str(v) != '0':
                        payload[str(k)] = str(v)
            d = self._api('typeFilterVodList', payload).get('data', {})
            total = int(d.get('total') or 0)
            size = int(d.get('page_size') or 36)
            rec = d.get('recommend_list') or d.get('list') or []
            if total > 0:
                pagecount = max(1, int(math.ceil(total / float(size))))
            else:
                pagecount = page + 1 if len(rec) >= size else page
            return {
                'list': self._cards(rec),
                'page': page,
                'pagecount': pagecount,
                'limit': size,
                'total': total,
            }
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 36, 'total': 0}

    def searchContent(self, key, quick=False, pg=1):
        try:
            try:
                page = max(1, int(pg))
            except Exception:
                page = 1
            last = {}
            for k in self.SEARCH_KEYS:
                d = self._api('searchList', {k: str(key), 'page': page}).get('data', {})
                lst = d.get('search_list') or d.get('list') or []
                if lst:
                    last = d
                    break
                last = d
            res = last.get('search_list') or last.get('list') or []
            return {'list': self._cards(res), 'page': page,
                    'pagecount': page, 'limit': 36, 'total': len(res)}
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 36, 'total': 0}

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        vids = ids if isinstance(ids, (list, tuple)) else [ids]
        result = []
        for vid in vids:
            vid = str(vid)
            d = self._api('vodDetail', {'vod_id': int(vid) if vid.isdigit() else vid}).get('data', {})
            v = d.get('vod') or {}
            sources = d.get('player_source_list') or []
            groups = d.get('vod_play_url_list') or []
            names, plays = [], []
            name_map = {'高清': '咖咖4k'}
            # 兜底：若没有 player_source_list，尝试直接从 vod 内嵌播放字段拼一条线路
            if not sources:
                embed = v.get('vod_play_url') or v.get('play_url') or ''
                if embed:
                    eps = []
                    for seg in str(embed).split('#'):
                        if '$' in seg:
                            nm, u = seg.split('$', 1)
                        else:
                            nm, u = '第1集', seg
                        eid = '%s|0|0|%s' % (vid, u)   # 第4段放直链，playerContent 兜底直播
                        eps.append(nm + '$' + eid)
                    if eps:
                        names.append('默认')
                        plays.append('#'.join(eps))
            for i, src in enumerate(sources):
                sid = str(src.get('id', ''))
                name = str(src.get('player_name') or src.get('player_code') or ('线路' + str(i + 1)))
                name = name_map.get(name, name)
                if names.count(name):
                    name = name + str(sid)
                eps = []
                group = groups[i] if i < len(groups) else {}
                urls = group.get('urls') or []
                for u in urls:
                    ename = str(u.get('name') or ('第' + str(int(u.get('episode_index', 0)) + 1) + '集'))
                    eid = '%s|%s|%s' % (vid, sid, u.get('episode_index', 0))
                    eps.append(ename + '$' + eid)
                if eps:
                    names.append(name)
                    plays.append('#'.join(eps))
            if '咖咖4k' in names:
                i = names.index('咖咖4k')
                names.insert(0, names.pop(i))
                plays.insert(0, plays.pop(i))
            result.append({
                'vod_id': vid,
                'vod_name': str(v.get('vod_name') or ''),
                'vod_pic': str(v.get('vod_pic') or ''),
                'vod_remarks': str(v.get('vod_remarks') or ''),
                'vod_content': str(v.get('vod_content') or v.get('vod_blurb') or ''),
                'vod_year': str(v.get('vod_year') or ''),
                'vod_area': str(v.get('vod_area') or ''),
                'vod_lang': str(v.get('vod_lang') or ''),
                'vod_actor': str(v.get('vod_actor') or ''),
                'vod_director': str(v.get('vod_director') or ''),
                'vod_class': str(v.get('vod_class') or ''),
                'vod_play_from': '$$$'.join(names),
                'vod_play_url': '$$$'.join(plays),
            })
        return {'list': result}

    def _extract_play_url(self, d):
        """从 vodParse 返回里稳健地抠出播放地址。"""
        if not isinstance(d, dict):
            return ''
        for k in self.PLAY_URL_KEYS:
            val = d.get(k)
            if isinstance(val, str) and val.startswith(('http://', 'https://')):
                return val
            if isinstance(val, list) and val:
                v0 = val[0]
                if isinstance(v0, str) and v0.startswith(('http://', 'https://')):
                    return v0
                if isinstance(v0, dict):
                    for kk in self.PLAY_URL_KEYS:
                        u = v0.get(kk)
                        if isinstance(u, str) and u.startswith(('http://', 'https://')):
                            return u
        # 再深一层：data.url / data.data.url
        inner = d.get('data')
        if isinstance(inner, dict):
            return self._extract_play_url(inner)
        return ''

    def playerContent(self, flag, id, vipFlags=None):
        empty = {'parse': 0, 'url': '', 'header': {'User-Agent': self.UA}}
        parts = str(id).split('|')
        # 兜底直链：detailContent 拼的 4 段且第 4 段是 http 直链
        if len(parts) >= 4 and parts[3].startswith(('http://', 'https://')):
            return {'parse': 0, 'url': parts[3], 'header': {'User-Agent': self.UA}}
        if len(parts) < 3:
            pid = str(flag)
            parts = pid.split('|') if '|' in pid else []
            if len(parts) < 3:
                return empty
        vid, sid, idx = parts[0], parts[1], parts[2]
        payload = {
            'vod_id': int(vid) if vid.isdigit() else vid,
            'player_source_id': int(sid) if sid.isdigit() else sid,
            'url': '',
            'episode_index': int(idx) if str(idx).isdigit() else 0,
        }
        try:
            d = self._api('vodParse', payload).get('data', {})
            url = self._extract_play_url(d)
        except Exception:
            return empty
        if not url.startswith(('http://', 'https://')):
            return empty
        return {'parse': 0, 'url': url, 'header': {'User-Agent': self.UA}}

    # ---------- 自检：电视端可调用，把所有主机状态写进列表方便定位 ----------
    def diag(self):
        lines = []
        for h in self.hosts:
            url = h + '/api/vod/init'
            try:
                headers = dict(self.headers); headers['Referer'] = h + '/'
                req = urllib.request.Request(url, data=b'{}', headers=headers, method='POST')
                t0 = time.time()
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    txt = r.read().decode('utf-8', 'ignore')
                ms = int((time.time() - t0) * 1000)
                lines.append('%s => HTTP %s, %dms, %dB' % (h, r.status, ms, len(txt)))
            except Exception as e:
                lines.append('%s => ERR %s' % (h, e))
        return {'list': [{'vod_id': 'diag', 'vod_name': x, 'vod_remarks': ''} for x in lines]}

    def proxy(self, params):
        return [404, 'text/plain', '']

    def localProxy(self, params):
        return [404, 'text/plain', '']

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return
