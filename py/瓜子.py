# -*- coding: utf-8 -*-
"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '瓜子',
  lang: 'hipy',
})
================================================================================
瓜子 — 纯 Python / 标准库, hipy 字典返回。1 个站、2 条线
「瓜子APP$$$瓜子网页」, APP 在前、网页在后。

APP 线: 单域名 https://sdapi.wjwyms.com, /guazi/app-auth-v2, AES-128-CBC +
RSA 信封 + MD5 签名, 设备 signUp/signIn/refresh, token 内存存 30 分钟,
版本 3.0.6.4, 播放出 vd.wmvbo.com 的 decrypt m3u8。注意: 这套 app 协议与
2026-12-09 撤掉的旧版同族, 云端跑通不等于手机能播, 以电视/手机实测为准。
网页线: https://haiwaiapi.1fc8ab0.com/Pc/*, JSON, 浏览器 UA +
Origin https://gz360.tv, 无鉴权无加密, 播放出 wjm.eny7kg.com 的
decrypt m3u8, 是无设备绑定的兜底。
AES 与 RSA 均为纯 Python 实现(无第三方库), 密钥只在内存里用, 不落盘。
AES 解密用预计算乘法表, 大剧集列表解密比逐位 _gmul 快约 7 倍。
首页分类是写死的静态表(2026-12-11 沙箱实测, 与网页线现拉一致), homeContent
不走网络、秒回, 电视上后端慢/不通也不会空站; 分类列表仍现拉。
详情页: APP 线前台最多等 12 秒, 超时先回网页线出页, 后台继续取 APP 线
并按片缓存, 重进同一部直接出 APP 线; 每步请求带超时, 失败即返回已有
结果, 不无限等待。APP 鉴权 token 只存内存, 30 分钟有效, init 后台预热。
================================================================================
"""

# ---------------------------------------------------------------------------
# 域名表 (改域名只改这里)
# ---------------------------------------------------------------------------
WEB_HOST = 'https://haiwaiapi.1fc8ab0.com/Pc'
WEB_ORIGIN = 'https://gz360.tv'
APP_HOST = 'https://sdapi.wjwyms.com'

import base64
import concurrent.futures
import gzip
import hashlib
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


# 首页静态分类表: 2026-12-11 沙箱实测, 与网页线 /Search/GetCondition 现拉一致。
# 电视壳 homeContent 不走网络, 分类固定不变, 没必要现拉。
STATIC_CLASSES = [
    ('1', '电影'), ('74', 'AI漫剧'), ('2', '连续剧'), ('3', '综艺'),
    ('4', '动漫'), ('73', '电影解说'), ('64', '短剧'), ('70', '电竞解说'),
    ('71', '体育解说'), ('72', '音乐'),
]

APP_AUTH_PATH = '/guazi/app-auth-v2'
TOKEN_TTL = 1800
PAGE_SIZE = 20
SIGN_SALT = '*&zvdvdvddbfikkkumtmdwqppp?|4Y!s!2br'
_TIMEOUT_WEB = 5
_TIMEOUT_APP = 5
# 详情页护栏: APP 线前台最多等 10 秒(不是之前被撤掉的 8 秒, 也不是凭空的 15 秒)。
# 沙箱实测 APP 线暖启动约 5 秒、冷启动约 8 秒(AES 查表提速后), 8 秒护栏
# 在电视上必然砍掉 APP 线; 10 秒是能盖住一次正常冷启动的最小值, 详情页
# 最慢约 11 秒出页(之前 9.2 秒出页电视能打开, 50 秒打不开, 壳的丢弃线
# 在两者之间, 精确值没摸到, 所以不往 15 秒放)。
# 10 秒还没回来就先回网页线出页, APP 线后台继续取、按片缓存, 重进即出。
_DETAIL_APP_TIMEOUT = 10
_DETAIL_WEB_TIMEOUT = 10
_APP_LINES_CACHE_TTL = 600


def _remaining(deadline):
    # 截止时间还剩几秒; deadline 为 None 表示不限。
    if deadline is None:
        return None
    return deadline - time.monotonic()

_RSA_PRIV_N = int('7ba84aad62e2d734268d34f5a336c4e1074578918dc6e6f195de86ac51b18a6c5f32c301e81a49869713a2e02acb0005a6988a7ad50105b5f062c614d7036beb8f175663e608c0b2e2b63cbdd9621676cc523d3ce8353a67efe85c1756537fdbd46d0337713dc142d14b070a653df08ff702235bec0a6de08f64794aa900f58d', 16)
_RSA_PRIV_D = int('247fb80b1574ff305570b881087bd200d9b497b1deb726d387f8f6a74635b135eba3800bc006824d47aa7418d688b4a8f653700c7172abccd7f74fa03716bb73912a71657d1669555ebf1585f073719a359d778d757153eed436c9a87fa1db5d731faf44c48625dd6dff99396c377dc00bd87480db94c020fb088a299e4a71d', 16)
_RSA_PUB_N = int('d4339fbfcbcb0fb1691dd7f4504bae17db9f44530c455c51391e503ae4caabc673ecd09aa8491a23483cb9421c2f44e95a0fa4f04501ca318d8e019e929d079426c0a14c414847da94930aecdff31550cc63b2fe894ba39efe3b9c9722464e05660e1079e4469f5ec0f44906158ff4175ecc51e9ec11e44da42f9db20000f8c9', 16)
_RSA_PUB_E = 65537

APP_HEADERS = {
    'User-Agent': 'okhttp/3.12.0',
    'Content-Type': 'application/x-www-form-urlencoded',
    'Cache-Control': 'no-cache',
    'Referer': APP_HOST,
    'code': 'GZ0313',
    'lang': 'zh_cn',
    'Version': '2610029',
    'PackageName': 'com.j4e93118ac.a7852b1227.zcb468d62120261202',
    'Ver': '3.0.6.4',
    'api-ver': '3.0.6.4',
}
PLAY_HEADERS_APP = {'User-Agent': 'Lavf/57.83.100'}
WEB_HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'),
    'Referer': WEB_ORIGIN + '/',
}
PLAY_HEADERS_WEB = dict(WEB_HEADERS)

# 模块级 APP 认证状态 (与旧版同族: 设备号 + token, 只存内存)
_APP_STATE = {'version': 2, 'deviceKey': '', 'oldKey': '',
              'token': '', 'updatedAt': 0, 'registered': False}
# token 只允许一个线程去鉴权: init 预热线程、详情线程、播放线程可能同时
# 要 token, 不加锁会并行发起 3 次 signUp, 互相覆盖 deviceKey/token。
_TOKEN_LOCK = threading.Lock()
# init 预热只起一次的模块级标记(不能放实例上, 壳每次调用可能 new 新实例)。
_WARMING = {'on': False}
# APP 剧集列表按片缓存: 前台等不到 APP 线时后台继续取, 存进这里, 用户重进
# 同一部直接命中, 不用再走鉴权+两级接口。vod_id -> (lines, 存入时间戳)
_APP_LINES_CACHE = {}
_BG_POOL = None


def _bg_pool():
    global _BG_POOL
    if _BG_POOL is None:
        _BG_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=2)
    return _BG_POOL


def _cached_app_lines(vod_id):
    hit = _APP_LINES_CACHE.get(vod_id)
    if hit and time.time() - hit[1] < _APP_LINES_CACHE_TTL:
        return hit[0]
    return None


def _store_app_lines(vod_id, lines):
    if lines:
        _APP_LINES_CACHE[vod_id] = (lines, time.time())

_SBOX = (
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
)
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x11b) & 0xff if a & 0x80 else (a << 1) & 0xff
        b >>= 1
    return r


# AES 列混淆预计算乘法表: 原版每字节都要跑 _gmul 的逐位循环, 大列表解密
# (Vurl/show 一部 27 集约 12KB) 沙箱实测 372ms, 查表后 51ms, 约 7 倍。
# 表只在模块加载时算一次, 不影响加解密结果。
_MUL2 = [_gmul(x, 2) for x in range(256)]
_MUL3 = [_gmul(x, 3) for x in range(256)]
_MUL9 = [_gmul(x, 9) for x in range(256)]
_MUL11 = [_gmul(x, 11) for x in range(256)]
_MUL13 = [_gmul(x, 13) for x in range(256)]
_MUL14 = [_gmul(x, 14) for x in range(256)]


def _aes_round_keys(key):
    w = list(key)
    i = 4
    while len(w) < 176:
        t = w[-4:]
        if i % 4 == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        for x in t:
            w.append(w[-16] ^ x)
        i += 1
    return w


def _aes_encrypt_block(rk, block):
    s = [block[i] ^ rk[i] for i in range(16)]
    for rnd in range(1, 10):
        s = [_SBOX[b] for b in s]
        s = [s[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
        ns = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
            ns[4 * c] = _MUL2[a0] ^ _MUL3[a1] ^ a2 ^ a3
            ns[4 * c + 1] = a0 ^ _MUL2[a1] ^ _MUL3[a2] ^ a3
            ns[4 * c + 2] = a0 ^ a1 ^ _MUL2[a2] ^ _MUL3[a3]
            ns[4 * c + 3] = _MUL3[a0] ^ a1 ^ a2 ^ _MUL2[a3]
        s = [ns[i] ^ rk[16 * rnd + i] for i in range(16)]
    s = [_SBOX[b] for b in s]
    s = [s[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
    return bytes(s[i] ^ rk[160 + i] for i in range(16))


def _aes_decrypt_block(rk, block):
    s = [block[i] ^ rk[160 + i] for i in range(16)]
    for rnd in range(9, 0, -1):
        s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
        s = [_INV_SBOX[b] for b in s]
        s = [s[i] ^ rk[16 * rnd + i] for i in range(16)]
        ns = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
            ns[4 * c] = _MUL14[a0] ^ _MUL11[a1] ^ _MUL13[a2] ^ _MUL9[a3]
            ns[4 * c + 1] = _MUL9[a0] ^ _MUL14[a1] ^ _MUL11[a2] ^ _MUL13[a3]
            ns[4 * c + 2] = _MUL13[a0] ^ _MUL9[a1] ^ _MUL14[a2] ^ _MUL11[a3]
            ns[4 * c + 3] = _MUL11[a0] ^ _MUL13[a1] ^ _MUL9[a2] ^ _MUL14[a3]
        s = ns
    s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
    s = [_INV_SBOX[b] for b in s]
    return bytes(s[i] ^ rk[i] for i in range(16))


def _aes_cbc_encrypt(key, iv, data, pad=True):
    rk = _aes_round_keys(key)
    if pad:
        p = 16 - (len(data) % 16)
        data = data + bytes([p]) * p
    out = bytearray()
    prev = bytes(iv)
    for off in range(0, len(data), 16):
        blk = bytes(data[off + i] ^ prev[i] for i in range(16))
        enc = _aes_encrypt_block(rk, blk)
        out += enc
        prev = enc
    return bytes(out)


def _aes_cbc_decrypt(key, iv, data, unpad=True):
    rk = _aes_round_keys(key)
    out = bytearray()
    prev = bytes(iv)
    for off in range(0, len(data), 16):
        blk = bytes(data[off:off + 16])
        dec = _aes_decrypt_block(rk, blk)
        out += bytes(dec[i] ^ prev[i] for i in range(16))
        prev = blk
    if unpad and out:
        p = out[-1]
        if 1 <= p <= 16 and bytes(out[-p:]) == bytes([p]) * p:
            del out[-p:]
    return bytes(out)



def _s(v):
    return '' if v is None else str(v).strip()


def _page_no(v):
    try:
        n = int(v)
        return n if n > 0 else 1
    except Exception:
        return 1


def _valid_url(v):
    try:
        u = urllib.parse.urlparse(_s(v))
        return u.geturl() if u.scheme in ('http', 'https') and u.netloc else ''
    except Exception:
        return ''


# ---------------------------------------------------------------------------
# RSA (纯 Python, pow 大数运算)
# ---------------------------------------------------------------------------
def _rsa_public_encrypt(data):
    n, e = _RSA_PUB_N, _RSA_PUB_E
    k = (n.bit_length() + 7) // 8
    if len(data) > k - 11:
        raise ValueError('RSA 明文过长')
    pad_len = k - len(data) - 3
    pad = bytearray()
    while len(pad) < pad_len:
        b = os.urandom(1)
        if b != b'\x00':
            pad += b
    block = b'\x00\x02' + bytes(pad) + b'\x00' + data
    return pow(int.from_bytes(block, 'big'), e, n).to_bytes(k, 'big')


def _rsa_private_decrypt(data):
    n, d = _RSA_PRIV_N, _RSA_PRIV_D
    k = (n.bit_length() + 7) // 8
    out = bytearray()
    for off in range(0, len(data), k):
        chunk = data[off:off + k]
        m = pow(int.from_bytes(chunk, 'big'), d, n).to_bytes(k, 'big')
        if m[0] != 0 or m[1] != 2:
            raise ValueError('RSA 填充无效')
        zero = m.find(b'\x00', 2)
        if zero < 10:
            raise ValueError('RSA 填充无效')
        out += m[zero + 1:]
    return bytes(out)


# ---------------------------------------------------------------------------
# APP 线加解密
# ---------------------------------------------------------------------------
def _app_decrypt_response(data):
    session = json.loads(_rsa_private_decrypt(
        base64.b64decode(data['keys'])).decode('utf-8'))
    key = session['key'].encode('utf-8')
    iv = session['iv'].encode('utf-8')
    raw = data['response_key']
    enc = bytes.fromhex(raw) if re.match(r'^[0-9a-f]+$', raw, re.I) else base64.b64decode(raw)
    return json.loads(_aes_cbc_decrypt(key, iv, enc).decode('utf-8'))


def _app_form(body, token):
    session_key = os.urandom(8).hex()
    session_iv = os.urandom(8).hex()
    request_key = _aes_cbc_encrypt(
        session_key.encode('utf-8'), session_iv.encode('utf-8'),
        json.dumps(body, ensure_ascii=False).encode('utf-8')).hex().upper()
    keys = base64.b64encode(_rsa_public_encrypt(
        json.dumps({'key': session_key, 'iv': session_iv},
                   ensure_ascii=False).encode('utf-8'))).decode('ascii')
    t = str(int(time.time()))
    sign_str = ('token_id=,token=%s,phone_type=1,request_key=%s,app_id=1,'
                'time=%s,keys=%s%s' % (token, request_key, t, keys, SIGN_SALT))
    signature = hashlib.md5(sign_str.encode('utf-8')).hexdigest().upper()
    return urllib.parse.urlencode({
        'token': token, 'token_id': '', 'phone_type': '1', 'time': t,
        'phone_model': 'xiaomi-mi6', 'keys': keys, 'request_key': request_key,
        'signature': signature, 'app_id': '1', 'ad_version': '1'})


def _read_body(resp):
    raw = resp.read()
    if resp.headers.get('Content-Encoding') == 'gzip':
        raw = gzip.decompress(raw)
    return raw


def _http_post_json(url, body, headers, timeout):
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    headers = dict(headers)
    headers['Accept-Encoding'] = 'gzip, deflate'
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(_read_body(resp).decode('utf-8', 'ignore'))


def _http_post_form(url, form, headers, timeout):
    headers = dict(headers)
    headers['Accept-Encoding'] = 'gzip, deflate'
    req = urllib.request.Request(url, data=form.encode('utf-8'), headers=headers, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(_read_body(resp).decode('utf-8', 'ignore'))


class Spider(_BaseSpider):

    def __init__(self):
        self._home_cache = None
        self._home_cache_ts = 0

    def getName(self):
        return '瓜子'

    def init(self, extend=''):
        # 后台预热 APP token, 不阻塞返回: APP 线冷启动光鉴权就要 2 秒多,
        # 详情里再算上两级接口要 7 秒上下, 很容易撞上详情的 12 秒前台护栏。
        # token 预热好后详情里的 APP 线只剩两级接口, 5 秒内能回来。
        # 预热失败也无所谓, 详情里会再鉴权, 只是那次要走冷启动。
        # 标记放模块级 _WARMING: 壳每次调用可能 new 新实例, 放实例上会重复起线程。
        try:
            if not _APP_STATE.get('token') and not _WARMING['on']:
                _WARMING['on'] = True

                def _warm():
                    try:
                        self._app_token(deadline=time.monotonic() + 20)
                    except Exception:
                        pass
                    finally:
                        _WARMING['on'] = False

                threading.Thread(target=_warm, daemon=True).start()
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # 网页线
    # ------------------------------------------------------------------
    def _web(self, path, body=None):
        last = None
        for attempt in range(2):
            try:
                headers = dict(WEB_HEADERS)
                headers['Origin'] = WEB_ORIGIN
                headers['Content-Type'] = 'application/json'
                data = _http_post_json(WEB_HOST + path, body or {}, headers, _TIMEOUT_WEB)
                if int(data.get('code') or 0) != 200 or not isinstance(data.get('data'), dict):
                    raise RuntimeError('瓜子网页接口返回无效数据：%s' % path)
                return data['data']
            except Exception as e:  # noqa: BLE001 - 重试后才放弃
                last = e
                if attempt < 1:
                    time.sleep(0.5)
        raise last

    # ------------------------------------------------------------------
    # APP 线
    # ------------------------------------------------------------------
    def _app_call(self, endpoint, body, token, deadline=None):
        # 单步超时 _TIMEOUT_APP, 总耗时受 deadline 硬 cap: 截止一到立刻放弃,
        # 不再重试。无 deadline 时 refresh+signUp+signIn 各 2 次×8 秒,
        # 一次鉴权能拖 50 秒以上, 再被 _app 重试一次就上百秒。
        last = None
        for attempt in range(2):
            left = _remaining(deadline)
            if left is not None and left <= 0:
                raise TimeoutError('瓜子APP调用超时：%s' % endpoint)
            timeout = min(_TIMEOUT_APP, left) if left is not None else _TIMEOUT_APP
            try:
                data = _http_post_form(APP_HOST + '/App' + endpoint,
                                      _app_form(body, token or ''), APP_HEADERS, timeout)
                code = int(data.get('code') or 0)
                if code in (401, 403):
                    return None
                if code != 200:
                    raise RuntimeError('瓜子APP接口异常：%s' % endpoint)
                out = _app_decrypt_response(data['data'])
                return out if isinstance(out, dict) and out else None
            except Exception as e:  # noqa: BLE001
                last = e
                if attempt == 0:
                    left2 = _remaining(deadline)
                    if left2 is None or left2 > 0.5:
                        time.sleep(0.5)
        raise last

    def _app_token(self, force_token='', deadline=None):
        st = _APP_STATE
        if not st['deviceKey']:
            st['deviceKey'] = os.urandom(16).hex()
            st['oldKey'] = os.urandom(16).hex()
        if st['token'] and (force_token and st['token'] != force_token or
                            not force_token and time.time() - st['updatedAt'] < TOKEN_TTL):
            if not force_token or st['token'] != force_token:
                return st['token']
        # 鉴权只允许一个线程做: 预热线程、详情线程、播放线程可能同时要 token,
        # 不加锁会并行发起多次 signUp, 互相覆盖 deviceKey/token。
        with _TOKEN_LOCK:
            if st['token'] and (force_token and st['token'] != force_token or
                                not force_token and time.time() - st['updatedAt'] < TOKEN_TTL):
                if not force_token or st['token'] != force_token:
                    return st['token']
            out = None
            keys = {'new_key': st['deviceKey'], 'old_key': st['oldKey']}
            try:
                if st['token']:
                    out = self._app_call('/Authentication/Authenticator/refresh', {}, st['token'], deadline)
                if not (out and out.get('token')) and not st['registered']:
                    out = self._app_call('/Authentication/Device/signUp',
                                         dict(keys, phone_type=1, code=''), '', deadline)
            except Exception:
                out = None
            if not (out and out.get('token')):
                out = self._app_call('/Authentication/Device/signIn', keys, '', deadline)
            if not (out and out.get('token')):
                raise RuntimeError('瓜子APP游客认证失败')
            st['registered'] = True
            st['token'] = str(out['token'])
            st['updatedAt'] = time.time()
            return st['token']

    def _app(self, endpoint, body, deadline=None):
        token = self._app_token(deadline=deadline)
        out = self._app_call(endpoint, body, token, deadline)
        if out:
            return out
        token = self._app_token(token, deadline)
        out = self._app_call(endpoint, body, token, deadline)
        if not out:
            raise RuntimeError('瓜子APP鉴权失败或返回空数据：%s' % endpoint)
        return out

    # ------------------------------------------------------------------
    # 通用
    # ------------------------------------------------------------------
    @staticmethod
    def _remarks(item):
        r = _s(item.get('vod_remarks') or item.get('new_continue'))
        if r:
            return r
        cont = _s(item.get('vod_continu'))
        if cont and not re.match(r'^[0-9]+$', cont):
            return cont
        tid = _s(item.get('t_id') or item.get('cid') or item.get('d_type'))
        if tid == '1':
            return '电影'
        if _s(item.get('vod_title')):
            return _s(item.get('vod_title'))
        if not cont.isdigit():
            return ''
        unit = '期' if tid == '3' else '集'
        return ('全%s%s' % (cont, unit)) if item.get('is_end') is True else ('更新至%s%s' % (cont, unit))

    @staticmethod
    def _to_vod(item):
        return {'vod_id': _s(item.get('vod_id')), 'vod_name': _s(item.get('vod_name')),
                'vod_pic': _s(item.get('vod_pic') or item.get('pic')),
                'vod_remarks': Spider._remarks(item)}

    @staticmethod
    def _filter_option(key, group):
        items = group if isinstance(group, list) else list((group or {}).values())
        vals = []
        for item in items:
            if item and item.get('value') is not None and _s(item.get('name')):
                v = '' if _s(item.get('value')) == '0' else _s(item.get('value'))
                if not any(x['v'] == v for x in vals):
                    vals.append({'n': '全部' if v == '' else _s(item.get('name')), 'v': v})
        if key != 'sort' and not any(x['v'] == '' for x in vals):
            vals.insert(0, {'n': '全部', 'v': ''})
        if len(vals) > 1:
            return {'key': key, 'name': '',
                    'init': vals[0]['v'] if key == 'sort' else '', 'value': vals}
        return None

    def _web_list(self, tid, pg, filters=None, keyword=''):
        filters = filters or {}
        sort = _s(filters.get('sort'))
        if sort == 'd_hits':
            sort = 'd_score'
        data = self._web('/Search/GetConditionList', {
            'tid': tid, 'class': _s(filters.get('class')) or '0',
            'area': _s(filters.get('area')) or '0', 'year': _s(filters.get('year')) or '0',
            'sort': sort if sort in ('d_id', 'd_addtime', 'd_score') else 'd_id',
            'keywords': keyword, 'page': pg, 'pageSize': PAGE_SIZE})
        if not isinstance(data.get('list'), list):
            raise RuntimeError('瓜子网页列表数据无效')
        total = max(0, int(data.get('total') or 0))
        limit = int(data.get('pageSize') or PAGE_SIZE)
        return {'page': _page_no(data.get('page') or pg),
                'pagecount': (total + limit - 1) // limit if limit else 0,
                'limit': limit, 'total': total,
                'list': [self._to_vod(v) for v in data['list'] if v and v.get('vod_id')]}

    def _web_playlist(self, vod_id):
        data = self._web('/Resource/GetOnePlayList', {'vod_id': vod_id, 'page': 1, 'pageSize': 0})
        if not isinstance(data.get('urls'), list):
            raise RuntimeError('瓜子网页剧集数据无效')
        return [u for u in data['urls']
                if u and u.get('isApp') not in (True, 1, '1')
                and re.match(r'^[1-9][0-9]*$', _s(u.get('vurl_id')))
                and _valid_url(u.get('url'))]

    # ------------------------------------------------------------------
    # 首页 / 分类 / 搜索
    # ------------------------------------------------------------------
    @staticmethod
    def _static_home():
        # 静态分类, 不走网络: homeContent 秒回, 绝不抛错、绝不空站。
        # filters 只留排序口径, 详情筛选走现拉的 _filter_option 时再补。
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in STATIC_CLASSES]
        return {'class': classes, 'filters': {}}

    def homeContent(self, filter):
        # 静态秒回, 不走网络: 原版现拉 /Search/GetCondition, 失败就抛错,
        # 电视壳直接显示空站; 慢时 5 次重试能拖 48 秒, 壳等不到也丢弃。
        return self._static_home()

    def homeVideoContent(self):
        try:
            return self._web_list('1', 1)
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = _page_no(pg)
        tid = _s(tid)
        if not re.match(r'^[1-9][0-9]*$', tid) or tid == '75':
            return {'page': pg, 'pagecount': 0, 'limit': PAGE_SIZE, 'total': 0, 'list': []}
        ext = {}
        if isinstance(extend, dict):
            ext.update(extend)
        if isinstance(filter, dict):
            ext.update(filter)
        try:
            return self._web_list(tid, pg, ext)
        except Exception:
            return {'page': pg, 'pagecount': 0, 'limit': PAGE_SIZE, 'total': 0, 'list': []}

    def searchContent(self, key, quick, pg='1'):
        pg = _page_no(pg)
        if not _s(key):
            return {'page': pg, 'pagecount': 0, 'limit': PAGE_SIZE, 'total': 0, 'list': []}
        try:
            return self._web_list('0', pg, {}, _s(key))
        except Exception:
            return {'page': pg, 'pagecount': 0, 'limit': PAGE_SIZE, 'total': 0, 'list': []}

    def searchContentPage(self, key, quick, pg='1'):
        return self.searchContent(key, quick, pg)

    # ------------------------------------------------------------------
    # 详情
    # ------------------------------------------------------------------
    @staticmethod
    def _quality(res):
        r = _s(res).lower()
        if r == '8k':
            return 4320
        if r == '4k':
            return 2160
        try:
            return int(r)
        except Exception:
            return {'超清': 1080, '高清': 720, '标清': 480}.get(r, 0)

    @staticmethod
    def _parse_app_param(param, vod_id, vurl_id):
        q = urllib.parse.parse_qs(_s(param))
        get = lambda k: (q.get(k) or [''])[0]
        if (get('vod_d_id') or get('vod_id')) != vod_id or get('vurl_id') != vurl_id:
            return None
        dt, res = get('domain_type'), get('resolution')
        if not re.match(r'^[0-9]+$', dt or '') or not re.match(r'^[a-z0-9]{1,8}$', res or '', re.I):
            return None
        if not Spider._quality(res):
            return None
        return {'vod_d_id': vod_id, 'vurl_id': vurl_id, 'domain_type': dt,
                'resolution': res, 'type': 'play'}

    @staticmethod
    def _esc(v):
        return _s(v).replace('$', '＄').replace('#', '＃')

    def _app_lines(self, vod_id, deadline=None):
        data = self._app('/Resource/Vod/showOne', {'d_id': vod_id}, deadline)
        if not isinstance(data.get('vurl_clouds'), list):
            raise RuntimeError('瓜子APP线路数据无效')
        clouds = []
        seen_cloud = set()
        for c in data['vurl_clouds']:
            cid = _s(c.get('id') if isinstance(c, dict) else '')
            if re.match(r'^[1-9][0-9]*$', cid) and cid not in seen_cloud:
                seen_cloud.add(cid)
                clouds.append(cid)
        def _one_cloud(cid):
            out = self._app('/Resource/Vurl/show', {'vod_d_id': vod_id, 'vurl_cloud_id': cid}, deadline)
            if not isinstance(out.get('list'), list):
                raise RuntimeError('瓜子APP剧集数据无效')
            seen, eps = set(), []
            for item in out['list']:
                ep_id = _s(item.get('id'))
                if (not re.match(r'^[1-9][0-9]*$', ep_id) or ep_id in seen
                        or item.get('pay_playable') in ('0', 0, False)):
                    continue
                cands = []
                for pp in (item.get('play') or {}).values():
                    parsed = self._parse_app_param(
                        (pp or {}).get('param'), vod_id, ep_id)
                    if parsed:
                        cands.append(parsed)
                if not cands:
                    continue
                cands.sort(key=lambda x: -self._quality(x['resolution']))
                seen.add(ep_id)
                play_id = 'gza:' + base64.urlsafe_b64encode(json.dumps(
                    {'vodId': vod_id, 'vurlId': ep_id, 'params': cands[0]},
                    ensure_ascii=False, separators=(',', ':')).encode('utf-8')).decode('ascii').rstrip('=')
                eps.append('%s$%s' % (self._esc(item.get('title') or len(eps) + 1), play_id))
            return {'name': '瓜子APP', 'urls': '#'.join(eps)} if eps else None

        # 云并行取, 单个云慢不拖死整站
        lines, last_err = [], None
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {pool.submit(_one_cloud, cid): cid for cid in clouds}
            for fut in concurrent.futures.as_completed(futs):
                try:
                    one = fut.result()
                    if one:
                        lines.append(one)
                except Exception as e:  # noqa: BLE001
                    last_err = e
        if not lines and last_err is not None:
            raise last_err
        return lines

    def detailContent(self, ids):
        out = []
        for raw in ids:
            vod_id = _s(raw).split('/')[0]
            if not re.match(r'^[1-9][0-9]*$', vod_id):
                continue
            try:
                info = self._web('/Resource/GetVodInfo', {'vod_id': vod_id})['vodInfo']
            except Exception:
                continue
            if not info or not info.get('vod_id'):
                continue
            # 网页线与 APP 线并行拉, 但 APP 线前台最多等 _DETAIL_APP_TIMEOUT 秒。
            # 之前被撤掉的 8 秒版问题: 沙箱实测 APP 线暖启动 6.6 秒、冷启动
            # 8.6 秒, 8 秒护栏在电视上必然砍掉 APP 线, 全部没线; 而原版无
            # 超时等, APP 鉴权链在电视上慢/被卡就一直等, 详情页永远打不开。
            # 现在: 前台等 10 秒(AES 查表提速后暖启动约 5 秒、冷启动约
            # 8 秒, 10 秒刚好盖住); 10 秒还没回来就先回网页线出页, APP 线
            # 交给后台线程继续取(最多再等到 25 秒 deadline), 取到了按片
            # 缓存, 用户重进同一部直接命中缓存出 APP 线。
            # 注意不用 with 语句管 APP 线: with 退出时会等全部 future 跑完。
            t0 = time.monotonic()
            app_deadline = t0 + _DETAIL_APP_TIMEOUT
            bg_deadline = t0 + 25
            app_lines = _cached_app_lines(vod_id)
            f_app = None
            if app_lines is None:
                app_lines = []
                try:
                    f_app = _bg_pool().submit(self._app_lines, vod_id, bg_deadline)
                except Exception:
                    f_app = None
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            try:
                f_web = pool.submit(self._web_playlist, vod_id)
                web_eps, web_err = [], None
                try:
                    web_left = _DETAIL_WEB_TIMEOUT - (time.monotonic() - t0)
                    web_eps = f_web.result(timeout=max(0.1, web_left))
                except Exception as e:  # noqa: BLE001
                    web_err = e
                if f_app is not None:
                    try:
                        app_left = _DETAIL_APP_TIMEOUT - (time.monotonic() - t0)
                        got = f_app.result(timeout=max(0.1, app_left))
                        if got:
                            app_lines = got
                            _store_app_lines(vod_id, got)
                    except Exception:
                        # 前台等不到: 后台继续取, 取到了进缓存, 这次先回网页线。
                        def _cache_when_done(fut, _vid=vod_id):
                            try:
                                got = fut.result()
                                if got:
                                    _store_app_lines(_vid, got)
                            except Exception:
                                pass

                        try:
                            f_app.add_done_callback(_cache_when_done)
                        except Exception:
                            pass
            finally:
                try:
                    pool.shutdown(wait=False, cancel_futures=True)
                except TypeError:
                    # 老 Python 没有 cancel_futures 参数
                    pool.shutdown(wait=False)
            if web_err is not None and not app_lines:
                # 两条线都挂: 跳过这一部, 回空表不抛错、不挂死。
                continue
            lines = list(app_lines)
            seen, eps = set(), []
            for u in web_eps:
                vurl_id = _s(u.get('vurl_id'))
                if vurl_id in seen:
                    continue
                seen.add(vurl_id)
                play_id = 'gz:' + base64.urlsafe_b64encode(json.dumps(
                    {'vodId': vod_id, 'vurlId': vurl_id},
                    ensure_ascii=False, separators=(',', ':')).encode('utf-8')).decode('ascii').rstrip('=')
                eps.append('%s$%s' % (self._esc(u.get('name') or u.get('title') or len(eps) + 1), play_id))
            if eps:
                lines.append({'name': '瓜子网页', 'urls': '#'.join(eps)})
            out.append({
                'vod_id': _s(raw), 'vod_name': _s(info.get('vod_name')),
                'vod_pic': _s(info.get('vod_pic')),
                'vod_remarks': self._remarks(info),
                'vod_year': _s(info.get('vod_year'))[:4],
                'vod_area': _s(info.get('vod_area')),
                'vod_actor': _s(info.get('vod_actor')),
                'vod_director': _s(info.get('vod_director') or info.get('vod_directed')),
                'vod_content': _s(info.get('vod_use_content') or info.get('vod_content')),
                'vod_play_from': '$$$'.join(l['name'] for l in lines),
                'vod_play_url': '$$$'.join(l['urls'] for l in lines),
            })
        return {'list': out}

    # ------------------------------------------------------------------
    # 播放
    # ------------------------------------------------------------------
    def playerContent(self, flag, id, vipFlags):
        raw = _s(id)
        if raw.startswith('gza:'):
            try:
                obj = json.loads(base64.urlsafe_b64decode(
                    raw[4:] + '=' * (-len(raw[4:]) % 4)).decode('utf-8'))
                params = self._parse_app_param(
                    urllib.parse.urlencode(obj.get('params') or {}),
                    _s(obj.get('vodId')), _s(obj.get('vurlId')))
            except Exception:
                params = None
            if not params:
                return {'parse': 0, 'playUrl': '', 'url': '', 'header': PLAY_HEADERS_APP}
            try:
                out = self._app('/Resource/VurlDetail/showOne', params,
                                deadline=time.monotonic() + 15)
                if out.get('vurl_id') is not None and _s(out.get('vurl_id')) != params['vurl_id']:
                    raise RuntimeError('瓜子APP返回了其他剧集')
                url = _valid_url(out.get('url') or out.get('play_url') or out.get('m3u8_url'))
            except Exception:
                url = ''
            return {'parse': 0, 'playUrl': '', 'url': url, 'header': PLAY_HEADERS_APP}
        direct = _valid_url(raw)
        if direct:
            return {'parse': 0, 'playUrl': '', 'url': direct, 'header': PLAY_HEADERS_WEB}
        try:
            if raw.startswith('gz:'):
                obj = json.loads(base64.urlsafe_b64decode(
                    raw[3:] + '=' * (-len(raw[3:]) % 4)).decode('utf-8'))
                vod_id, vurl_id = _s(obj.get('vodId')), _s(obj.get('vurlId'))
            else:
                q = urllib.parse.parse_qs(raw.split('||')[0])
                vod_id = (q.get('vod_d_id') or q.get('vod_id') or [''])[0]
                vurl_id = (q.get('vurl_id') or [''])[0]
        except Exception:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': PLAY_HEADERS_WEB}
        if not re.match(r'^[1-9][0-9]*$', vod_id) or not re.match(r'^[1-9][0-9]*$', vurl_id):
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': PLAY_HEADERS_WEB}
        try:
            cands = [u for u in self._web_playlist(vod_id) if _s(u.get('vurl_id')) == vurl_id]
            cands.sort(key=lambda u: -self._quality(u.get('resolution')))
            url = _valid_url(cands[0].get('url')) if cands else ''
        except Exception:
            url = ''
        return {'parse': 0, 'playUrl': '', 'url': url, 'header': PLAY_HEADERS_WEB}
