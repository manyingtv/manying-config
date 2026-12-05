# 影探 v1.2 · 2026-11-29（网页平台线路解析已失效，详情中直接剔除）
# -*- coding: utf-8 -*-
"""
影探4K —— 曼影视自研单站 py 源（纯标准库，零第三方依赖）

协议：MacCMS App 接口（cms.lyyytv.cn /api.php/app/*）+ fys 解析接口。
分类/列表/搜索/详情走 CMS 接口；剧集地址带 lvdou+ / ldmax 加密的在本地
用纯标准库手写 AES-CBC 解开；播放时按线路类型派发 fys 解析（网页版/4K
两档 parsesId），解析结果若是 baidu.con 加密形态同样本地解开。
详情页带真实分辨率探测：对疑似 4K 的线路取流文件头解析宽高，线路名后
缀标 2160P/1080P 并按分辨率排序（探测失败不影响出线路）。
分步诊断记在详情页「简介」的末尾，盒子上点开简介即可看卡在哪一步。
本站只做影探本体，不含任何跨源补线。
"""
import base64
import gzip
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object

# ==================== CONFIG ====================
HOST = 'http://cms.lyyytv.cn'                    # CMS 接口主站
CMS_KEY = 'wP5bvxoc3yv7FoBQENFZuAF0EUYr4LTy'    # lvdou+ 地址解密钥（前16字节=key，后16字节=iv）
PARSE_API = 'http://fys.lyyytv.cn/api/index?appid=10001&videoUrl='  # fys 解析接口
# fys 解析档: 站方会轮换可用档位 (现行罐子用 3, 本 py 旧版用 5/6), 故自动轮试——
# 按 PARSE_CANDIDATES 顺序试, 命中后记为当前可用档下次优先直达, 失效自动再轮试。
PARSE_CANDIDATES = (3, 5, 6, 1, 2, 4)
UA_CMS = 'okhttp/4.12.0'                          # CMS 接口 UA
UA_WEB = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36')     # 分辨率探测 UA
TIMEOUT = 9.0                                     # CMS 接口超时（秒）
PLATFORM_HOSTS = {          # 正版平台页面线路：解析已失效，详情里直接剔除
    'v.qq.com', 'www.iqiyi.com', 'iqiyi.com', 'v.youku.com',
    'www.bilibili.com', 'bilibili.com', 'www.mgtv.com', 'mgtv.com',
}
PROBE_RES = True                                  # 详情页是否做真实分辨率探测
HOME_TTL = 6 * 3600                               # 首页分类缓存（秒）
PLAY_TTL = 120                                    # 播放地址缓存（秒）
# ================== CONFIG 结束 ==================

# ==================== 基础工具 ====================
def text(value):
    return '' if value is None else str(value).strip()


def as_list(value):
    return value if isinstance(value, list) else []


def as_dict(value):
    return value if isinstance(value, dict) else {}


def loads(value):
    """宽松 JSON 解析：容忍前后缀、非 JSON 内容。"""
    try:
        if not value:
            return {}
        if isinstance(value, (bytes, bytearray)):
            value = value.decode('utf-8', 'replace')
        value = str(value).strip()
        if value[:1] not in ('{', '['):
            m = re.search(r'[\{\[].*[\}\]]', value, re.S)
            if not m:
                return {}
            value = m.group(0)
        return json.loads(value)
    except Exception:
        return {}


def page_of(value):
    m = re.match(r'\s*[+-]?\d+', '' if value is None else str(value))
    n = int(m.group(0)) if m else 0
    return max(1, n) if n else 1


def clean_name(value):
    """线路/标题清洗：去掉 $ # | 以及多余空白，避免破坏 TVBox 分隔符。"""
    s = text(value)
    for ch in ('$', '#', '$$$', '|'):
        s = s.replace(ch, ' ')
    return re.sub(r'\s+', ' ', s).strip()


# ==================== 缓存 ====================
_CACHE = {}
_CACHE_LOCK = threading.Lock()


def cache_get(key):
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if not hit:
            return None
        if hit[0] < time.time():
            _CACHE.pop(key, None)
            return None
        return hit[1]


