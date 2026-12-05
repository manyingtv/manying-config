# 咕噜 v1.1 · 2026-11-15（诊断改放简介）
# -*- coding: utf-8 -*-
"""
咕噜咕噜 —— 曼影视自研单站 py 源（纯标准库，零第三方依赖）

协议：App 私有协议（T3）——ECDH 握手信封 → HKDF 式会话密钥派生 →
AES-256-GCM 加密 protobuf 业务请求。加密原语（AES-CBC/GCM、P-256 ECDH、
protobuf 编解码）全部纯标准库手写，盒子任何 Python 环境可跑。
版本被服务器拉黑时有自愈：识别假数据标记 → 按候选版本逐个重握手试探。
分步诊断记在详情页「简介」的末尾，盒子上点开简介即可看卡在哪一步。
"""
import base64
import gzip
import hashlib
import hmac
import json
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from urllib.parse import quote

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object

# ==================== CONFIG ====================
API_URL = "http://103.45.132.22:19987/app/bn/v2"
USER_AGENT = "Dart/3.10 (dart:io)"
APP_VERSION = "2.3.10"  # 2026-11-15 实测：2.3.6 已被服务器拉黑，自愈探测到 2.3.10 放行，故设为默认；日后再被拉黑仍会自动找版本
BUILD_NUMBER = "23050"
APP_SIGNATURE = "32E0AB4FF93A29CE0E6F0BFB01F2F1B788E76262731F3F30F509CB822428ED58"
DEVICE_BUILD = "pangu-build-component-system-513739-s9vkd-rlxnj-p3rhm"
UA_WEB = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')
# 服务器拉黑当前版本时返回的假数据标记词表（命中即触发版本自愈）
VERSION_GUARD_MARKERS = (
    "最新版下载地址",
    "最新版本下载地址",
    "版本已经失效",
    "请下载最新版",
    "__v99_",
)
# 服务器未下发解析时的本地兜底解析表
FALLBACK_PARSERS = {
    28: {"name": "咕噜金牌", "url": "http://111.170.58.215:5499/api.php?id=", "mode": "json", "result_key": "url", "server": False},
}
# ================== CONFIG 结束 ==================

# ==================== 通用辅助（HTTP / JSON） ====================
def text(value):
    return '' if value is None else str(value).strip()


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



# ==================== 纯标准库加密原语（AES / GCM / P-256 ECDH） ====================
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


def _mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        t = a ^ b ^ d ^ e
        out[0 + 4 * c] = a ^ t ^ _xtime(a ^ b)
        out[1 + 4 * c] = b ^ t ^ _xtime(b ^ d)
        out[2 + 4 * c] = d ^ t ^ _xtime(d ^ e)
        out[3 + 4 * c] = e ^ t ^ _xtime(e ^ a)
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


def _enc_block(block, rk):
    nr = len(rk) - 1
    st = [s ^ k for s, k in zip(block, rk[0])]
    for r in range(1, nr):
        st = [_SBOX[b] for b in st]
        st = _shift_rows(st, True)
        st = _mix_columns(st)
        st = [s ^ k for s, k in zip(st, rk[r])]
    st = [_SBOX[b] for b in st]
    st = _shift_rows(st, True)
    return bytes([s ^ k for s, k in zip(st, rk[nr])])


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


def cbc_encrypt(key, iv, data, pad=True):
    rk = _expand_key(key)
    if pad:
        n = 16 - len(data) % 16
        data = data + bytes([n]) * n
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        prev = _enc_block(blk, rk)
        out += prev
    return bytes(out)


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


_GCM_R = 0xE1000000000000000000000000000000


def _ghash_mul(x, y):
    z = 0
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= y
        if y & 1:
            y = (y >> 1) ^ _GCM_R
        else:
            y >>= 1
    return z


def _ghash(h, aad, ciphertext):
    y = 0
    for i in range(0, len(aad), 16):
        blk = int.from_bytes(aad[i:i + 16].ljust(16, b'\x00'), 'big')
        y = _ghash_mul(y ^ blk, h)
    for i in range(0, len(ciphertext), 16):
        blk = int.from_bytes(ciphertext[i:i + 16].ljust(16, b'\x00'), 'big')
        y = _ghash_mul(y ^ blk, h)
    lens = (len(aad) * 8).to_bytes(8, 'big') + (len(ciphertext) * 8).to_bytes(8, 'big')
    return _ghash_mul(y ^ int.from_bytes(lens, 'big'), h)


def gcm_encrypt(key, nonce, data, aad=b''):
    rk = _expand_key(key)
    h = int.from_bytes(_enc_block(b'\x00' * 16, rk), 'big')
    j0 = nonce + b'\x00\x00\x00\x01'
    counter = int.from_bytes(j0, 'big')
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        ks = _enc_block(counter.to_bytes(16, 'big'), rk)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, ks))
    ciphertext = bytes(out)
    s = _ghash(h, aad, ciphertext)
    tag = (s ^ int.from_bytes(_enc_block(j0, rk), 'big')).to_bytes(16, 'big')[:16]
    return ciphertext, tag


