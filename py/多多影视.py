"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '多多影视',
  lang: 'hipy',
})
================================================================================
多多影视 (com.sunshine.tv 1.6.1) — 自家后端协议源, 纯 Python / 仅标准库。
直连官方后端 /api.php/app/ 接口, 参数全部写死在本文件, 不依赖任何第三方服务:
  请求签名: 请求头 x-aid / x-ave / x-time / x-nonc / x-sign
            x-sign = SHA256("finger=..&id=..&nonce=..&sk=..&time=..&v=..")
                     的十六进制大写; nonce = SHA256(设备UUID) 前 8 位大写 + 8 位随机数字
  响应解密: 响应体为 AES-128-GCM 密文 [12 字节 nonce][密文+16 字节 tag],
            密钥序号 (0-29) 在响应头 mcg821-a, 30 把密钥见下方参数表;
            AES-GCM 在本文件内以纯 Python 实现 (无第三方加密库)
  播放地址: 详情只给分集令牌, 播放时经 /api.php/app/decode/url/ 解码为直链
本文件全部方法返回 dict (hipy 方言)。
================================================================================
"""

# ---------------------------------------------------------------------------
# 参数表 (本站自身参数; 换域名只改 HOSTS 一处)
# ---------------------------------------------------------------------------
HOSTS = [
    'https://duoduotv.top',
    'https://dduotv.com',
    'https://dduotv01.top',
    'https://duoduozhuiju.com',
]
APP_ID = 'com.sunshine.tv'          # x-aid / 签名 id
APP_V = 8                           # x-ave / 签名 v (versionCode)
APP_VN = '1.6.1'                    # x-avn (versionName)
FINGER = 'SF-C3B2B41F6EFFFF9869176CF68F6790E8F07506FC88632C94B4F5F0430D5498CA'
SIGN_KEY = 'SK-random'
# 响应解密密钥表 (序号 = 响应头 mcg821-a 的值)
RESP_KEYS = [
    'A7mQ9vL2pX4rZ8tN', 'b3Tn6Yq8Kp2Vx5Ls', 'R5cH2wN9eM7qP4vD', 'x8Lk1Zp6Cw3Nq9Ty',
    'M4vS7rQ2bT9hX6kE', 'p9Dq3Lx8Vn5Cz2Ra', 'K2wF6tM8yQ4sH7Np', 'z6Pj9Rb3Lc8Vx1Tm',
    'N8qC4yL7pS2dK5Wa', 't3Vx9Mn6Qp4Rs8Yk', 'C7hL2qT5vN9xB3Wp', 'y4Rk8Pz1Md6Lq3Vs',
    'L9pX2cQ7tV4nR8Hy', 'q5Nw8Zr3Kp6Mt2Va', 'V2cT9yL5Rq8Nw4Ks', 's8Kp4Xn7Cw2Vq9Md',
    'D6rM1tY8pL3zQ5Vx', 'w9Qv5Ck2Nr8Ty4Lp', 'P3xL7mR9qV2cN6Ty', 'h2Zq8Vn4Kp7Sx5Mc',
    'T8mC3yQ6rL9pV2Nw', 'n5Rk2Pz8Xq4Vt7Ls', 'Q4vN9cL3Mp6Yx2Rk', 'k7Tq1Wv5Zn8Pc4Ms',
    'X6pL3rV8Cq2Ny9Kt', 'm2Qz7Kp4Vx9Ts5Rc', 'Y9cV5nL2Rq8Pw3Kx', 'r4Mp8Tq1Zc6Vn9Ly',
    'B7xQ2vK9pR5Lm3Ts', 'u8Lr4Cq7Nw2Vp5Yz',
]
# 分类: type_id -> type_name (后端按中文名过滤)
CATS = {'1': '电影', '2': '剧集', '3': '动漫', '4': '综艺'}
# 服务端已停用的线路 (解码回 "线路暂时停用"), 不保留:
# PAN1 = decode_status=2; BBA 实测两片均停用 (2026-11-30)
DROP_FROM = {'PAN1', 'BBA'}
LINE_FIRST = ('青山蓝光', 'CO4K')    # 线路置顶顺序: 青山蓝光第一, CO4K第二, 其余按站方排序


def _line_rank(show, frm):
    s = show or ''
    f = (frm or '').upper()
    for i, name in enumerate(LINE_FIRST):
        if name in s or name.upper() == f:
            return i
    return len(LINE_FIRST)
REQ_TIMEOUT = 10                    # 单步超时 (秒)
UA = 'okhttp/4.12.0'

import hashlib
import http.client
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地自测 / 壳注入方式不同时
    class _BaseSpider(object):
        pass


# ---------------------------------------------------------------------------
# 纯 Python AES-128 (仅加密块) + GCM 解密
# ---------------------------------------------------------------------------
def _make_sbox():
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xff) ^ (0x1b if p & 0x80 else 0)
        q ^= (q << 1) & 0xff
        q ^= (q << 2) & 0xff
        q ^= (q << 4) & 0xff
        q ^= 0x09 if q & 0x80 else 0
        q &= 0xff
        x = q
        x ^= ((q << 1) | (q >> 7)) & 0xff
        x ^= ((q << 2) | (q >> 6)) & 0xff
        x ^= ((q << 3) | (q >> 5)) & 0xff
        x ^= ((q << 4) | (q >> 4)) & 0xff
        sbox[p] = (x ^ 0x63) & 0xff
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


_SBOX = _make_sbox()
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _expand_key(key):
    w = list(key)
    for i in range(4, 44):
        t = w[4 * (i - 1):4 * i]
        if i % 4 == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        w += [w[4 * (i - 4) + j] ^ t[j] for j in range(4)]
    return w


def _enc_block(w, blk):
    def sub(s):
        return [_SBOX[b] for b in s]

    def shift(s):
        return [s[0], s[5], s[10], s[15], s[4], s[9], s[14], s[3],
                s[8], s[13], s[2], s[7], s[12], s[1], s[6], s[11]]

    def mixcol(s):
        def mul2(x):
            return ((x << 1) & 0xff) ^ (0x1b if x & 0x80 else 0)

        out = [0] * 16
        for c in range(4):
            a = s[4 * c:4 * c + 4]
            out[4 * c + 0] = mul2(a[0]) ^ (mul2(a[1]) ^ a[1]) ^ a[2] ^ a[3]
            out[4 * c + 1] = a[0] ^ mul2(a[1]) ^ (mul2(a[2]) ^ a[2]) ^ a[3]
            out[4 * c + 2] = a[0] ^ a[1] ^ mul2(a[2]) ^ (mul2(a[3]) ^ a[3])
            out[4 * c + 3] = (mul2(a[0]) ^ a[0]) ^ a[1] ^ a[2] ^ mul2(a[3])
        return out

    s = [blk[i] ^ w[i] for i in range(16)]
    for rnd in range(1, 10):
        s = mixcol(shift(sub(s)))
        s = [s[i] ^ w[16 * rnd + i] for i in range(16)]
    s = shift(sub(s))
    return bytes(s[i] ^ w[160 + i] for i in range(16))


def _ghash(h, data):
    def mul(x, y):
        z = 0
        v = y
        for i in range(128):
            if (x >> (127 - i)) & 1:
                z ^= v
            v = (v >> 1) ^ (0xe1000000000000000000000000000000 if v & 1 else 0)
        return z

    hint = int.from_bytes(h, 'big')
    y = 0
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        blk = blk + b'\x00' * (16 - len(blk))
        y = mul(y ^ int.from_bytes(blk, 'big'), hint)
    return y


def aes_gcm_decrypt(key, nonce, payload):
    """payload = [密文][16 字节 tag]; nonce 为 12 字节。tag 不符抛 ValueError。"""
    w = _expand_key(key)
    h = _enc_block(w, b'\x00' * 16)
    j0 = nonce + b'\x00\x00\x00\x01'
    ct, tag = payload[:-16], payload[-16:]
    lens = (0).to_bytes(8, 'big') + (len(ct) * 8).to_bytes(8, 'big')
    padded = ct + b'\x00' * ((16 - len(ct) % 16) % 16)
    s = _ghash(h, padded + lens)
    ej0 = _enc_block(w, j0)
    calc = bytes(a ^ b for a, b in zip(s.to_bytes(16, 'big'), ej0))
    if calc != tag:
        raise ValueError('gcm tag mismatch')
    out = bytearray()
    ctr = 1
    for i in range(0, len(ct), 16):
        ctr += 1
        ks = _enc_block(w, nonce + ctr.to_bytes(4, 'big'))
        chunk = ct[i:i + 16]
        out += bytes(a ^ b for a, b in zip(chunk, ks))
    return bytes(out)


# ---------------------------------------------------------------------------
# Spider
# ---------------------------------------------------------------------------
class Spider(_BaseSpider):
    def getName(self):
        return '多多影视'

    def init(self, extend=''):
        self._device = str(uuid.uuid4())
        self._host = None
        self._local = threading.local()
        self._home_cache = None

    # ---- 签名与请求 -------------------------------------------------------
    def _sign_headers(self):
        now_ms = int(time.time() * 1000)
        digest = hashlib.sha256(self._device.encode()).hexdigest()[:8].upper()
        nonce = digest + ''.join(random.choice('0123456789') for _ in range(8))
        raw = 'finger=%s&id=%s&nonce=%s&sk=%s&time=%d&v=%d' % (
            FINGER, APP_ID, nonce, SIGN_KEY, now_ms, APP_V)
        sign = hashlib.sha256(raw.encode()).hexdigest().upper()
        return {
            'x-aid': APP_ID,
            'x-ave': str(APP_V),
            'x-time': str(now_ms),
            'x-nonc': nonce,
            'x-sign': sign,
            'x-device-id': self._device,
            'x-device-brand': 'unknown',
            'x-device-model': 'unknown',
            'x-update-id': 'embedded',
            'x-avn': APP_VN,
            'User-Agent': UA,
        }

    def _conns(self):
        local = getattr(self, '_local', None)
        if local is None:
            self._local = local = threading.local()
        conns = getattr(local, 'conns', None)
        if conns is None:
            conns = {}
            local.conns = conns
        return conns

    def _new_conn(self, host):
        parts = urllib.parse.urlsplit(host)
        is_https = parts.scheme == 'https'
        cls = (http.client.HTTPSConnection if is_https
               else http.client.HTTPConnection)
        # 有代理环境变量时走 CONNECT 隧道 (电视直连无此变量, 不受影响)
        proxy = None
        if is_https:
            proxy = os.environ.get('https_proxy') or os.environ.get('HTTPS_PROXY')
        else:
            proxy = os.environ.get('http_proxy') or os.environ.get('HTTP_PROXY')
        if proxy:
            p = urllib.parse.urlsplit(
                proxy if '://' in proxy else 'http://' + proxy)
            if p.hostname:
                conn = cls(p.hostname, p.port or 80, timeout=REQ_TIMEOUT)
                if is_https:
                    conn.set_tunnel(parts.hostname,
                                    parts.port or 443)
                return conn, parts
        return cls(parts.netloc, timeout=REQ_TIMEOUT), parts

    def _fetch(self, host, path, params):
        # 长连接复用: 同一 host 的后续请求不再重复 TLS 握手, 进播放页明显更快
        target = path
        if params:
            target += '?' + urllib.parse.urlencode(params)
        conns = self._conns()
        entry = conns.get(host)
        if entry is None:
            entry = self._new_conn(host)
            conns[host] = entry
        conn, parts = entry
        if not parts.scheme.startswith('https') and \
                (os.environ.get('http_proxy') or os.environ.get('HTTP_PROXY')):
            target = host + target  # HTTP 走代理时要用绝对地址
        try:
            conn.request('GET', target, headers=self._sign_headers())
            resp = conn.getresponse()
            return resp.headers, resp.read()
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            conns.pop(host, None)
            raise

    def _api(self, path, params=None):
        """发一个签名请求并解密响应, 返回 dict。失败返回 {}。"""
        hosts = list(HOSTS)
        if self._host in hosts:
            hosts.remove(self._host)
            hosts.insert(0, self._host)
        last_err = None
        for host in hosts:
            for _ in range(2):
                try:
                    headers, body = self._fetch(host, path, params)
                    self._host = host
                    return self._decrypt(headers, body)
                except Exception as e:  # 网络层失败: 同 host 重试一次, 再换 host
                    last_err = e
                    time.sleep(0.5)
        if last_err:
            raise last_err
        return {}

    @staticmethod
    def _decrypt(headers, body):
        idx = None
        if headers is not None:
            raw = headers.get('mcg821-a')
            if raw is not None:
                try:
                    idx = int(str(raw).strip())
                except Exception:
                    idx = None
        if idx is not None and 0 <= idx < len(RESP_KEYS) and body and len(body) > 28:
            key = RESP_KEYS[idx].encode()
            plain = aes_gcm_decrypt(key, body[:12], body[12:])
            return json.loads(plain.decode('utf-8'))
        # 兜底: 个别响应可能是明文 JSON
        try:
            return json.loads(body.decode('utf-8'))
        except Exception:
            return {}

    # ---- 数据整形 ---------------------------------------------------------
    @staticmethod
    def _item(v):
        return {
            'vod_id': str(v.get('vod_id', '')),
            'vod_name': v.get('vod_name', ''),
            'vod_pic': v.get('vod_pic', ''),
            'vod_remarks': v.get('vod_remarks', ''),
        }

    @staticmethod
    def _join(val):
        if isinstance(val, list):
            return ','.join(str(x) for x in val)
        return val or ''

    # ---- 五件套 -----------------------------------------------------------
    def _home_data(self):
        # 首页数据带 5 分钟缓存: 壳通常连调 homeContent + homeVideoContent, 不重复发请求
        now = time.time()
        cache = getattr(self, '_home_cache', None)
        if cache and now - cache[0] < 300:
            return cache[1], cache[2]
        classes = [{'type_id': k, 'type_name': v} for k, v in CATS.items()]
        items, seen = [], set()
        try:
            obj = self._api('/api.php/app/index/home')
            data = obj.get('data') or {}
            cats = data.get('categories') or []
            if cats:
                classes = [
                    {'type_id': str(c.get('type_id')), 'type_name': c.get('type_name', '')}
                    for c in cats
                ]
            for v in data.get('recommend') or []:
                vid = str(v.get('vod_id', ''))
                if vid and vid not in seen:
                    seen.add(vid)
                    items.append(self._item(v))
        except Exception:
            pass
        if len(items) < 12:
            # 站方推荐位只有几条, 首页太空: 并发补拉电影/剧集第一页凑满
            def _fill(tn):
                try:
                    o = self._api('/api.php/app/filter/vod',
                                  {'type_name': tn, 'page': '1'})
                    return o.get('data') or []
                except Exception:
                    return []
            ex = ThreadPoolExecutor(max_workers=2)
            try:
                futs = [ex.submit(_fill, tn) for tn in ('电影', '剧集')]
                for fut in futs:
                    try:
                        rows = fut.result(timeout=8)
                    except Exception:
                        rows = []
                    for v in rows:
                        vid = str(v.get('vod_id', ''))
                        if vid and vid not in seen:
                            seen.add(vid)
                            items.append(self._item(v))
            finally:
                ex.shutdown(wait=False)
        items = items[:30]
        self._home_cache = (now, classes, items)
        return classes, items

    def homeContent(self, filter):
        classes, items = self._home_data()
        return {'class': classes, 'filters': {}, 'list': items}

    def homeVideoContent(self):
        return {'list': self._home_data()[1]}

    def categoryContent(self, tid, pg, filterable, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        params = {'type_name': CATS.get(str(tid), ''), 'page': str(pg)}
        extend = extend or {}
        for key in ('class', 'area', 'year', 'sort', 'lang'):
            if extend.get(key):
                params[key] = extend[key]
        try:
            obj = self._api('/api.php/app/filter/vod', params)
            items = obj.get('data') or []
        except Exception:
            items = []
        lst = [self._item(v) for v in items]
        # 服务端回的 pageCount/total 不可信 (恒为本页条数), 按满页推断有下一页
        pagecount = pg + 1 if len(lst) >= 24 else pg
        return {'list': lst, 'page': pg, 'pagecount': pagecount,
                'limit': 24, 'total': pagecount * 24}

    def detailContent(self, array):
        if not array:
            return {'list': []}
        vid = str(array[0])
        try:
            obj = self._api('/api.php/app/vod/get_detail', {'vod_id': vid})
        except Exception:
            return {'list': []}
        rows = obj.get('data') or []
        if not rows:
            return {'list': []}
        v = rows[0]
        players = {}
        for p in obj.get('vodplayer') or []:
            players[p.get('from')] = p
        froms = (v.get('vod_play_from') or '').split('$$$')
        groups = (v.get('vod_play_url') or '').split('$$$')
        lines = []
        for frm, grp in zip(froms, groups):
            if not frm or frm in DROP_FROM:
                continue
            meta = players.get(frm) or {}
            if str(meta.get('decode_status')) == '2':
                continue
            show = meta.get('show') or frm
            try:
                order = float(meta.get('sort') or 0)
            except Exception:
                order = 0
            eps = []
            for ep in grp.split('#'):
                if '$' not in ep:
                    continue
                name, token = ep.split('$', 1)
                eps.append('%s$%s@@%s' % (name, frm, token))
            if eps:
                lines.append((order, show, frm, '#'.join(eps)))
        lines.sort(key=lambda x: (_line_rank(x[1], x[2]), -x[0]))
        vod = {
            'vod_id': str(v.get('vod_id', vid)),
            'vod_name': v.get('vod_name', ''),
            'vod_pic': v.get('vod_pic', ''),
            'vod_year': str(v.get('vod_year', '')),
            'vod_area': self._join(v.get('vod_area')),
            'vod_class': self._join(v.get('vod_class')),
            'vod_actor': v.get('vod_actor', ''),
            'vod_director': v.get('vod_director', ''),
            'vod_remarks': v.get('vod_remarks', ''),
            'type_name': v.get('type_name', ''),
            'vod_content': re.sub(r'<[^>]+>', '', v.get('vod_content') or ''),
            'vod_play_from': '$$$'.join(x[1] for x in lines),
            'vod_play_url': '$$$'.join(x[3] for x in lines),
        }
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        try:
            frm, token = str(id).split('@@', 1)
        except Exception:
            return {'parse': 0, 'url': ''}
        try:
            obj = self._api('/api.php/app/decode/url/', {
                'url': token, 'vodFrom': frm, '_t': int(time.time() * 1000)})
        except Exception:
            return {'parse': 0, 'url': ''}
        if obj.get('code') == 1 and obj.get('data'):
            return {'parse': 0, 'url': str(obj['data']).strip(),
                    'header': {'User-Agent': UA}}
        return {'parse': 0, 'url': ''}

    def searchContent(self, key, quick, pg='1'):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            obj = self._api('/api.php/app/search/index',
                            {'wd': key, 'page': str(pg)})
            items = obj.get('data') or []
        except Exception:
            items = []
        return {'list': [self._item(v) for v in items], 'page': pg}