def cache_put(key, value, ttl):
    with _CACHE_LOCK:
        if len(_CACHE) > 800:
            now = time.time()
            dead = [k for k, v in _CACHE.items() if v[0] < now]
            for k in dead[:300]:
                _CACHE.pop(k, None)
            if len(_CACHE) > 1000:
                _CACHE.clear()
        _CACHE[key] = (time.time() + ttl, value)


# ==================== HTTP 层 ====================
_CTX = [None, False]


def ssl_ctx():
    if _CTX[1] is False:
        try:
            c = ssl.create_default_context()
            c.check_hostname = False
            c.verify_mode = ssl.CERT_NONE
            _CTX[0] = c
        except Exception:
            _CTX[0] = None
        _CTX[1] = True
    return _CTX[0]


_URL_SAFE = ":/?#[]@!$&'()*+,;=%~"


def safe_url(value):
    """urllib 不接受 URL 里的非 ASCII（中文文件名很常见）→ 百分号编码掉。"""
    u = text(value).strip()
    try:
        u.encode('ascii')
        return u
    except Exception:
        try:
            return urllib.parse.quote(u, safe=_URL_SAFE)
        except Exception:
            return u


def http(url, method='GET', headers=None, data=None, timeout=8.0,
         retries=2, backoff=0.35):
    """返回 (status, body_bytes)。网络/瞬时错误自动重试，绝不抛异常。"""
    url = safe_url(url)
    hdr = {'User-Agent': UA_WEB, 'Accept': '*/*', 'Accept-Encoding': 'gzip'}
    if headers:
        hdr.update(headers)
    tries = max(1, int(retries))
    last = (0, b'')
    for i in range(tries):
        if i:
            time.sleep(backoff * i)
        try:
            req = urllib.request.Request(url, data=data, headers=hdr, method=method)
            kw = {'timeout': timeout}
            ctx = ssl_ctx()
            if ctx is not None:
                kw['context'] = ctx
            with urllib.request.urlopen(req, **kw) as rsp:
                body = rsp.read()
                enc = (rsp.headers.get('Content-Encoding') or '').lower()
                if 'gzip' in enc:
                    try:
                        body = gzip.decompress(body)
                    except Exception:
                        pass
                elif 'deflate' in enc:
                    try:
                        body = zlib.decompress(body)
                    except Exception:
                        try:
                            body = zlib.decompress(body, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                status = rsp.getcode()
                if status in (429, 500, 502, 503, 504) and i < tries - 1:
                    last = (status, body)
                    continue
                return (status, body)
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read()
            except Exception:
                body = b''
            last = (exc.code, body)
            if exc.code in (429, 500, 502, 503, 504) and i < tries - 1:
                continue
            return last
        except (socket.timeout, ssl.SSLError, urllib.error.URLError, OSError):
            last = (0, b'')
            continue
        except Exception:
            last = (0, b'')
            continue
    return last


def http_text(url, method='GET', headers=None, data=None, timeout=8.0,
              retries=2, charset='utf-8'):
    st, body = http(url, method, headers, data, timeout, retries)
    if not body:
        return st, ''
    try:
        return st, body.decode(charset, 'replace')
    except Exception:
        return st, body.decode('utf-8', 'replace')


def http_json(url, method='GET', headers=None, data=None, timeout=8.0, retries=2):
    st, txt = http_text(url, method, headers, data, timeout, retries)
    if not txt:
        return {}
    return loads(txt)


def http_cached(key, ttl, fn):
    hit = cache_get(key)
    if hit is not None:
        return hit
    value = fn()
    if value:
        cache_put(key, value, ttl)
    return value


def is_url(value):
    try:
        p = urllib.parse.urlparse(text(value))
        return p.scheme in ('http', 'https') and bool(p.netloc)
    except Exception:
        return False


_STREAM_RE = re.compile(r'\.(?:m3u8|mpd)$', re.I)
_MEDIA_RE = re.compile(r'\.(?:mp4|m3u8|mpd|flv|avi|mkv|ts|mov|wmv|webm|m4v)$', re.I)


def is_stream_url(url):
    if not is_url(url):
        return False
    return bool(_STREAM_RE.search(urllib.parse.urlparse(text(url)).path))


def is_media_url(url):
    if not is_url(url):
        return False
    return bool(_MEDIA_RE.search(urllib.parse.urlparse(text(url)).path))


# ==================== 纯标准库 AES（仅解密：CBC） ====================
def _xtime(a):
    a <<= 1
    return (a ^ 0x1B) & 0xFF if a & 0x100 else a


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return r


_SBOX = None
_INV_SBOX = None


def _aes_tables():
    global _SBOX, _INV_SBOX
    if _SBOX is not None:
        return
    exp = [0] * 256
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x = _gmul(x, 0x03)
    sb = [0] * 256
    ib = [0] * 256
    for i in range(256):
        inv = 0 if i == 0 else exp[(255 - log[i]) % 255]
        t = inv
        s = inv
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            t ^= s
        sb[i] = t ^ 0x63
        ib[sb[i]] = i
    _SBOX = bytes(sb)
    _INV_SBOX = bytes(ib)


def _expand_key(key):
    """支持 16(128)/24(192)/32(256) 字节密钥，返回轮密钥列表。"""
    _aes_tables()
    nk = len(key) // 4
    if nk not in (4, 6, 8):
        raise ValueError('bad aes key length')
    total = 4 * (nk + 7)
    w = [list(key[i * 4:i * 4 + 4]) for i in range(nk)]
    rcon = 1
    for i in range(nk, total):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= rcon
            rcon = _xtime(rcon)
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return [sum(w[i:i + 4], []) for i in range(0, total, 4)]


def _shift_rows(state, encrypt):
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            out[r + 4 * c] = state[r + 4 * ((c + (r if encrypt else -r)) % 4)]
    return out


def _mul9(x):
    return _xtime(_xtime(_xtime(x))) ^ x


def _mul11(x):
    return _xtime(_xtime(_xtime(x))) ^ _xtime(x) ^ x


def _mul13(x):
    return _xtime(_xtime(_xtime(x))) ^ _xtime(_xtime(x)) ^ x


def _mul14(x):
    return _xtime(_xtime(_xtime(x))) ^ _xtime(_xtime(x)) ^ _xtime(x)


def _inv_mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        out[0 + 4 * c] = _mul14(a) ^ _mul11(b) ^ _mul13(d) ^ _mul9(e)
        out[1 + 4 * c] = _mul9(a) ^ _mul14(b) ^ _mul11(d) ^ _mul13(e)
        out[2 + 4 * c] = _mul13(a) ^ _mul9(b) ^ _mul14(d) ^ _mul11(e)
        out[3 + 4 * c] = _mul11(a) ^ _mul13(b) ^ _mul9(d) ^ _mul14(e)
    return out


def _dec_block(block, rk):
    nr = len(rk) - 1
    st = [s ^ k for s, k in zip(block, rk[nr])]
    for r in range(nr - 1, 0, -1):
        st = _shift_rows(st, False)
        st = [_INV_SBOX[b] for b in st]
        st = [s ^ k for s, k in zip(st, rk[r])]
        st = _inv_mix_columns(st)
    st = _shift_rows(st, False)
    st = [_INV_SBOX[b] for b in st]
    return bytes([s ^ k for s, k in zip(st, rk[0])])


def cbc_decrypt(key, iv, data, unpad=False):
    rk = _expand_key(key)
    out = bytearray()
    prev = iv
    end = len(data) - len(data) % 16
    for i in range(0, end, 16):
        blk = data[i:i + 16]
        out += bytes(a ^ b for a, b in zip(_dec_block(blk, rk), prev))
        prev = blk
    res = bytes(out)
    if unpad and res:
        n = res[-1]
        if 1 <= n <= 16 and res[-n:] == bytes([n]) * n:
            res = res[:-n]
    return res


# ==================== 影探本体（CMS + fys 解析） ====================
class Yingtan(object):
    """影探4K 本体：CMS 接口取数据，fys 接口解析播放，本地解 lvdou+/ldmax 加密地址。"""

    NAME = '影探'
    DEC_PREFIX = 'https://baidu.con/'
    PAGE_LIMIT = 20

    FILTER_NAMES = {
        'class': '类型', 'area': '地区', 'lang': '语言', 'year': '年份',
        'letter': '字母', 'by': '排序', 'sort': '顺序',
    }

    _B64_RE = re.compile(r'(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?')
    _LDMAX_RE = re.compile(r'^https?://ldmax\.cooom/', re.I)
    _4K_HOST_RE = re.compile(
        r'(?:^|\.)(?:ym4kjx|hd4kjx|sd4kjx|mm4kjx|mv4kjx|vk4kjx)\.lyyytv\.cn$', re.I)

    def __init__(self, timeout=TIMEOUT, log=None):
        self.timeout = timeout
        self.host = HOST
        self.cms_key = CMS_KEY
        self.parse_api = PARSE_API
        self.probe_res = PROBE_RES
        self._log = log or (lambda step, ok, note='': None)
        self.headers = {'User-Agent': UA_CMS}
        self.parse_headers = {'User-Agent': UA_CMS, 'Accept-Encoding': 'identity'}

    # ---------- CMS 接口 ----------
    def cms(self, path, params=None):
        query = urllib.parse.urlencode(params or {})
        url = '%s/api.php/app/%s?%s' % (self.host, path, query)
        key = 'yt:cms:%s' % url
        cached = cache_get(key)
        if cached is not None:
            return cached
        data = http_json(url, headers=self.headers, timeout=self.timeout, retries=2)
        if not isinstance(data, dict) or not data:
            self._log('CMS接口 %s' % path, False, '无响应或非JSON')
            return {}
        code = data.get('code')
        if code is not None:
            try:
                ok = int(code) in (1, 200)
            except (TypeError, ValueError):
                ok = False
            if not ok:
                self._log('CMS接口 %s' % path, False, 'code=%s' % code)
                return {}
        cache_put(key, data, 60)
        return data

    # ---------- 地址解密 ----------
    def _unb64(self, value):
        clean = re.sub(r'\s+', '', text(value))
        if not clean or not self._B64_RE.fullmatch(clean):
            return None
        try:
            return base64.b64decode(clean)
        except Exception:
            return None

    def decrypt_lvdou(self, value):
        original = text(value)
        if not original.startswith('lvdou+') or not self.cms_key:
            return original
        try:
            encrypted = self._unb64(original[6:])
            if not encrypted:
                return original
            key = self.cms_key[:16].encode('utf-8')
            iv = self.cms_key[16:32].encode('utf-8') if len(self.cms_key) >= 32 else key
            plain = cbc_decrypt(key, iv, encrypted, unpad=True)
            result = plain.decode('utf-8', 'replace').strip()
            if result.startswith('http'):
                return result
        except Exception:
            pass
        return original

    def decrypt_ldmax(self, value, depth=0):
        if depth > 5:
            return ''
        url = text(value)
        decoded = self._unb64(url)
        if decoded:
            url = re.sub(r'\s+', '', decoded.decode('utf-8', 'replace'))
        if not self._LDMAX_RE.match(url):
            return url
        path = self._LDMAX_RE.sub('', url)
        if len(path) <= 16:
            return ''
        try:
            key = path[:16][::-1].encode('utf-8')
            encrypted = self._unb64(path[16:])
            if not encrypted or len(encrypted) % 16:
                return ''
            plain = bytearray(cbc_decrypt(key, key, encrypted))
            pad = plain[-1] if plain else 0
            if 0 < pad <= 16:
                del plain[-pad:]
            result = bytes(plain).decode('utf-8', 'replace').strip()
            return self.decrypt_ldmax(result, depth + 1) \
                if self._LDMAX_RE.match(result) else result
        except Exception:
            return ''

    def resolve_parse(self, body):
        """解 fys 解析接口的返回：JSON 里取 url/playUrl/link；baidu.con 形态本地 AES 解开。"""
        body = text(body)
        if not body:
            return ''
        candidate = body
        if body.startswith('{'):
            parsed = loads(body)
            for key in ('url', 'playUrl', 'link'):
                if isinstance(parsed, dict) and parsed.get(key):
                    candidate = text(parsed[key])
                    break
            else:
                inner = as_dict(as_dict(parsed).get('data'))
                for key in ('url', 'playUrl', 'link'):
                    if inner.get(key):
                        candidate = text(inner[key])
                        break
        if not candidate.startswith(self.DEC_PREFIX):
            return candidate

        rest = candidate[len(self.DEC_PREFIX):]
        if len(rest) <= 16:
            return ''
        key = rest[:16].encode('utf-8')
        cipher_b64 = rest[16:]
        try:
            encrypted = base64.b64decode(cipher_b64, validate=False)
            result = cbc_decrypt(key, key, encrypted, unpad=True).decode('utf-8', 'replace').strip()
            if result.startswith('http'):
                return result
        except Exception:
            pass
        return ''

    def parse_url(self, raw, parse_id):
        if not raw:
            return ''
        target = '%s%s&parsesId=%d' % (
            self.parse_api, urllib.parse.quote(raw, safe="!'()*"), parse_id)
        st, txt = http_text(target, headers=self.parse_headers, timeout=20, retries=2)
        if st and st < 400 and txt:
            resolved = self.resolve_parse(txt)
            if resolved and resolved.startswith('http'):
                return resolved
        return ''

    def _parse_order(self):
        order = []
        good = getattr(self, '_parse_good', None)
        if good:
            order.append(good)
        for pid in PARSE_CANDIDATES:
            if pid not in order:
                order.append(pid)
        return order[:4]

    def parse_auto(self, raw):
        """自动轮试解析档: 第一个解出地址的档记为当前可用档, 下次优先直达。"""
        if not raw:
            return ''
        for pid in self._parse_order():
            resolved = self.parse_url(raw, pid)
            if resolved:
                self._parse_good = pid
                return resolved
        return ''

    def is_4k_source(self, url):
        if not is_url(url):
            return False
        host = (urllib.parse.urlparse(text(url)).hostname or '').lower()
        if host and self._4K_HOST_RE.search(host):
            return True
        return is_media_url(url) and not is_stream_url(url)

    # ---------- 列表 ----------
    @staticmethod
    def _paginate(data, page):
        lst = as_list(data.get('list'))
        try:
            limit = int(data.get('limit') or 0)
        except (TypeError, ValueError):
            limit = 0
        if limit <= 0:
            limit = Yingtan.PAGE_LIMIT
        try:
            pagecount = int(data.get('pagecount') or 0)
        except (TypeError, ValueError):
            pagecount = 0
        if pagecount <= 0:
            pagecount = page + (1 if len(lst) >= limit else 0)
        try:
            total = int(data.get('total'))
        except (TypeError, ValueError):
            total = (page - 1) * limit + len(lst) + (1 if pagecount > page else 0)
        return {'list': lst, 'page': page, 'pagecount': pagecount,
                'limit': limit, 'total': total}

    def home(self):
        def build():
            data = self.cms('nav', {'token': ''})
            classes, filters = [], {}
            for item in as_list(data.get('list')):
                if not isinstance(item, dict):
                    continue
                if item.get('type_id') is None or not text(item.get('type_name')):
                    continue
                tid = text(item['type_id'])
                classes.append({'type_id': tid, 'type_name': text(item['type_name'])})
                ext = as_dict(item.get('type_extend'))
                groups = []
                for key, name in self.FILTER_NAMES.items():
                    values = [v for v in (text(x) for x in text(ext.get(key)).split(',')) if v]
                    values = list(dict.fromkeys(values))
                    if values:
                        groups.append({
                            'key': key, 'name': name, 'init': '',
                            'value': [{'n': '全部', 'v': ''}] +
                                     [{'n': v, 'v': v} for v in values],
                        })
                if groups:
                    filters[tid] = groups
            return {'class': classes, 'filters': filters} if classes else {}
        got = http_cached('yt:nav', HOME_TTL, build)
        return got or {'class': [], 'filters': {}}

    def home_vod(self):
        def build():
            data = self.cms('index_video', {'token': ''})
            vlist = []
            for item in as_list(data.get('list')):
                if isinstance(item, dict):
                    vlist.extend(as_list(item.get('vlist')))
            return {'list': vlist} if vlist else {}
        got = http_cached('yt:index', 600, build)
        return got or {'list': []}

    def category(self, tid, pg, extend):
        page = page_of(pg)
        tid = text(tid)
        if not tid:
            return {'list': [], 'page': page, 'pagecount': 0, 'limit': self.PAGE_LIMIT,
                    'total': 0}
        ext = extend if isinstance(extend, dict) else loads(extend)
        params = {'tid': tid, 'pg': str(page), 'limit': '18'}
        for key in self.FILTER_NAMES:
            value = text(as_dict(ext).get(key))
            if value and value != 'all':
                params[key] = value
        data = self.cms('video', params)
        return self._paginate(data, page)

    def search(self, key, pg):
        wd = text(key)
        page = page_of(pg)
        if not wd:
            return {'list': [], 'page': page, 'pagecount': 0, 'limit': self.PAGE_LIMIT,
                    'total': 0}
        data = self.cms('search', {'text': wd, 'pg': str(page)})
        lst = [dict((k, v) for k, v in item.items() if k != 'type')
               for item in as_list(data.get('list')) if isinstance(item, dict)]
        data['list'] = lst
        return self._paginate(data, page)

    # ---------- 详情（带真实分辨率探测） ----------
    def playlist(self, value):
        parts = []
        for entry in text(value).split('#'):
            sep = entry.find('$')
            if sep <= 0 or not text(entry[sep + 1:]):
                continue
            parts.append('%s$%s' % (text(entry[:sep]), self.decrypt_lvdou(entry[sep + 1:])))
        return '#'.join(parts)

    def _probe_res(self, url):
        hdr = {'User-Agent': UA_WEB, 'Accept-Encoding': 'identity', 'Range': 'bytes=0-49151'}
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=4) as r:
                buf = r.read()
            if len(buf) < 2048:
                return 0, 0
            if buf[:4] == b'\x1aE\xdf\xa3':
                for tag in (b'V_MPEGH/ISO/HEVC', b'V_MPEG4/ISO/AVC', b'V_AV1'):
                    i = buf.find(tag)
                    if i < 0:
                        continue
                    seg = buf[i:i + 8192]
                    vals = {}
                    k = 0
                    while k < len(seg) - 2:
                        key = seg[k]
                        if key in (0xb0, 0xba) and 0x80 <= seg[k + 1] <= 0x8f:
                            n = seg[k + 1] & 0x7f
                            if 1 <= n <= 8 and k + 2 + n <= len(seg):
                                if key not in vals:
                                    vals[key] = int.from_bytes(seg[k + 2:k + 2 + n], 'big')
                                k += 2 + n
                                continue
                        k += 1
                    if vals.get(0xb0, 0) >= 320:
                        return vals.get(0xb0, 0), vals.get(0xba, 0)
            else:
                for tag in (b'hvc1', b'hev1', b'avc1', b'dvh1', b'dvhe', b'av01', b'vp09'):
                    start = 0
                    while True:
                        i = buf.find(tag, start)
                        if i < 0:
                            break
                        start = i + 4
                        if i < 4 or i + 32 > len(buf):
                            continue
                        w = int.from_bytes(buf[i + 28:i + 30], 'big')
                        h = int.from_bytes(buf[i + 30:i + 32], 'big')
                        if 320 <= w <= 8192 and 120 <= h <= 8192:
                            return w, h
        except Exception:
            pass
        return 0, 0

    def _probe_line(self, raw):
        for pid in self._parse_order()[:2]:
            target = '%s%s&parsesId=%d' % (self.parse_api, urllib.parse.quote(raw, safe="!'()*"), pid)
            try:
                txt = http_text(target, headers=self.parse_headers, timeout=6, retries=1)[1]
                real = self.resolve_parse(txt)
                if not real.startswith('http'):
                    continue
                return self._probe_res(real)
            except Exception:
                continue
        return 0, 0

    @staticmethod
    def _res_tag(w, h):
        if not w or not h:
            return ''
        if w >= 3000 or h >= 1800:
            return '2160P'
        if w >= 1800 or h >= 900:
            return '1080P'
        if h >= 620:
            return '720P'
        return '%dP' % h

    def detail(self, vid):
        vid = text(vid)
        if not vid:
            return {}
        data = as_dict(self.cms('video_detail', {'id': vid}).get('data'))
        if not data:
            self._log('详情', False, 'id=%s 接口无数据' % vid)
            return {}
        players = data.get('vod_url_with_player')
        vod = dict((k, v) for k, v in data.items() if k != 'vod_url_with_player')
        names = text(vod.get('vod_play_from')).split('$$$')
        if isinstance(players, list):
            sources = players
        else:
            sources = [
                {'name': names[i] if i < len(names) else '', 'url': u}
                for i, u in enumerate(text(vod.get('vod_play_url')).split('$$$'))
            ]
        froms, urls, raws = [], [], []
        for index, source in enumerate(sources):
            if not isinstance(source, dict):
                continue
            url = self.playlist(source.get('url'))
            if not url:
                continue
            _first = url.split('#')[0].split('$')[-1]
            _host = (urllib.parse.urlparse(_first).hostname or '').lower()
            if _host in PLATFORM_HOSTS:
                continue
            name = text(source.get('name')) or text(source.get('code')) or '线路%d' % (index + 1)
            froms.append(clean_name(name))
            urls.append(url)
            first = url.split('#')[0].split('$')[-1]
            raws.append(first if self.is_4k_source(first) else '')

        res_map = {}
        if self.probe_res:
            picks = [(i, raws[i]) for i in range(len(raws)) if raws[i]][:3]
            if picks:
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                    futures = {pool.submit(self._probe_line, raw): i for i, raw in picks}
                    try:
                        for f in concurrent.futures.as_completed(futures, timeout=8):
                            idx = futures[f]
                            try:
                                res_map[idx] = f.result()
                            except Exception:
                                pass
                    except Exception:
                        # 探测超时就用已拿到的结果，绝不拖垮详情出线路
                        pass

        order = []
        for i, name in enumerate(froms):
            w, h = res_map.get(i, (0, 0))
            tag = self._res_tag(w, h)
            if tag:
                name = '%s · %s' % (name, tag)
            order.append((h, i, name))
        order.sort(key=lambda x: (-x[0], x[1]))

        vod['vod_play_from'] = '$$$'.join([x[2] for x in order])
        vod['vod_play_url'] = '$$$'.join([urls[x[1]] for x in order])
        self._log('详情', True, '线路%d个' % len(froms))
        return vod

    # ---------- 播放 ----------
    def play(self, play_id):
        original = self.decrypt_lvdou(play_id)
        if not original:
            return {'parse': 0, 'url': '', 'header': dict(self.parse_headers)}
        if self._LDMAX_RE.match(original):
            decrypted = self.decrypt_ldmax(original)
            if decrypted:
                original = decrypted

        cache_key = 'yt:play:%s' % original
        cached = cache_get(cache_key)
        if cached:
            return {'parse': 0, 'url': cached, 'header': dict(self.parse_headers)}

        if self.is_4k_source(original):
            resolved = self.parse_auto(original) or original
            via = 'fys解析(4K线, 自动档位)'
        elif is_stream_url(original):
            resolved = original
            via = '流媒体直链'
        else:
            resolved = self.parse_auto(original)
            via = 'fys解析(网页线, 自动档位)'
            if not resolved and is_media_url(original):
                resolved = original
                via = '媒体直链兜底'

        if resolved:
            cache_put(cache_key, resolved, PLAY_TTL)
            self._log('播放', True, via)
        else:
            self._log('播放', False, '解析无结果')
        return {'parse': 0, 'url': resolved or '', 'header': dict(self.parse_headers)}