def gcm_decrypt(key, nonce, data, tag=None, aad=b''):
    """tag 为 None 时按 data[-16:] 切分（部分客户端不校验 tag）。"""
    rk = _expand_key(key)
    if tag is None:
        tag = data[-16:]
        data = data[:-16]
    j0 = nonce + b'\x00\x00\x00\x01'
    counter = int.from_bytes(j0, 'big')
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        ks = _enc_block(counter.to_bytes(16, 'big'), rk)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, ks))
    return bytes(out)


# ============================================================================
# P-256（secp256r1）ECDH
# ============================================================================

_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_P256_A = _P256_P - 3
_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _p256_double(pt):
    if pt is None:
        return None
    x, y = pt
    if y == 0:
        return None
    lam = (3 * x * x + _P256_A) * pow(2 * y, _P256_P - 2, _P256_P) % _P256_P
    x3 = (lam * lam - 2 * x) % _P256_P
    y3 = (lam * (x - x3) - y) % _P256_P
    return (x3, y3)


def _p256_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % _P256_P == 0:
            return None
        return _p256_double(p1)
    lam = (y2 - y1) * pow((x2 - x1) % _P256_P, _P256_P - 2, _P256_P) % _P256_P
    x3 = (lam * lam - x1 - x2) % _P256_P
    y3 = (lam * (x1 - x3) - y1) % _P256_P
    return (x3, y3)


def _p256_mul(k, pt):
    res = None
    addend = pt
    while k:
        if k & 1:
            res = _p256_add(res, addend)
        addend = _p256_double(addend)
        k >>= 1
    return res


def ecdh_keypair():
    priv = int.from_bytes(secrets.token_bytes(32), 'big') % (_P256_N - 1) + 1
    pub = _p256_mul(priv, _P256_G)
    raw = b'\x04' + pub[0].to_bytes(32, 'big') + pub[1].to_bytes(32, 'big')
    return priv, raw


def ecdh_shared_x(priv, server_pub):
    raw = bytes(server_pub or b'')
    if len(raw) == 65 and raw[0] == 4:
        pt = (int.from_bytes(raw[1:33], 'big'), int.from_bytes(raw[33:65], 'big'))
    elif len(raw) == 64:
        pt = (int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big'))
    else:
        raise ValueError('bad server public key')
    shared = _p256_mul(priv, pt)
    if shared is None:
        raise ValueError('ecdh infinity')
    return shared[0].to_bytes(32, 'big')


# ============================================================================
# protobuf 裸编解码（T3 协议用）

# ==================== 咕噜协议（protobuf + 握手 + 业务接口） ====================
# 复用原有的纯标准库 protobuf 与加密函数
def _varint(value):
    if value < 0:
        raise ValueError("negative protobuf varint")
    output = bytearray()
    while value >= 0x80:
        output.append((value & 0x7F) | 0x80)
        value >>= 7
    output.append(value)
    return bytes(output)

def _field_bytes(number, value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return _varint((number << 3) | 2) + _varint(len(value)) + value

def _field_varint(number, value):
    return _varint(number << 3) + _varint(value)

def _read_varint(data, position):
    value = 0
    shift = 0
    while position < len(data) and shift < 70:
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, position
        shift += 7
    raise ValueError("invalid protobuf varint")

def _parse_fields(data):
    fields = []
    position = 0
    while position < len(data):
        key, position = _read_varint(data, position)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise ValueError("invalid protobuf field zero")
        if wire == 0:
            value, position = _read_varint(data, position)
        elif wire == 1:
            value = data[position:position + 8]
            position += 8
        elif wire == 2:
            size, position = _read_varint(data, position)
            value = data[position:position + size]
            position += size
        elif wire == 5:
            value = data[position:position + 4]
            position += 4
        else:
            raise ValueError(f"unsupported protobuf wire type {wire}")
        if position > len(data):
            raise ValueError("truncated protobuf field")
        fields.append((number, wire, value))
    return fields

def _field_values(data, number, wire=None):
    return [value for field_number, field_wire, value in _parse_fields(data) if field_number == number and (wire is None or field_wire == wire)]

def _field_value(data, number, default=None, wire=None):
    values = _field_values(data, number, wire)
    return values[-1] if values else default

def _text(value, default=""):
    if not isinstance(value, bytes):
        return value
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return default

def _packed_varints(data):
    values = []
    position = 0
    while position < len(data):
        value, position = _read_varint(data, position)
        values.append(value)
    return values

def _raw_deflate(data):
    compressor = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=-15, memLevel=8, strategy=zlib.Z_RLE)
    return compressor.compress(data) + compressor.flush()

def _derive_key(session_id, shared_x):
    prk = hmac.new(session_id.encode("ascii"), shared_x, hashlib.sha256).digest()
    return hmac.new(prk, b"v2-session\x01", hashlib.sha256).digest()

class _GuluProtocol(object):
    def __init__(self, app_version=None, timeout=15):
        self.timeout = timeout
        self.app_version = APP_VERSION if app_version is None else str(app_version)
        self.session_id = ""
        self.session_key = b""
        self.device_id = secrets.token_hex(8)
        self.request_id = 0
        self.players = {}
        self.parsers = {}
        self.last_detail_error = ""
        self.lock = threading.RLock()

    def _post(self, body, header_name, header_value, extra_headers=None):
        headers = {
            "user-agent": USER_AGENT,
            header_name: header_value,
            "content-type": "application/x-protobuf",
            "accept-encoding": "gzip",
            "content-length": str(len(body)),
            "host": "103.45.132.22:19987",
        }
        if extra_headers:
            headers.update(extra_headers)
        try:
            st, resp_body = http(API_URL, method='POST', headers=headers, data=body, timeout=self.timeout, retries=1)
            if not resp_body:
                raise RuntimeError("HTTP %s" % st)
            return resp_body
        except Exception as e:
            raise RuntimeError("request failed: %s" % e)

    def handshake(self):
        priv, pub = ecdh_keypair()
        caps = _field_varint(1, 1) + _field_varint(2, 0) + _field_varint(3, 1)
        request = _field_bytes(1, pub) + _field_bytes(2, b"1.0.0") + _field_bytes(3, caps)
        hk = secrets.token_hex(16)
        iv = secrets.token_bytes(16)
        encrypted = base64.b64encode(iv + cbc_encrypt(hk.encode('ascii'), iv, zlib.compress(request, 4)))
        content = self._post(encrypted, "x-handshake-key", hk)
        raw = base64.b64decode(content)
        plain = zlib.decompress(cbc_decrypt(hk.encode('ascii'), raw[:16], raw[16:], unpad=True))
        session_id = _field_value(plain, 1, wire=2)
        server_public = _field_value(plain, 2, wire=2)
        if not session_id or not server_public:
            raise RuntimeError("invalid handshake response")
        self.session_id = session_id.decode("ascii")
        shared_x = ecdh_shared_x(priv, server_public)
        self.session_key = _derive_key(self.session_id, shared_x)
        self.request_id = 0

    def _encrypt(self, data):
        nonce = secrets.token_bytes(12)
        ciphertext, tag = gcm_encrypt(self.session_key, nonce, _raw_deflate(data))
        return nonce + ciphertext + tag

    def _decrypt(self, data):
        if len(data) < 28:
            raise ValueError("invalid GCM payload")
        nonce, ciphertext, tag = data[:12], data[12:-16], data[-16:]
        compressed = gcm_decrypt(self.session_key, nonce, ciphertext, tag)
        return zlib.decompress(compressed, -15)

    def request(self, method, payload=b"", scope=3, extra_headers=None):
        with self.lock:
            if not self.session_id:
                self.handshake()
            self.request_id += 1
            request_id = self.request_id
            core = (_field_varint(1, request_id) + _field_varint(2, scope) + _field_varint(3, method) + _field_bytes(4, self.device_id) + _field_bytes(5, b"") + _field_bytes(6, payload) + _field_varint(7, int(time.time() * 1000)))
            body = _field_varint(1, request_id) + _field_bytes(2, self._encrypt(core))
            content = self._post(body, "x-session-id", self.session_id, extra_headers=extra_headers)
            encrypted = _field_value(content, 2, wire=2)
            if encrypted is None:
                error = _text(_field_value(content, 3, b"", wire=2))
                raise RuntimeError(error or "server rejected request")
            plain = self._decrypt(encrypted)
            status = _text(_field_value(plain, 3, b"", wire=2))
            if status and status not in ("ok", "success"):
                raise RuntimeError(status)
            return plain

    def boot(self):
        now_us = int(time.time() * 1_000_000)
        app = (_field_bytes(1, "咕噜咕噜") + _field_bytes(2, self.app_version) + _field_bytes(3, b"com.himrsc.viz") + _field_bytes(4, APP_SIGNATURE) + _field_bytes(5, BUILD_NUMBER) + _field_varint(6, now_us) + _field_varint(7, now_us))
        device = (_field_bytes(1, self.device_id) + _field_varint(2, 1) + _field_bytes(3, b"15") + _field_bytes(4, b"Redmi K50 Ultra") + _field_bytes(5, b"Redmi/diting/diting:15/AQ3A.240912.001/OS2.0.215.0.VOACNXM:user/release-keys") + _field_bytes(6, b"Redmi") + _field_bytes(7, b"qcom") + _field_varint(8, 0) + _field_bytes(9, b"unknown") + _field_bytes(10, DEVICE_BUILD) + _field_varint(11, 0) + _field_varint(12, 35))
        payload = (_field_bytes(1, b"v2") + _field_bytes(2, b"android") + _field_bytes(3, b"gulu") + _field_bytes(4, app) + _field_bytes(5, device))
        response = self.request(0, payload, scope=1)
        config = _field_value(response, 4, b"", wire=2)
        players = {}
        for item in _field_values(config, 4, wire=2):
            code = _text(_field_value(item, 3, b"", wire=2))
            if not code: continue
            parser_ids = []
            for packed in _field_values(item, 8, wire=2):
                parser_ids.extend(_packed_varints(packed))
            players[code] = {"id": _field_value(item, 1, 0, wire=0), "name": _text(_field_value(item, 4, b"", wire=2)), "parser_ids": parser_ids}
        parsers = {}
        for item in _field_values(config, 7, wire=2):
            parser_id = _field_value(item, 1, 0, wire=0)
            if parser_id:
                parsers[parser_id] = {"name": _text(_field_value(item, 2, b"", wire=2)), "url": _text(_field_value(item, 3, b"", wire=2)), "mode": _text(_field_value(item, 4, b"", wire=2)), "result_key": _text(_field_value(item, 10, b"url", wire=2)), "server": bool(_field_value(item, 20, 0, wire=0))}
        self.players = players
        self.parsers = parsers

    def search(self, keyword, page=1, limit=21, category_id=""):
        filters = _field_bytes(18, b"vod_hits_month") + _field_varint(19, 1)
        category_id = str(category_id or "").strip()
        if category_id:
            filters += _field_bytes(3, category_id) + _field_bytes(4, category_id)
        payload = _field_bytes(1, keyword) + _field_varint(2, int(page)) + _field_varint(3, int(limit)) + _field_bytes(5, filters)
        response = self.request(61, payload)
        data = _field_value(response, 4, b"", wire=2)
        videos = []
        for message in _field_values(data, 1, wire=2):
            classes = [_text(v) for v in _field_values(message, 17, wire=2)]
            videos.append({
                "vod_id": str(_field_value(message, 1, 0, wire=0)),
                "vod_name": _text(_field_value(message, 3, b"", wire=2)),
                "vod_pic": _text(_field_value(message, 6, b"", wire=2)),
                "vod_remarks": _text(_field_value(message, 11, b"", wire=2)),
                "vod_year": str(_field_value(message, 2, 0, wire=0)),
                "vod_content": _text(_field_value(message, 20, b"", wire=2)),
                "type_name": ",".join(classes),
                "vod_area": _text(_field_value(message, 16, b"", wire=2)),
                "vod_actor": ",".join(_text(v) for v in _field_values(message, 14, wire=2)),
                "vod_director": ",".join(_text(v) for v in _field_values(message, 15, wire=2)),
                "_type": _field_value(message, 4, 0, wire=0),
            })
        page_info = _field_value(data, 2, b"", wire=2)
        return {"videos": videos, "page": _field_value(page_info, 1, int(page), wire=0), "pagecount": _field_value(page_info, 3, 1, wire=0), "limit": _field_value(page_info, 2, int(limit), wire=0), "total": _field_value(page_info, 4, len(videos), wire=0)}

    def detail(self, vod_id):
        self.last_detail_error = ""
        payload = _field_varint(1, int(vod_id)) + _field_bytes(3, self.app_version) + _field_bytes(4, b"1") + _field_varint(5, 1)
        response = self.request(62, payload, extra_headers={"x-player-page-protection": "1"})
        data = _field_value(response, 4, b"", wire=2)
        name = _text(_field_value(data, 5, b"", wire=2))
        guard_text = " ".join([_text(_field_value(data, field, b"", wire=2)) for field in (5, 21)] + [_text(_field_value(source, 1, b"", wire=2)) for source in _field_values(data, 75, wire=2)]).lower()
        if any(marker.lower() in guard_text for marker in VERSION_GUARD_MARKERS):
            self.last_detail_error = "server_version_guard"
            return None
        if not name or _field_value(data, 1, 0, wire=0) == 0:
            self.last_detail_error = "invalid_detail"
            return None
        sources = []
        for source in _field_values(data, 75, wire=2):
            code = _text(_field_value(source, 1, b"", wire=2))
            if not code or any(m.lower() in code.lower() for m in VERSION_GUARD_MARKERS):
                continue
            config = self.players.get(code, {})
            episodes = []
            for episode in _field_values(source, 2, wire=2):
                episode_id = _text(_field_value(episode, 3, b"", wire=2))
                if not episode_id: continue
                episodes.append({"index": _field_value(episode, 1, len(episodes) + 1, wire=0), "id": episode_id, "name": _text(_field_value(episode, 4, b"", wire=2)) or f"第{len(episodes) + 1}集"})
            if episodes:
                sources.append({"code": code, "name": config.get("name", code), "parser_id": (config.get("parser_ids") or [0])[0], "episodes": episodes})
        return {"id": str(_field_value(data, 1, vod_id, wire=0)), "name": name, "pic": _text(_field_value(data, 13, b"", wire=2)), "remarks": _text(_field_value(data, 22, b"", wire=2)), "content": _text(_field_value(data, 21, b"", wire=2)), "classes": [_text(value) for value in _field_values(data, 12, wire=2)], "area": _text(_field_value(data, 28, b"", wire=2)), "year": _text(_field_value(data, 30, b"", wire=2)), "sources": sources}

    def play(self, parser_id, play_id):
        payload = _field_varint(1, int(parser_id)) + _field_bytes(2, play_id)
        response = self.request(69, payload)
        data = _field_value(response, 4, b"", wire=2)
        return _text(_field_value(data, 2, b"", wire=2))

# ================= 自检(分类版) =================
_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_run(sp):
    lines = []

    def add(t):
        lines.append(t)

    try:
        _s = socket.create_connection(("103.45.132.22", 19987), timeout=6)
        _s.close()
        add("✅ 后端连通: 103.45.132.22:19987 能连上")
    except Exception as e:
        add("❌ 后端连通: " + str(e)[:80])
    proto = _GuluProtocol()
    try:
        proto.handshake()
        add("✅ 握手: 版本 %s 会话已建立" % APP_VERSION)
        try:
            proto.boot()
            add("✅ boot配置: 线路 %d 个, 解析 %d 个" % (len(proto.players), len(proto.parsers)))
        except Exception as e:
            add("❌ boot配置: " + str(e)[:100])
        try:
            r = proto.search("", 1, 3)
            vids = r.get("videos", [])
            names = [v.get("vod_name", "") for v in vids[:3]]
            poisoned = any(m in (n or "") for n in names
                           for m in ("最新版下载地址", "版本已经失效", "请下载最新版"))
            if poisoned:
                add("⚠️ 首页数据: 疑似版本被拉黑, 返回的是假数据: " + " / ".join(names))
            else:
                add("✅ 首页数据: 返回 %d 条" % len(vids))
        except Exception as e:
            add("❌ 首页数据: " + str(e)[:100])
    except Exception as e:
        add("❌ 握手: " + str(e)[:120])
    try:
        res = sp._search("战狼", 1, 3)
        vids = res.get("videos", [])
        if vids:
            vid = str(vids[0].get("vod_id"))
            det = sp.detailContent([vid]).get("list", [])
            if det:
                fu = det[0].get("vod_play_url", "")
                first_ep = fu.split("#")[0]
                ep_id = first_ep.split("$", 1)[1] if "$" in first_ep else ""
                flag = (det[0].get("vod_play_from", "") or "").split("$$$")[0]
                pr = sp.playerContent(flag, ep_id, None)
                u = pr.get("url") or ""
                if u:
                    add("✅ 播放: 《%s》第一线取到地址" % vids[0].get("vod_name", ""))
                else:
                    add("❌ 播放: 《%s》第一线没取到: %s" % (vids[0].get("vod_name", ""), str(pr.get("msg", ""))[:60]))
            else:
                add("❌ 详情: 打开失败 " + str(getattr(sp, "last_error", ""))[:80])
        else:
            add("❌ 搜索: 无结果 " + str(getattr(sp, "last_error", ""))[:80])
    except Exception as e:
        add("❌ 详情/播放: " + str(e)[:100])
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    threading.Thread(target=_jc_run, args=(sp,), daemon=True).start()


class Spider(_BaseSpider):
    def __init__(self):
        self._reset()

    def _reset(self):
        self.diag = []
        self.ext = ""
        self.name = "咕噜咕噜"
        self.app_version = APP_VERSION
        self.forced_version = ""
        self.version_name = APP_VERSION
        self.build_number = BUILD_NUMBER
        self.ua = USER_AGENT
        self.play_order = ["咕噜4K","新咕噜4K","菲乐4K","鲸宝4K","极速蓝光","VIP4K","VIP蓝光","神话","臻影4K","臻影","精品2K","鲸宝2K","短剧2K","菲乐2K","iyf4k","天堂","☆讯飞☆","☆奇趣☆","☆果汁☆","☆酷萌☆","☆哔哩☆","☆哔狸☆","咖啡","量子","非凡","暴风","蚂蚁","小熊","海外","花旗","letv"]
        self.categories = [{"id": "1", "name": "电影"},{"id": "2", "name": "电视剧"},{"id": "3", "name": "综艺"},{"id": "4", "name": "动漫"},{"id": "5", "name": "短剧"},{"id": "60", "name": "直播"}]
        self.player_config = {}
        self.parser_apis = dict(FALLBACK_PARSERS)
        self.protocol = _GuluProtocol(app_version=self.app_version)
        self.last_error = ""
        self._fallback_players()
        self.protocol.players = dict(self.player_config)
        self.protocol.parsers = dict(self.parser_apis)

    def _diag_log(self, step, ok, note=""):
        try:
            entry = "%s %s%s" % (step, "成功" if ok else "失败", ("：" + str(note)) if note else "")
            self.diag.append(entry)
            self.diag = self.diag[-12:]
        except Exception:
            pass

    def _diag_vod(self, vod_id="0"):
        lines = list(getattr(self, "diag", [])) or ["暂无诊断记录"]
        if getattr(self, "last_error", ""):
            lines.append("最近错误：" + str(self.last_error))
        episodes = "#".join("%s$diag%d" % (t, i) for i, t in enumerate(lines))
        return {"list": [{"vod_id": str(vod_id), "vod_name": "咕噜诊断（点开看卡在哪一步）", "vod_pic": "", "vod_remarks": "诊断", "vod_content": " / ".join(lines), "vod_play_from": "诊断", "vod_play_url": episodes}]}

    def _parse_extend(self, extend):
        text = str(extend or "").strip()
        if not text: return {}
        try:
            obj = json.loads(text)
            if isinstance(obj, dict): return {str(k).strip(): str(v).strip() for k, v in obj.items()}
        except Exception: pass
        out = {}
        for part in re.split(r"[&,\n]", text):
            if "=" in part:
                key, value = part.split("=", 1)
                out[key.strip()] = value.strip()
        return out

    def _apply_extend(self, extend):
        self.ext = str(extend or "")
        conf = self._parse_extend(self.ext)
        ver = conf.get("ver", conf.get("version", conf.get("appVersion")))
        if ver is not None:
            self.forced_version = str(ver)
            self.app_version = self.forced_version
            self.version_name = self.forced_version or APP_VERSION
        elif getattr(self, "forced_version", ""):
            self.app_version = self.forced_version
            self.version_name = self.forced_version
        protocol = getattr(self, "protocol", None)
        if protocol is not None: protocol.app_version = self.app_version

    def init(self, extend=""):
        self._apply_extend(getattr(self, "ext", "") or extend or "")
        if not hasattr(self, "protocol") or self.protocol is None:
            self._reset()
            self._apply_extend(self.ext)
        try:
            self.protocol.app_version = self.app_version
            self.protocol.handshake()
            self._diag_log("握手", True, "会话已建立")
            self.protocol.boot()
            self._merge_config()
            self._diag_log("boot上报", True, "线路%d个/解析%d个" % (len(self.protocol.players), len(self.protocol.parsers)))
            self.last_error = ""
        except Exception as error:
            self.last_error = "init:%s:%s" % (type(error).__name__, error)
            self._diag_log("初始化", False, self.last_error)
        try: self._ensure_version()
        except Exception: pass
        try: _jc_start(self)
        except Exception: pass

    def _merge_config(self):
        players = dict(getattr(self, "player_config", {}) or {})
        players.update(self.protocol.players or {})
        self.player_config = players
        self.protocol.players = dict(players)
        parsers = dict(FALLBACK_PARSERS)
        parsers.update(getattr(self, "parser_apis", {}) or {})
        parsers.update(self.protocol.parsers or {})
        self.parser_apis = parsers
        self.protocol.parsers = dict(parsers)

    def _reset_session(self):
        self.protocol.session_id = ""
        self.protocol.session_key = b""
        self.protocol.request_id = 0

    @staticmethod
    def _is_poisoned(names):
        markers = ("最新版下载地址", "最新版本下载地址", "版本已经失效", "请下载最新版")
        return any(any(m in (name or "") for m in markers) for name in names)

    def _version_candidates(self):
        candidates = []
        def add(value):
            if value not in candidates: candidates.append(value)
        add(APP_VERSION)
        match = re.match(r"^(\d+)\.(\d+)\.(\d+)$", self.app_version or "")
        if match:
            major, minor, patch = (int(x) for x in match.groups())
            for step in range(1, 7): add("%d.%d.%d" % (major, minor, patch + step))
            for step in range(1, 3): add("%d.%d.0" % (major, minor + step))
        add("")
        return candidates

    def _ensure_version(self):
        try:
            probe = self.protocol.search("", 1, 3)
            names = [v.get("vod_name", "") for v in probe.get("videos", [])[:3]]
        except Exception: return
        if not names or not self._is_poisoned(names): return
        original = self.app_version
        for version in self._version_candidates():
            try:
                self._reset_session()
                self.protocol.app_version = version
                self.protocol.handshake()
                self.protocol.boot()
                result = self.protocol.search("", 1, 3)
                fresh = [v.get("vod_name", "") for v in result.get("videos", [])[:3]]
                if fresh and not self._is_poisoned(fresh):
                    self.app_version = version
                    self.version_name = version or APP_VERSION
                    self._merge_config()
                    self.last_error = ""
                    self._diag_log("版本自愈", True, "%s → %s" % (original, version or "空版本"))
                    return
            except Exception: continue
        self.protocol.app_version = original

    def _probe_detail_version(self, vod_id):
        original = self.protocol.app_version
        for version in self._version_candidates():
            try:
                self.protocol.app_version = version
                detail = self.protocol.detail(vod_id)
                if detail:
                    self.app_version = version
                    self.version_name = version or APP_VERSION
                    self.last_error = ""
                    try:
                        self._reset_session()
                        self.protocol.app_version = version
                        self.protocol.handshake()
                        self.protocol.boot()
                        self._merge_config()
                    except Exception: pass
                    return detail
            except Exception: continue
        self.protocol.app_version = original
        return None

    def _fallback_players(self):
        fallback = {
            "JD4K": ("鲸宝4K", 32), "CO4K": ("菲乐4K", 23), "rose": ("咖啡", 22), "NBY": ("蚂蚁", 25), "lzm3u8": ("量子", 33), "bfzym3u8": ("暴风", 34), "ffm3u8": ("非凡", 35), "dyttm3u8": ("天堂", 13), "jplink": ("精品2K", 28), "xfyun": ("咕噜4K", 27), "zydj": ("短剧2K", 29), "hqdj": ("花旗", 21), "bilibili": ("☆哔哩☆", 22), "qq": ("☆讯飞☆", 22), "qiyi": ("☆奇趣☆", 22), "mgtv": ("☆果汁☆", 22), "youku": ("☆酷萌☆", 22), "IMDB": ("臻影", 26), "qingshan": ("小熊", 26), "rrmj": ("海外", 21), "qsvip": ("神话", 26),
        }
        for code, (name, parser_id) in fallback.items():
            self.player_config.setdefault(code, {"name": name, "parser_ids": [parser_id]})

    def _search(self, keyword, page=1, limit=21, category_id=""):
        self.last_error = ""
        try:
            result = self.protocol.search(keyword, page, limit, category_id)
            names = [v.get("vod_name", "") for v in result.get("videos", [])[:3]]
            if names and self._is_poisoned(names):
                self._ensure_version()
                result = self.protocol.search(keyword, page, limit, category_id)
            self._diag_log("搜索/分类", True, "返回%d条" % len(result.get("videos", [])))
            return result
        except Exception as first_error:
            try:
                self._reset_session()
                result = self.protocol.search(keyword, page, limit, category_id)
                return result
            except Exception as second_error:
                self.last_error = "query: %s" % second_error
                self._diag_log("搜索/分类", False, second_error)
                return {"videos": [], "page": page, "pagecount": 1, "limit": limit, "total": 0, "error": self.last_error}

    def homeContent(self, filter=False):
        result = {"class": [{"type_id": "jc", "type_name": "🔧检测"}] + [{"type_id": item["id"], "type_name": item["name"]} for item in self.categories], "filters": {}}
        if getattr(self, "last_error", ""): result["msg"] = "初始化异常: " + self.last_error
        return result

    def homeVideoContent(self):
        result = self._search("", 1, 21)
        videos = result.get("videos", [])
        for item in videos: item.pop("_type", None)
        return {"list": videos[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        try: page = max(1, int(pg))
        except Exception: page = 1
        result = self._search("", page, 21, str(tid or "").strip())
        videos = result.get("videos", [])
        for item in videos: item.pop("_type", None)
        return {"page": int(result.get("page", page) or page), "pagecount": int(result.get("pagecount", 1) or 1), "limit": int(result.get("limit", 21) or 21), "total": int(result.get("total", len(videos)) or 0), "list": videos}

    def searchContent(self, key, quick, pg="1"):
        try: page = max(1, int(pg))
        except Exception: page = 1
        result = self._search(key, page, 21)
        for item in result["videos"]: item.pop("_type", None)
        return {"list": result["videos"], "page": page, "pagecount": result.get("pagecount", 1)}

    def _detail_id(self, ids):
        pending = [ids]
        while pending:
            value = pending.pop(0)
            if isinstance(value, (list, tuple, set)):
                pending[0:0] = list(value)
                continue
            if isinstance(value, dict):
                for key in ("vod_id", "vodId", "id", "key"):
                    if key in value:
                        pending.insert(0, value[key])
                        break
                continue
            if isinstance(value, bytes): value = value.decode("utf-8", "ignore")
            if value is None: continue
            text = str(value).strip()
            if not text: continue
            if text[:1] in ("[", "{"):
                try:
                    pending.insert(0, json.loads(text))
                    continue
                except Exception: pass
            if text.isdigit(): return text
            match = re.search(r"(?:^|[^0-9])(\d{1,12})(?:$|[^0-9])", text)
            if match: return match.group(1)
        return ""

    def detailContent(self, ids):
        _first = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_first).startswith("jc"):
            return {"list": [{"vod_id": str(_first), "vod_name": "咕噜检测", "vod_pic": "",
                              "vod_content": "\n".join(_jc_texts()),
                              "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        vod_id = self._detail_id(ids)
        if not vod_id: return {"list": [], "msg": "无效的视频ID"}
        try:
            if not hasattr(self, "protocol") or self.protocol is None: self.init("")
            try: detail = self.protocol.detail(vod_id)
            except Exception:
                self._reset_session()
                self.protocol.handshake()
                detail = self.protocol.detail(vod_id)
            if not detail and getattr(self.protocol, "last_detail_error", "") == "server_version_guard":
                detail = self._probe_detail_version(vod_id)
            if not detail:
                self._diag_log("详情", False, getattr(self.protocol, "last_detail_error", "") or "无数据")
                return self._diag_vod(vod_id)
            play_from, play_blocks = [], []
            for source in detail["sources"]:
                episodes = []
                for episode in source["episodes"]:
                    index = episode["index"] or len(episodes) + 1
                    encoded = "{}@{}@{}@{}".format(episode["id"], source["parser_id"], detail["name"], index)
                    episodes.append(f"{episode['name']}${encoded}")
                if episodes:
                    display_name = self._clean_display_name(source["name"])
                    play_from.append(display_name)
                    play_blocks.append("#".join(episodes))
            paired = list(zip(play_from, play_blocks))
            paired.sort(key=lambda item: self._play_order_key(item[0]))
            self._diag_log("详情", True, "线路%d个" % len(paired))
            diag_lines = list(getattr(self, "diag", []))
            content = detail["content"] or ""
            if diag_lines:
                content = (content + "\n\n【诊断】" + "；".join(diag_lines)).strip()
            vod = {
                "vod_id": detail["id"], "vod_name": detail["name"], "vod_pic": detail["pic"], "vod_remarks": detail["remarks"], "vod_year": detail["year"], "vod_content": content, "type_name": ",".join(detail["classes"]), "vod_area": detail["area"], "vod_actor": "", "vod_director": "", "vod_play_from": "$$$".join(item[0] for item in paired), "vod_play_url": "$$$".join(item[1] for item in paired),
            }
            return {"list": [vod]}
        except Exception as error:
            self._diag_log("详情", False, error)
            return self._diag_vod(vod_id)

    def _clean_display_name(self, name):
        if not isinstance(name, str) or not name: return name or ""
        clean = re.sub(r'[【\[\(（].*?[】\]）)]', '', name)
        clean = re.sub(r'\s*(?:HD|VIP|备用|推荐|极速|高清|标清|蓝光|超清|试看|抢先|预告|新版|旧版)\s*$', '', clean, flags=re.I)
        return re.sub(r'\s+', ' ', clean).strip()

    def _play_order_key(self, source_name):
        if not source_name: return 9999
        clean = self._clean_display_name(source_name)
        clean_lower = clean.lower()
        for i, name in enumerate(self.play_order):
            if clean_lower == name.lower(): return i
        for i, name in enumerate(self.play_order):
            name_lower = name.lower()
            if clean_lower.startswith(name_lower) or name_lower in clean_lower: return i
        upper = clean.upper()
        if '4K' in upper: return 1000
        if '2K' in upper: return 2000
        if '☆' in clean: return 3000
        return 4000

    def _is_playable_url(self, value, strict=True):
        if not isinstance(value, str): return False
        url = value.strip()
        if not re.match(r"^https?://", url, re.I): return False
        if not strict: return True
        return any(mark in url.lower() for mark in (".m3u8", ".mp4", ".mkv", ".flv", ".ts", "/m.php", "?data="))

    def _extract_play_url(self, value, preferred_key="url"):
        if isinstance(value, str):
            value = value.strip()
            return value if self._is_playable_url(value, strict=False) else ""
        if isinstance(value, dict):
            keys = [preferred_key, "url", "play_url", "playUrl", "m3u8", "data"]
            for key in dict.fromkeys(keys):
                if key in value:
                    found = self._extract_play_url(value[key], preferred_key)
                    if found: return found
            for item in value.values():
                found = self._extract_play_url(item, preferred_key)
                if found: return found
        elif isinstance(value, (list, tuple)):
            for item in value:
                found = self._extract_play_url(item, preferred_key)
                if found: return found
        return ""

    def _external_play(self, parser_id, play_id):
        parser = self.protocol.parsers.get(parser_id, {})
        api_url = str(parser.get("url") or "").strip()
        if not api_url: return ""
        encoded = quote(str(play_id), safe="")
        target = api_url.replace("{url}", encoded) if "{url}" in api_url else api_url + encoded
        try:
            st, body = http_text(target, headers={"User-Agent": USER_AGENT}, timeout=15, retries=1)
            payload = loads(body)
        except Exception: payload = {}
        return self._extract_play_url(payload, parser.get("result_key") or "url")

    def playerContent(self, flag, id, vipFlags):
        play_id = str(id or "")
        if play_id.startswith("jc"):
            return {"parse": 0, "url": "", "header": json.dumps({"User-Agent": USER_AGENT}), "msg": "这是检测结果，不是播放地址"}
        if play_id.startswith("diag"):
            return {"parse": 0, "url": "", "header": json.dumps({"User-Agent": USER_AGENT}), "msg": "这是诊断记录，不是播放地址"}
        parts = play_id.split("@", 3)
        raw_id = parts[0] if len(parts) > 1 else play_id
        parser_id, vod_name, episode_index = 0, "", "1"
        if len(parts) == 4 and parts[1].strip().isdigit():
            parser_id, vod_name, episode_index = int(parts[1]), parts[2], parts[3]
        else:
            right = play_id.rsplit("@", 3)
            if len(right) == 4 and right[1].strip().isdigit():
                raw_id = right[0]
                parser_id, vod_name, episode_index = int(right[1]), right[2], right[3]
        url = raw_id if self._is_playable_url(raw_id) else ""
        if not url and parser_id:
            parser = self.protocol.parsers.get(parser_id, {})
            if parser and not parser.get("server", True):
                try: url = self._external_play(parser_id, raw_id)
                except Exception: url = ""
            if not url:
                try: url = self.protocol.play(parser_id, raw_id)
                except Exception:
                    try:
                        self.protocol.session_id = ""
                        self.protocol.session_key = b""
                        self.protocol.request_id = 0
                        self.protocol.handshake()
                        url = self.protocol.play(parser_id, raw_id)
                    except Exception: url = ""
        if not url:
            self._diag_log("播放", False, "parser=%s id=%s" % (parser_id, raw_id))
            return {"parse": 0, "url": "", "header": json.dumps({"User-Agent": USER_AGENT}), "msg": "解析失败，请尝试更换播放源"}
        self._diag_log("播放", True, "parser=%s" % parser_id)
        danmaku = "http://127.0.0.1:9978/proxy?do=appdanmu&vodName=" + quote(vod_name, safe="") + "&vodIndex=" + quote(str(episode_index), safe="") + "&vodUrl="
        return {"parse": 0, "url": url, "header": json.dumps({"User-Agent": USER_AGENT}), "danmaku": danmaku}

    def getName(self): return "咕噜咕噜"
    def isVideoFormat(self, url): return self._is_playable_url(url)
    def manualVideoCheck(self): return False
    def destroy(self): pass