# ==================== Spider（TVBox 标准接口 + 盒子可见诊断） ====================
class Spider(_BaseSpider):
    def __init__(self):
        self.diag = []
        self.last_error = ''
        self.engine = Yingtan(log=self._diag_log)

    # ---------- 诊断 ----------
    def _diag_log(self, step, ok, note=''):
        line = '%s：%s%s' % (step, '成功' if ok else '失败', ('（%s）' % note) if note else '')
        self.diag.append(line)
        if len(self.diag) > 30:
            self.diag = self.diag[-30:]

    def _diag_episodes(self):
        lines = list(self.diag) or ['暂无诊断记录']
        return '#'.join('%s$diag%d' % (t, i) for i, t in enumerate(lines))

    def _diag_vod(self, vod_id='0'):
        lines = list(self.diag) or ['暂无诊断记录']
        return {'list': [{
            'vod_id': str(vod_id),
            'vod_name': '影探诊断（点开看卡在哪一步）',
            'vod_pic': '',
            'vod_remarks': '诊断',
            'vod_content': ' / '.join(lines),
            'vod_play_from': '诊断',
            'vod_play_url': self._diag_episodes(),
        }]}

    # ---------- 生命周期 ----------
    def getName(self):
        return '影探'

    def init(self, extend=''):
        cfg = {}
        try:
            if isinstance(extend, dict):
                cfg = extend
            elif isinstance(extend, str) and extend.strip().startswith('{'):
                cfg = loads(extend)
        except Exception:
            cfg = {}
        if text(cfg.get('host')):
            self.engine.host = text(cfg['host']).rstrip('/')
        if text(cfg.get('cms_key')):
            self.engine.cms_key = text(cfg['cms_key'])
        if text(cfg.get('parse_api')):
            self.engine.parse_api = text(cfg['parse_api'])
        if 'probe' in cfg:
            self.engine.probe_res = text(cfg.get('probe')).lower() not in ('0', 'false', 'no', 'off')
        self._diag_log('初始化', True, '主站 %s' % self.engine.host)
        return None

    def destroy(self):
        return None

    def isVideoFormat(self, url):
        return is_media_url(url)

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None

    # ---------- 首页 / 分类 / 搜索 ----------
    def homeContent(self, filter=True):
        try:
            data = self.engine.home()
        except Exception as exc:
            self.last_error = 'home:%s' % exc
            self._diag_log('首页', False, str(exc))
            data = {'class': [], 'filters': {}}
        if not as_list(data.get('list')):
            try:
                data['list'] = as_list(self.engine.home_vod().get('list'))[:30]
            except Exception:
                data['list'] = []
        if as_list(data.get('class')):
            self._diag_log('首页', True, '分类%d个/推荐%d条' % (
                len(as_list(data.get('class'))), len(as_list(data.get('list')))))
        return data

    def homeVideoContent(self):
        try:
            return self.engine.home_vod()
        except Exception as exc:
            self.last_error = 'home_vod:%s' % exc
            return {'list': []}

    def categoryContent(self, tid, pg='1', filter=True, extend=None):
        try:
            data = self.engine.category(tid, pg, extend)
        except Exception as exc:
            self.last_error = 'category:%s' % exc
            self._diag_log('分类', False, str(exc))
            return {'list': [], 'page': 1, 'pagecount': 0, 'limit': 18, 'total': 0}
        # 首屏空结果重试一次（原聚合版同款兜底：接口偶发空返）
        if not as_list(data.get('list')) and page_of(pg) == 1:
            try:
                data = self.engine.category(tid, pg, extend)
            except Exception:
                pass
        self._diag_log('分类 %s' % text(tid), bool(as_list(data.get('list'))),
                       '本页%d条/共%s' % (len(as_list(data.get('list'))), data.get('total')))
        return data

    def searchContent(self, key, quick=False, pg='1'):
        kw = text(key)
        if not kw:
            return {'list': []}
        try:
            data = self.engine.search(kw, page_of(pg))
        except Exception as exc:
            self.last_error = 'search:%s' % exc
            self._diag_log('搜索', False, str(exc))
            return {'list': []}
        self._diag_log('搜索「%s」' % kw, bool(as_list(data.get('list'))),
                       '命中%d条' % len(as_list(data.get('list'))))
        return data

    # ---------- 详情 ----------
    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        vid = text(vid)
        if not vid:
            return {'list': []}
        try:
            vod = self.engine.detail(vid)
        except Exception as exc:
            self.last_error = 'detail:%s' % exc
            self._diag_log('详情', False, str(exc))
            return self._diag_vod(vid)
        if not vod:
            return self._diag_vod(vid)
        if not text(vod.get('vod_id')):
            vod['vod_id'] = vid
        # v1.1: 诊断改放简介末尾, 不再单开线路(防自动换线误入/撑大选集)
        diag_lines = list(self.diag) or ['暂无诊断记录']
        vod['vod_content'] = ((text(vod.get('vod_content')) or '') + '\n\n【诊断】' + '；'.join(diag_lines)).strip()
        return {'list': [vod]}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=None):
        raw = id[0] if isinstance(id, (list, tuple)) and id else id
        raw = text(raw)
        if text(flag) == '诊断' or raw.startswith('diag'):
            return {'parse': 0, 'url': '',
                    'header': {'User-Agent': UA_CMS},
                    'msg': '这是诊断记录，不是播放地址'}
        if not raw:
            return {'parse': 0, 'url': '', 'header': {'User-Agent': UA_CMS}}
        try:
            got = self.engine.play(raw)
            return {'parse': 0, 'url': text(got.get('url')),
                    'header': got.get('header') or {'User-Agent': UA_CMS}}
        except Exception as exc:
            self.last_error = 'play:%s' % exc
            self._diag_log('播放', False, str(exc))
            return {'parse': 0, 'url': '', 'header': {'User-Agent': UA_CMS}}
