# -*- coding: utf-8 -*-
"""
@header({
  "title": "橘汁",
  "lang": "hipy",
  "version": "1.0",
  "author": "Muse",
  "desc": "橘汁独立源（第 20 节纠正版）：同步模型；分类/推荐改走 tag/list 解密链 + proto 分类，getCategory 旧路由已弃。"
})
橘汁.py —— 纯标准库，hipy 方言（dict 返回）。同步模型（零线程，NOTES 第 12 节验证）：
协议核（身份常量/协议构造/解析函数）与正式版逐字一致，差异只在时序与线程模型
（零线程同步直调，详见文件尾 Spider 注释与 NOTES 第 12 节）。
身份来源（2026-11-26 从官方 APK juzhi_v3.0.8.0.apk 静态提取，逐项注明）：
- 包名 com.asjdhjhd.mgd.p3：APK AndroidManifest 包名；与 APK 内嵌加密配置 M_P_N 的解密值一致
  （注意：不是旧包名 cc.vod.film，本版已换马甲包）。
- 版本 3.0.8.0（versionCode 3080）：APK AndroidManifest；f 拼接串里用 versionCode 整数 3080，
  与 versionName 去点后的 '3080' 恰好相同。
- 证书指纹 MD5/SHA1：APK 签名证书 META-INF/CERT.RSA（CN=waibuzuanyong，v1+v2 签名）DER 字节的
  MD5/SHA1，大写十六进制——与 app 运行时 SignatureUtils 从自身证书现算的格式一致。
- host http://juziappcc.hzhcbkj.cn：APK 内嵌加密配置 OSS_URLS 解密出的 5 个 az.txt 地址
  （gexuanyi.top 系官方域名配置通道）2026-11-26 实拉 4 个一致返回 {"domain": 该 host, "enabled": true}。
  本文件只写死当前值，运行时不拉 az.txt；host 变更时可用 ext 覆盖（见 Spider.init）。
- RSA 公钥 / h[0] / h[1]：APK 内嵌加密配置 HIJLKMO / 密钥碎片拼接 / SAFE_SECRET_KEY 的解密值，
  与旧 jar 硬编码值逐字一致（协议未换代）。
"""
import base64
import hashlib
import json
import random
import socket
import string as _string
import time
import http.client
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid as _uuid

# ============================ AES（纯 Python，支持 128/192/256） ============================
_SBOX = []
_INV_SBOX = [0] * 256
_s = list(range(256))
# 生成 S 盒（与 dsx_py.py 同法：用 GF 逆元+仿射变换表直接写死太长，这里用标准表生成）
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
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
]
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36, 0x6c, 0xd8, 0xab, 0x4d, 0x9a)


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x11b) & 0xff if a & 0x80 else (a << 1) & 0xff
        b >>= 1
    return r


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        temp = list(w[i - 1])
        if i % nk == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - nk][j] ^ temp[j] for j in range(4)])
    flat = []
    for word in w:
        flat += word
    return flat, nr


def _aes_encrypt_block(rk, nr, block):
    s = [block[i] ^ rk[i] for i in range(16)]
    for rnd in range(1, nr):
        s = [_SBOX[b] for b in s]
        s = [s[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
        ns = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
            ns[4 * c] = _gmul(a0, 2) ^ _gmul(a1, 3) ^ a2 ^ a3
            ns[4 * c + 1] = a0 ^ _gmul(a1, 2) ^ _gmul(a2, 3) ^ a3
            ns[4 * c + 2] = a0 ^ a1 ^ _gmul(a2, 2) ^ _gmul(a3, 3)
            ns[4 * c + 3] = _gmul(a0, 3) ^ a1 ^ a2 ^ _gmul(a3, 2)
        s = [ns[i] ^ rk[16 * rnd + i] for i in range(16)]
    s = [_SBOX[b] for b in s]
    s = [s[(i % 4) + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
    return bytes(s[i] ^ rk[16 * nr + i] for i in range(16))


def _aes_decrypt_block(rk, nr, block):
    s = [block[i] ^ rk[16 * nr + i] for i in range(16)]
    for rnd in range(nr - 1, 0, -1):
        s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
        s = [_INV_SBOX[b] for b in s]
        s = [s[i] ^ rk[16 * rnd + i] for i in range(16)]
        ns = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c], s[4 * c + 1], s[4 * c + 2], s[4 * c + 3]
            ns[4 * c] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            ns[4 * c + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            ns[4 * c + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            ns[4 * c + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
        s = ns
    s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
    s = [_INV_SBOX[b] for b in s]
    return bytes(s[i] ^ rk[i] for i in range(16))


def _pkcs7_pad(data):
    pad = 16 - (len(data) % 16)
    return data + bytes([pad]) * pad


def _pkcs7_unpad(data):
    if not data:
        return data
    pad = data[-1]
    if 1 <= pad <= 16 and data[-pad:] == bytes([pad]) * pad:
        return data[:-pad]
    return data


def aes_ecb_encrypt(key, data):
    rk, nr = _expand_key(key)
    data = _pkcs7_pad(data)
    return b''.join(_aes_encrypt_block(rk, nr, data[i:i + 16]) for i in range(0, len(data), 16))


def aes_ecb_decrypt(key, data):
    rk, nr = _expand_key(key)
    out = b''.join(_aes_decrypt_block(rk, nr, data[i:i + 16]) for i in range(0, len(data), 16))
    return _pkcs7_unpad(out)


def aes_cbc_encrypt(key, iv, data):
    rk, nr = _expand_key(key)
    data = _pkcs7_pad(data)
    out = bytearray()
    prev = iv
    for off in range(0, len(data), 16):
        blk = bytes(data[off + i] ^ prev[i] for i in range(16))
        enc = _aes_encrypt_block(rk, nr, blk)
        out += enc
        prev = enc
    return bytes(out)


def aes_cbc_decrypt(key, iv, data):
    rk, nr = _expand_key(key)
    out = bytearray()
    prev = iv
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        dec = _aes_decrypt_block(rk, nr, blk)
        out += bytes(dec[i] ^ prev[i] for i in range(16))
        prev = blk
    return _pkcs7_unpad(bytes(out))


# ============================ RSA（SPKI 公钥 + PKCS#1 v1.5 加密） ============================

def _der_len(buf, pos):
    b = buf[pos]
    pos += 1
    if b < 0x80:
        return b, pos
    n = b & 0x7f
    v = 0
    for _ in range(n):
        v = (v << 8) | buf[pos]
        pos += 1
    return v, pos


def _der_tlv(buf, pos):
    tag = buf[pos]
    pos += 1
    ln, pos = _der_len(buf, pos)
    return tag, buf[pos:pos + ln], pos + ln


def rsa_parse_spki(b64_text):
    der = base64.b64decode(''.join(str(b64_text).split()))
    tag, content, _ = _der_tlv(der, 0)
    if tag != 0x30:
        raise ValueError('bad spki')
    _t, _alg, p = _der_tlv(content, 0)
    _t2, bits, _p2 = _der_tlv(content, p)
    if bits and bits[0] == 0:
        bits = bits[1:]
    itag, icontent, _ = _der_tlv(bits, 0)
    if itag != 0x30:
        raise ValueError('bad rsapubkey')
    ints = []
    pos = 0
    while pos < len(icontent):
        t, v, pos = _der_tlv(icontent, pos)
        if t == 0x02:
            ints.append(int.from_bytes(v, 'big'))
    return ints[0], ints[1]


def rsa_encrypt_b64(text, spki_b64):
    n, e = rsa_parse_spki(spki_b64)
    k = (n.bit_length() + 7) // 8
    data = text.encode('utf-8') if isinstance(text, str) else text
    if len(data) > k - 11:
        raise ValueError('rsa message too long')
    ps = bytearray()
    while len(ps) < k - len(data) - 3:
        b = random.randint(1, 255)
        ps.append(b)
    em = b'\x00\x02' + bytes(ps) + b'\x00' + data
    c = pow(int.from_bytes(em, 'big'), e, n)
    return base64.b64encode(c.to_bytes(k, 'big')).decode()


# ============================ protobuf（最小编解码） ============================

def _varint(v):
    out = bytearray()
    v &= (1 << 64) - 1
    while True:
        b = v & 0x7f
        v >>= 7
        if v:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def pb_field_str(num, s):
    data = s.encode('utf-8') if isinstance(s, str) else s
    return _varint((num << 3) | 2) + _varint(len(data)) + data


def pb_field_varint(num, v):
    return _varint((num << 3) | 0) + _varint(v)


def pb_decode(buf):
    """返回 {field_no: [values]}，bytes 字段给 bytes，varint 给 int，fixed 给 bytes。"""
    res = {}
    pos = 0
    while pos < len(buf):
        key, pos = _read_varint(buf, pos)
        field = key >> 3
        wire = key & 7
        if wire == 0:
            val, pos = _read_varint(buf, pos)
        elif wire == 2:
            ln, pos = _read_varint(buf, pos)
            val = buf[pos:pos + ln]
            pos += ln
        elif wire == 1:
            val = buf[pos:pos + 8]
            pos += 8
        elif wire == 5:
            val = buf[pos:pos + 4]
            pos += 4
        else:
            break
        res.setdefault(field, []).append(val)
    return res


def _read_varint(buf, pos):
    shift = 0
    val = 0
    while True:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7f) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7


def pb_str(fields, num, default=''):
    vals = fields.get(num)
    if not vals:
        return default
    v = vals[0]
    if isinstance(v, bytes):
        return v.decode('utf-8', 'replace')
    return str(v)


def pb_int(fields, num, default=0):
    vals = fields.get(num)
    if not vals:
        return default
    v = vals[0]
    return v if isinstance(v, int) else default


def pb_float(fields, num, default=0.0):
    import struct
    vals = fields.get(num)
    if not vals:
        return default
    v = vals[0]
    if isinstance(v, bytes) and len(v) == 4:
        return struct.unpack('<f', v)[0]
    return default


# ============================ 诊断用 HTTP 捕获（测试版降级短卡取数） ============================

def _err_text(e):
    """把异常压成一行短文本：类名 + 关键信息（给截图看）。"""
    if isinstance(e, urllib.error.URLError):
        r = getattr(e, 'reason', None)
        if isinstance(r, socket.gaierror):
            return 'URLError DNS解析失败 %s' % str(r)[:40]
        if isinstance(r, (socket.timeout, TimeoutError)):
            return 'URLError 超时 %s' % str(r)[:30]
        return 'URLError %s' % str(r if r is not None else e)[:48]
    return ('%s %s' % (type(e).__name__, str(e)))[:64]


# ============================ 长连接 HTTP（keep-alive） ============================
# 2026-11-28 电视对比：嗷呜版（jar/OkHttp 长连接）加载快，我们 urllib
# 每请求新建连接慢——这个 host 在 EdgeOne 后面，每步都重付 DNS+建连
# 成本。改成长连接复用：按通道各保一条连接（proto=业务、hs=握手、
# bg=后台大拉取），通道内串行、坏连接自动换新重试一次。
_KA_CONNS = {}
_KA_LOCKS = {'proto': threading.Lock(), 'hs': threading.Lock(),
             'bg': threading.Lock()}


def _ka_request(url, data, headers, timeout, lane):
    parts = urllib.parse.urlparse(url)
    host = parts.netloc
    path = parts.path or '/'
    if parts.query:
        path += '?' + parts.query
    method = 'POST' if data is not None else 'GET'
    hdrs = dict(headers or {})
    hdrs['Connection'] = 'keep-alive'
    key = (lane, host)
    lock = _KA_LOCKS.get(lane) or _KA_LOCKS['bg']
    last_exc = None
    for _attempt in (0, 1):
        with lock:
            conn = _KA_CONNS.get(key)
            if conn is None:
                conn = http.client.HTTPConnection(host, timeout=timeout)
                _KA_CONNS[key] = conn
            try:
                conn.timeout = timeout
                if conn.sock is not None:
                    conn.sock.settimeout(timeout)
                conn.request(method, path, body=data, headers=hdrs)
                resp = conn.getresponse()
                body = resp.read()
                status = resp.status
                if resp.will_close:
                    _KA_CONNS.pop(key, None)
                    try:
                        conn.close()
                    except Exception:
                        pass
                return status, body
            except Exception as e:
                last_exc = e
                _KA_CONNS.pop(key, None)
                try:
                    conn.close()
                except Exception:
                    pass
    raise last_exc


def _fetch_diag(url, data=None, headers=None, timeout=8, lane='bg'):
    """不抛错的 HTTP（长连接）：返回 {status, body, elapsed, err}。"""
    out = {'status': None, 'body': b'', 'elapsed': 0.0, 'err': '',
           'err_full': ''}
    t0 = time.time()
    try:
        status, body = _ka_request(url, data, headers, timeout, lane)
        out['status'] = status
        out['body'] = body
    except Exception as e:
        out['err'] = _err_text(e)
        out['err_full'] = repr(e)[:500]
    out['elapsed'] = time.time() - t0
    return out



# ============================ 协议客户端 ============================

# ===== 官方身份（写死，来源见文件头）=====
APP_PKG = 'com.asjdhjhd.mgd.p3'                       # APK 包名 / 内嵌配置 M_P_N 解密值
APP_VERSION = '3.0.8.0'                               # APK versionName（versionCode 3080）
CERT_MD5 = '3A4A23871C21D1F00D75C58AB5F688F8'         # APK 签名证书 MD5（大写 hex）
CERT_SHA1 = '8F2E5859B53F5F488F7021A07B7EFA62EB8FEDBD'  # APK 签名证书 SHA1（大写 hex）
DEFAULT_HOST = 'http://juziappcc.hzhcbkj.cn'         # 官方 az.txt 2026-11-26 返回的现行 domain
BUILTIN_CFG = {
    'host': DEFAULT_HOST,
    'pkg': APP_PKG,
    'version': APP_VERSION,
    'md5': CERT_MD5,
    'sha1': CERT_SHA1,
}
HARDCODED_PUB = ('MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+'
                 '3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpWQ5uOy9PR0QTr'
                 'sioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB')
AES_B = b'ed5fdsgucxumegqa'
H_DEFAULT = ['11GK2we32144LO&hilUITB)FMd1khdaF', 'OC1A06E197EF10CF3F6058CA7A803B5E']
_CHARSET = '1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
_B64_CHARS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
                 '0123456789+/=\r\n')
UA = 'okhttp/3.12.1'


def rand_str(n):
    """复刻 jar 的 g(n)：n-1 位随机字符 + 末尾 '='"""
    return ''.join(random.choice(_CHARSET) for _ in range(n - 1)) + '='


def aes_b_encrypt(data_str, key_str, mode, iv_str=None):
    """复刻 jar 的 b()：ECB→base64 输出；CBC→hex 输出。"""
    key = key_str.encode('utf-8') if isinstance(key_str, str) else key_str
    data = data_str.encode('utf-8') if isinstance(data_str, str) else data_str
    if mode == 'CBC':
        iv = iv_str.encode('utf-8') if isinstance(iv_str, str) else iv_str
        return aes_cbc_encrypt(key, iv, data).hex()
    return base64.b64encode(aes_ecb_encrypt(key, data)).decode()


def aes_a_decrypt(b64_str, key_str):
    """复刻 jar 的 a()：AES/ECB 解密 base64 密文 → UTF-8 字符串。"""
    key = key_str.encode('utf-8') if isinstance(key_str, str) else key_str
    raw = base64.b64decode(''.join(str(b64_str).split()))
    return aes_ecb_decrypt(key, raw).decode('utf-8', 'replace')


class JuzhiClient(object):
    def __init__(self, config=None):
        cfg = config or {}
        self.host = (cfg.get('host') or DEFAULT_HOST).rstrip('/')
        self.pub = cfg.get('pub') or HARDCODED_PUB
        keys = cfg.get('keys') or ''
        self.h = keys.split(',') if keys else list(H_DEFAULT)
        self.cfg = cfg
        self.session_pub = ''
        # 设备指纹（固定一台虚拟设备，与 jar 内写死画像保持一致）
        self._uuid = str(_uuid.uuid4()).replace('-', '').upper()
        self._abid = str(random.randint(0, 9999))
        self._android_id = ''.join(random.choice('0123456789abcdef') for _ in range(16))
        self.manufacturer = 'Xiaomi'
        self.model = 'M2012K10C'
        self.brand = 'Redmi'
        self.sdk_int = '31'
        self.release = '12'
        self.key_f = self._derive_f(cfg) if cfg else ''

    # ---------- 配置派生 ----------
    def _derive_f(self, cfg):
        # 与 APK 内 SignatureUtils 拼接规则逐字一致：MD5(大写hex) + ###### + SHA1(大写hex)
        # + ~~~~~~ + 主包名 + >>>+++ + versionCode 整数。versionName '3.0.8.0' 去点 = '3080'，
        # 与 versionCode 3080 相同，故此处沿用去点写法结果一致。
        md5 = str(cfg.get('md5', ''))
        sha1 = str(cfg.get('sha1', ''))
        pkg = str(cfg.get('pkg', ''))
        version = str(cfg.get('version', '')).replace('.', '')
        plain = md5 + '######' + sha1 + '~~~~~~' + pkg + '>>>+++' + version
        s1 = aes_b_encrypt(plain, self.h[0], 'ECB')
        b64 = base64.b64encode(s1.encode('utf-8')).decode()
        return (b64[:16] + b64[-16:]).upper()

    # ---------- 公共参数 ----------
    def public_params(self):
        cfg = self.cfg
        version = str(cfg.get('version', ''))
        return {
            'country': 'CN',
            'vName': version,
            'cpuId': 'MT6893Z%2FCZA',
            'young': 0,
            'facturer': self.manufacturer,
            'pkg': str(cfg.get('pkg', '')),
            'uuid': self._uuid,
            'resolution': '1080x2272',
            'mac': '02%3A00%3A00%3A00%3A00%3A00',
            'abid': self._abid,
            'model': self.model,
            'plat': 'android',
            'udid': self._uuid,
            'dpi': '440',
            'net': '1',
            'lang': 'zh',
            'brand': self.brand,
            'density': '2.75',
            'appName': '%E6%A9%98%E6%B1%81',
            'cpu': 'arm64-v8a',
            'chid': '10000',
            'carrier': '%E7%A7%BB%E5%8A%A8',
            '_vOsCode': self.sdk_int,
            'vOs': self.release,
            'v': 1,
            'tenantId': '',
            'vApp': version.replace('.', ''),
            'device': 0,
            'androidID': self._android_id,
        }

    def _headers_c(self):
        """proto 接口请求头：publicParams 含 sig 三件套，AES-CBC(key=b,iv=b) 成 hex。"""
        params = self.public_params()
        ts = int(time.time() * 1000)
        rnd = rand_str(16)
        pub = self.session_pub or self.pub
        sig = rsa_encrypt_b64(str(ts) + rnd + params['vApp'], pub)
        ecb = aes_b_encrypt(str(ts) + rnd, self.h[1], 'ECB')
        params['sig'] = sig
        params['random_str'] = rnd
        params['timestamp'] = ts
        params['sig2'] = ecb[:8]
        params['sig3'] = ecb[8:]
        text = json.dumps(params, ensure_ascii=False, separators=(',', ':'))
        enc = aes_b_encrypt(text, AES_B.decode(), 'CBC', AES_B.decode())
        return {
            'User-Agent': UA,
            'Content-Type': 'application/x-protobuf',
            'publicParams': json.dumps({'paramsData': enc}, separators=(',', ':')),
        }

    def _headers_e(self):
        """JSON 接口请求头：publicParams 只含设备 JSON（无 sig）。"""
        params = self.public_params()
        text = json.dumps(params, ensure_ascii=False, separators=(',', ':'))
        enc = aes_b_encrypt(text, AES_B.decode(), 'CBC', AES_B.decode())
        return {
            'User-Agent': UA,
            'Accept': 'application/json',
            'Content-Type': 'application/json; charset=utf-8',
            'publicParams': json.dumps({'paramsData': enc}, separators=(',', ':')),
        }

    def _headers_e_sig(self):
        """JSON 接口请求头（带 sig 变体，第 13 节对照实验留存，现行数据面未调用）：
        与 _headers_e 同头，仅 publicParams 按 _headers_c 口径加 sig 三件套
        （sig 用会话公钥加密），把「JSON 接口是否需要会话签名」隔离成
        单一变量。见 NOTES 第 13 节。"""
        params = self.public_params()
        ts = int(time.time() * 1000)
        rnd = rand_str(16)
        pub = self.session_pub or self.pub
        params['sig'] = rsa_encrypt_b64(str(ts) + rnd + params['vApp'], pub)
        ecb = aes_b_encrypt(str(ts) + rnd, self.h[1], 'ECB')
        params['random_str'] = rnd
        params['timestamp'] = ts
        params['sig2'] = ecb[:8]
        params['sig3'] = ecb[8:]
        text = json.dumps(params, ensure_ascii=False, separators=(',', ':'))
        enc = aes_b_encrypt(text, AES_B.decode(), 'CBC', AES_B.decode())
        return {
            'User-Agent': UA,
            'Accept': 'application/json',
            'Content-Type': 'application/json; charset=utf-8',
            'publicParams': json.dumps({'paramsData': enc}, separators=(',', ':')),
        }

    def _secure_body(self, params):
        """复刻 h()：参数串+时间戳 → AES-ECB(key=f) → SecureRequest protobuf。"""
        if not self.key_f:
            raise RuntimeError('key f 未派生（缺远程配置 md5/sha1/pkg/version）')
        ts = int(time.time() * 1000)
        rnd = rand_str(8)
        fake = rand_str(20)
        qs = '&'.join('%s=%s' % (k, v) for k, v in params.items() if v is not None and str(v) != '')
        enc = aes_b_encrypt(qs + str(ts), self.key_f, 'ECB')
        combined = rnd + enc
        body = b''
        body += pb_field_str(1, combined[:20])
        body += pb_field_str(2, combined[20:])
        body += pb_field_str(3, fake)
        body += pb_field_varint(4, ts)
        body += pb_field_str(5, rnd)
        return body

    # ---------- HTTP ----------
    def _http(self, url, data=None, headers=None, timeout=10):
        status, body = _ka_request(url, data, headers, timeout, 'proto')
        if status is not None and status >= 400:
            raise urllib.error.HTTPError(url, status,
                                         'HTTP %s' % status, None, None)
        return body

    def _post_proto(self, path, params, timeout=12):
        body = self._secure_body(params)
        raw = self._http(self.host + path, data=body, headers=self._headers_c(), timeout=timeout)
        return self._parse_api_result(raw)

    @staticmethod
    def _parse_api_result(raw):
        fields = pb_decode(raw)
        code = pb_int(fields, 1)
        msg = pb_str(fields, 2)
        data = fields.get(3, [b''])[0]
        return code, msg, data

    # ---------- 握手 ----------
    def handshake(self, timeout=10):
        ts = int(time.time() * 1000)
        rnd = rand_str(16)
        sign = rsa_encrypt_b64(str(ts) + rnd, self.pub)
        body = b''
        body += pb_field_varint(1, ts)
        body += pb_field_str(2, sign)
        body += pb_field_str(3, rand_str(16))
        body += pb_field_str(4, rnd)
        body += pb_field_str(5, rand_str(16))
        raw = self._http(self.host + '/api/v5/find/app/zone', data=body, headers=self._headers_c(), timeout=timeout)
        code, msg, data = self._parse_api_result(raw)
        if code != 0 and not data:
            raise RuntimeError('zone 握手失败 code=%s msg=%s' % (code, msg))
        fields = pb_decode(data)
        parts = [pb_str(fields, i) for i in (2, 3, 4, 5)]
        self.session_pub = ''.join(parts)
        return code, msg, self.session_pub

    def handshake_ex(self, timeout=8):
        """与 handshake() 同一构造（源自诊断版 handshake_diag）：不抛错，
        返回 (fetch结果, code, msg, 是否拿到会话公钥)，供测试版同步流程取
        HTTP 状态/业务 code 做降级短卡。成功时同样写入 self.session_pub。"""
        ts = int(time.time() * 1000)
        rnd = rand_str(16)
        sign = rsa_encrypt_b64(str(ts) + rnd, self.pub)
        body = b''
        body += pb_field_varint(1, ts)
        body += pb_field_str(2, sign)
        body += pb_field_str(3, rand_str(16))
        body += pb_field_str(4, rnd)
        body += pb_field_str(5, rand_str(16))
        fr = _fetch_diag(self.host + '/api/v5/find/app/zone', data=body,
                         headers=self._headers_c(), timeout=timeout,
                         lane='hs')
        code = msg = None
        ok = False
        if fr['body'] and not fr['err']:
            try:
                code, msg, data = self._parse_api_result(fr['body'])
                if data:
                    fields = pb_decode(data)
                    # 第 14 节：zone 响应字段全清单（号/个数/字节数）+ 字段1
                    # 与任何 >5 号字段的前 60 字预览——核对响应里有没有被
                    # 丢掉的 host/domain 类字段（结论存 self.zone_info）。
                    inv, extra = [], []
                    for num in sorted(fields):
                        vals = fields[num]
                        v0 = vals[0] if vals else b''
                        if isinstance(v0, bytes):
                            inv.append('%d:strx%d(%dB)' % (num, len(vals), len(v0)))
                            if num == 1 or num > 5:
                                extra.append('字段%d: %s' % (
                                    num, v0[:60].decode('utf-8', 'replace')))
                        else:
                            inv.append('%d:intx%d' % (num, len(vals)))
                    self.zone_info = ' '.join(inv)
                    self.zone_extra = ' | '.join(extra)
                    pub = ''.join(pb_str(fields, i) for i in (2, 3, 4, 5))
                    if pub:
                        self.session_pub = pub
                        ok = True
            except Exception:
                pass
        return fr, code, msg, ok

    # ---------- 业务接口 ----------
    def get_tag_cates(self, timeout=6):
        """GET /api/ex/v3/security/tag/list —— 现行 app 首页分类定义的
        真实来源（NOTES 第 19 节定案）：_headers_e 头、不需要会话。
        信封 {code,msg,data}，data 是密文字符串：解密逐字复用 jar 时代
        tag/list 口径——aes_a_decrypt 先 key f、再 h[1]（SAFE_SECRET_KEY）；
        与 app 侧解密支同行为，第一层解出的文本已是 JSON 时不再解
        第二层。解出的 JSON 即 ConfigCateList（CateBean 数组，第 16 节
        字段表）。返回 {status, err, code, msg, data_type, decrypt,
        cates, raw_n, cnt_reason, first_name, preview}；cates 为原始
        条目 list（未过滤），读不出时为 None。"""
        info = {'status': None, 'err': '', 'code': None, 'msg': '',
                'data_type': '无', 'decrypt': '无', 'cates': None,
                'raw_n': None, 'cnt_reason': '', 'first_name': '',
                'preview': ''}
        fr = _fetch_diag(self.host + '/api/ex/v3/security/tag/list',
                         headers=self._headers_e(), timeout=timeout)
        info['status'], info['err'] = fr.get('status'), fr.get('err', '')
        if info['err']:
            info['cnt_reason'] = '网络异常'
            return info
        body = fr.get('body') or b''
        if not body:
            info['cnt_reason'] = '无响应体'
            return info
        info['preview'] = body.decode('utf-8', 'replace')[:200]
        try:
            obj = json.loads(body.decode('utf-8'))
        except Exception:
            info['cnt_reason'] = '非JSON'
            return info
        if not isinstance(obj, dict):
            info['cnt_reason'] = '结构不符'
            return info
        info['code'] = obj.get('code')
        info['msg'] = str(obj.get('msg') or '')[:80]
        data = obj.get('data')
        items = None
        if isinstance(data, list):
            info['data_type'] = 'list'
            info['decrypt'] = '明文'
            items = data
            info['cnt_reason'] = '明文列表'
        elif data is None:
            info['data_type'] = 'null'
            info['cnt_reason'] = 'data为null'
        elif isinstance(data, str):
            info['data_type'] = 'str'
            if not data.strip():
                items = []
                info['cnt_reason'] = 'data为空'
            else:
                try:
                    text = aes_a_decrypt(data, self.key_f)
                    stripped = text.strip()
                    if not (stripped.startswith('[')
                            or stripped.startswith('{')):
                        text = aes_a_decrypt(text, self.h[1])
                    parsed = json.loads(text)
                    if isinstance(parsed, list):
                        items = parsed
                    elif isinstance(parsed, dict):
                        for k in ('list', 'records', 'rows', 'data'):
                            if isinstance(parsed.get(k), list):
                                items = parsed[k]
                                break
                    info['decrypt'] = '成功' if items is not None else '失败'
                    info['cnt_reason'] = ('密文已解' if items is not None
                                          else '结构不符')
                except Exception:
                    info['decrypt'] = '失败'
                    info['cnt_reason'] = '密文解不开'
        else:
            info['data_type'] = type(data).__name__
            info['cnt_reason'] = '结构不符'
        if items is not None:
            info['cates'] = items
            info['raw_n'] = len(items)
            for it in items:
                if isinstance(it, dict) and it.get('name'):
                    info['first_name'] = str(it['name'])
                    break
        return info

    def get_config_kv(self, timeout=4):
        """GET /api/v2/config/getConfigList.do?brief=true —— 仅诊断用
        （第 19/20 节）：该接口是全局 KV 配置（条目只接 keyName/
        keyValue/ext 三键），与分类无关，Spider 的分类来源不得用
        它；这里只把条目清单与值带回给 home 降级路径的 N/V 组短卡
        （此前所有版本只报结构不报值，本地出口又拉不到正文，只能
        靠电视把值带回来）。返回 {status, err, code, body_len,
        entries, cnt_reason, preview}；entries 为 [{'keyName',
        'value','vlen','ext'}]（value 已文本化），读不出时为 None。"""
        info = {'status': None, 'err': '', 'code': None, 'body_len': None,
                'entries': None, 'cnt_reason': '', 'preview': ''}
        fr = _fetch_diag(
            self.host + '/api/v2/config/getConfigList.do?brief=true',
            headers=self._headers_e(), timeout=timeout)
        info['status'], info['err'] = fr.get('status'), fr.get('err', '')
        if info['err']:
            info['cnt_reason'] = '网络异常'
            return info
        body = fr.get('body') or b''
        if not body:
            info['cnt_reason'] = '无响应体'
            return info
        info['body_len'] = len(body)
        info['preview'] = body.decode('utf-8', 'replace')[:200]
        try:
            obj = json.loads(body.decode('utf-8'))
        except Exception:
            info['cnt_reason'] = '非JSON'
            return info
        if not isinstance(obj, dict):
            info['cnt_reason'] = '结构不符'
            return info
        info['code'] = obj.get('code')
        data = obj.get('data')
        if not isinstance(data, list):
            info['cnt_reason'] = 'data非列表'
            return info
        entries = []
        for it in data:
            if not isinstance(it, dict):
                continue
            v = it.get('keyValue')
            if v is None:
                text = ''
            elif isinstance(v, str):
                text = v
            else:
                text = json.dumps(v, ensure_ascii=False)
            entries.append({'keyName': str(it.get('keyName') or ''),
                            'value': text, 'vlen': len(text),
                            'ext': str(it.get('ext') or '')})
        info['entries'] = entries
        info['cnt_reason'] = '明文结构'
        return info

    def category(self, type_id1, page='1', extend=None, timeout=12):
        extend = extend or {}
        params = {
            'pagesize': '21',
            'typeId1': str(type_id1),
            'page': str(page),
            'vodOrderBy': extend.get('extend_sort', '最新'),
            'vodArea': extend.get('area', ''),
            'vodLang': extend.get('lang', ''),
            'vodClass': extend.get('class', ''),
            'vodYear': extend.get('year', ''),
        }
        code, msg, data = self._post_proto('/api/proto/v5/drama/category', params, timeout=timeout)
        return code, msg, parse_drama_page(data)

    def search(self, keyword, timeout=12):
        params = {'searchKeys': keyword, 'page': '1', 'pagesize': '21'}
        code, msg, data = self._post_proto('/api/proto/v5/drama/search', params, timeout=timeout)
        return code, msg, parse_drama_page(data)

    def detail(self, vod_id, timeout=15):
        code, msg, data = self._post_proto('/api/proto/v5/drama/getDetail', {'id': str(vod_id)}, timeout=timeout)
        return code, msg, parse_drama_detail(data)

    def play(self, vod_play_from, play_url, timeout=15):
        params = {'vodPlayFrom': vod_play_from, 'playUrl': play_url}
        code, msg, data = self._post_proto('/api/proto/v5/videoUsableUrl', params, timeout=timeout)
        fields = pb_decode(data)
        headers = {}
        # headers 是 map 字段 6：repeated entry message {1:key, 2:value}
        for entry in fields.get(6, []):
            if isinstance(entry, bytes):
                ef = pb_decode(entry)
                headers[pb_str(ef, 1)] = pb_str(ef, 2)
        return code, msg, {'url': pb_str(fields, 1), 'headers': headers, 'msg': pb_str(fields, 9)}


# ============================ proto 数据解析 ============================

def parse_cover(fields):
    vals = fields.get(2)
    if not vals or not isinstance(vals[0], bytes):
        return '', ''
    cf = pb_decode(vals[0])
    return pb_str(cf, 1), pb_str(cf, 2)


def parse_drama(fields):
    path, thumb = parse_cover(fields)
    return {
        'id': pb_int(fields, 3),
        'name': pb_str(fields, 5),
        'pic': thumb or path,
        'remark': pb_str(fields, 13),
        'clazz': pb_str(fields, 15),
        'year': pb_int(fields, 14),
        'area': pb_str(fields, 1),
        'actor': pb_str(fields, 12),
        'type': pb_int(fields, 8),
    }


def parse_drama_page(data):
    fields = pb_decode(data)
    items = []
    for raw in fields.get(1, []):
        if isinstance(raw, bytes):
            items.append(parse_drama(pb_decode(raw)))
    return {'list': items, 'total': pb_int(fields, 16)}


def parse_video(fields):
    return {
        'id': pb_int(fields, 1),
        'title': pb_str(fields, 2),
        'path': pb_str(fields, 4),
        'source': pb_str(fields, 9),
        'source_cn': pb_str(fields, 10),
        'season': pb_int(fields, 12),
        'episode': pb_int(fields, 13),
        'is_vip': bool(pb_int(fields, 14)),
    }


def parse_drama_detail(data):
    fields = pb_decode(data)
    path, thumb = parse_cover(fields)
    videos = []
    for raw in fields.get(29, []):
        if isinstance(raw, bytes):
            videos.append(parse_video(pb_decode(raw)))
    return {
        'id': pb_int(fields, 4),
        'name': pb_str(fields, 9),
        'pic': thumb or path,
        'actor': pb_str(fields, 25),
        'director': pb_str(fields, 12),
        'tag': pb_str(fields, 13),
        'area': pb_str(fields, 1),
        'year': pb_int(fields, 18),
        'remark': pb_str(fields, 26),
        'content': pb_str(fields, 6),
        'videos': videos,
    }

# ============================ hipy 方言 Spider 包装 ============================
import re as _re
import threading as _threading

# C 版共享状态（模块级，跨 Spider 实例）：真分类表与会话由后台预热
# 线程备好，各壳调用只读缓存、绝不等串行多步网络（电视实测：壳对
# 慢调用整页丢弃，首页/分类都必须秒回或只等一步短请求）。
_SHARED = {'lock': _threading.Lock(), 'client': None, 'tag': None,
           'tag_at': 0.0, 'hs_at': 0.0, 'warming': False, 'last_err': '',
           'warming_hs': False, 'warming_tag': False}

# 写死种子表（2026-11-28 本地拉到的真表）：入口 id -> (名称, 真 typeId)。
# 服务端按 typeId 认分类，拿入口 id 去问只会回 200 空表。真表（预热）
# 到了以真表为准；没到时首页与分类页共用这张种子表。
_SEED_TABS = [('108', '剧集', '21'), ('109', '电影', '20'),
              ('110', '综艺', '22'), ('111', '动漫', '23'),
              ('112', '短剧', '24'), ('115', '漫剧', '26')]
_SEED_TAB_MAP = {tid: {'typeId1': t1, 'mode': 1, 'sections': [],
                       'name': name} for tid, name, t1 in _SEED_TABS}

# 首页推荐内置快照（2026-11-28 从真表 sections 摘的 24 条真数据）：
# 首页秒出先用它，真表（预热）到了自动换成最新推荐。
_SEED_HOME = [
    ('790020', '风生水起2026', 'https://obs.3688baihuo.com/upload/movie/20261127/vod36295508.webp', '更新至06集'),
    ('781570', '玫瑰战争', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc0020005aceo21756260663695/0', '更新至25集'),
    ('778782', '走马上任', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc00200zsqz54y1788779388882/0', '(40全)'),
    ('781509', '今天是太阳雨', 'https://2img.hitv.com/preview/sp_images/2025/12/09/202512091024118835026.jpg', '全剧集'),
    ('781119', '谷雨', 'http://m.ykimg.com/050E00006AEC536E33064F1444F49CBB', '全剧集'),
    ('761499', '尚公主', 'https://p.bfvp26.com/upload/vod/20261023-1/eb03e735b40bf4354201a455f1521620.webp', '更新至40集'),
    ('751841', '嫁金钗', 'http://m.ykimg.com/050E00006AD1B9F81FF1281331248C85', '全30集'),
    ('743308', '美人余', 'http://43.248.128.122:6789/upload/vod/20260930-1/bc6fc48fd8dd36a71d9627f1c019a230.webp', '全28集'),
    ('678795', '欢迎来龙餐馆', 'https://cos.hxx2023.cc/images/44ba46c722853902/2026/08/17/97f62200861541d2.webp', '更新至HD'),
    ('678797', '抓特务', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc00200af624jn1787751922740/0', '1080P'),
    ('654275', '八仙', 'https://p.bfvp26.com/upload/vod/20260723-1/b0619ddf4d79740710a0961cd1115358.webp', '2026年07月18日上映'),
    ('536788', '给阿嬷的情书', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc00200akz77fk1778147983544/0', '正片'),
    ('244188', '蜘蛛侠崭新之日', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc0020062b3p6v1754967175665/0', '2026年07月29日上映'),
    ('623876', '功夫女足', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc00200in5doq61790690481669/0', '1080P'),
    ('447074', '飞驰人生3', 'https://i0.hdslb.com/bfs/bangumi/image/e7298372c5bb4021213bad1b455fd9b7077466be.png', '更新至HD'),
    ('399834', '惊蛰无声', 'http://m.ykimg.com/058400006A0E8061140C6E13BD15983B', '更新至HD'),
    ('102193', '仙逆', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc00200aaogpgh1766914172519/0', '共200集'),
    ('164329', '凡人修仙传', 'https://i0.hdslb.com/bfs/bangumi/image/0af10a0c3258186e96fde4406b384c13dd643d8f.png', '共248集'),
    ('164210', '沧元图', 'http://m.ykimg.com/050E00006A753A9A33752B1461E5715F', '更新至104集'),
    ('344776', '光阴之外', 'http://m.ykimg.com/050E00006A6D5336C7AFFF14447BCFF0', '共78集'),
    ('102190', '牧神记', 'https://i0.hdslb.com/bfs/bangumi/image/53241feb96db2fbe353840b13a3c9412465a1cee.png', '更新至110集'),
    ('118306', '斗破苍穹年番', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mzc0020027yzd9e1754535470956/0', '共260集'),
    ('164161', '完美世界', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/mcv8hkc8zk8lnov1781670538656/0', '共300集'),
    ('164028', '吞噬星空', 'https://vcover-vt-pic.puui.qpic.cn/vcover_vt_pic/0/324olz7ilvo2j5f1781926278904/0', '(251/260)'),
]

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地自测兜底
    class _BaseSpider(object):
        def log(self, msg):
            pass


_NSFW_RE = _re.compile(
    r'(av|porn|sex|adult|18\+|成人|情色|色情|黄色|裸体|三级|无码|有码|里番|福利姬|onlyfans|'
    r'91|啪啪|做爱|自慰|巨乳|爆乳|美乳|性感尤物|诱惑|骚货|婊|鸡巴|肉棒|阴道|高潮|潮吹|中出|口交|乳交|肛交|群交|乱伦|萝莉控)',
    _re.IGNORECASE)


def _is_nsfw(text):
    if not text:
        return False
    try:
        return bool(_NSFW_RE.search(str(text)))
    except Exception:
        return False


_MEDIA_RE = _re.compile(r'.*\.(mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(\?.*)?$', _re.IGNORECASE)
_FILTER_NAMES = {'class': '类型', 'lang': '语言', 'area': '地区', 'year': '年份', 'extend_sort': '排序'}
_QUALITY_KEYS = ['播放', '直播', '直连', '蓝光', '原画', '超清', '高清', '4k', '2k', '臻', '超高清']


def _quality_score(name):
    low = (name or '').lower()
    score = 0
    for kw in _QUALITY_KEYS:
        if kw in low:
            score += 1
    if '4k' in low:
        score += 2
    if '臻' in (name or ''):
        score += 2
    return score

class Spider(_BaseSpider):
    # ===== 第 20 节纠正版（2026-11-27）：tag/list 解密链 + proto 数据面 =====
    # 同步模型不变（零线程、零后台；init 零网络；会话只存实例变量，
    # 失败当场清、下次调用同步重握手；NOTES 第 12 节验证）。
    # 数据面（NOTES 第 19 节定案，推翻第 16 节的来源归因）：
    # - 首页分类真源 = GET /api/ex/v3/security/tag/list（_headers_e 头、
    #   不需会话）：信封 data 是密文字符串，双层 AES-ECB 解密（先
    #   key f、再 h[1]）后即 ConfigCateList（CateBean 数组，第 16 节
    #   字段表仍有效）。另一个全局 KV 配置接口与分类无关，本版起
    #   不再用它取分类（第 17/18 节那条诊断线一并撤销）。
    # - 过滤与 app 同构：CateBean.enable()（dex 实证 = state==1，
    #   scratch19）为 false 的条目剔除，id<0 剔除。
    # - 分类页：tab 的 mode==1（PAGE_TYPE_CATEGORY）走 proto 分类，
    #   typeId1 = CateBean.typeId 原值（缺失才回退条目 id）；mode!=1
    #   或 sections 有内容时直接回条目 sections 的 vodList，不调 proto。
    # - 推荐：各 tab 条目 sections[].vodList 合并（DramaBean JSON 形态）。
    # - 失败仍不许静默空站：home/homeVideo 空时降级成诊断短卡（每卡
    #   一数 ≤14 字，第 15 节呈现铁律），点开 diag 卡看该步独立全文。
    # home 全同步：tag/list ≤6s；失败时再加握手 ≤6s，总 ≤18s。
    # category 页：分类缓存命中 0s + 会话 ≤6s + proto ≤8s。
    SESSION_TTL = 1800.0  # 会话有效期（秒）：过期即当场重握手
    HS_TIMEOUT = 6.0      # 握手单步超时（home 与业务入口共用）
    HOME_TIMEOUT = 6.0    # home 内 tag/list 单步超时

    def getName(self):
        return '橘汁'

    # ---------- 状态与初始化（零网络、零线程） ----------
    def _init_state(self, extend=""):
        self.client = None
        self._hs_time = 0.0
        self._diag_details = {}   # home 降级短卡的点开全文（diag 编号 -> 文本）
        self._tag_cache = None      # 分类来源缓存 {'at','classes','filters','tab_map','info'}，300s
        cfg = dict(BUILTIN_CFG)
        # 可选覆盖（默认不用）：ext 只接受 host 覆盖——纯字符串 http(s) 地址，
        # 或 JSON {"host": "..."}。与正式版同规则；除此之外运行时不请求
        # 任何远程配置地址。
        try:
            ext = extend
            if isinstance(ext, dict):
                if ext.get('host'):
                    cfg['host'] = str(ext['host']).rstrip('/')
            elif isinstance(ext, str) and ext.strip():
                text = ext.strip()
                if text.startswith('{'):
                    obj = json.loads(text)
                    if isinstance(obj, dict) and obj.get('host'):
                        cfg['host'] = str(obj['host']).rstrip('/')
                elif text.startswith('http'):
                    cfg['host'] = text.rstrip('/')
        except Exception:
            pass
        self._cfg = cfg
        try:
            self.client = JuzhiClient(cfg)
        except Exception:
            self.client = None
        if _SHARED.get('client') is not None:
            self.client = _SHARED['client']
        elif self.client is not None:
            _SHARED['client'] = self.client

    def init(self, extend=""):
        # C 版：init 不同步联网，只建对象并起一个后台预热线程备真分类
        # 表与会话；壳的每次调用只读缓存或等一步短请求。
        self._init_state(extend)
        try:
            self._kick_warmup()
        except Exception:
            pass

    def _ensure_state(self):
        # 个别壳可能不先调 init 就调业务方法：缺状态时按默认配置补建。
        if not hasattr(self, '_hs_time'):
            self._init_state('')

    def _kick_warmup(self):
        self._kick_hs()
        self._kick_tag()

    def _kick_hs(self):
        # 会话预热：小而关键，独立线程——绝不排在大表后面等。
        self._ensure_state()
        with _SHARED['lock']:
            if _SHARED.get('warming_hs') or self._session_valid():
                return
            _SHARED['warming_hs'] = True
        try:
            _threading.Thread(target=self._warmup_hs_run,
                              daemon=True).start()
        except Exception:
            _SHARED['warming_hs'] = False

    def _warmup_hs_run(self):
        try:
            client = self.client
            if client is None:
                return
            if not self._session_valid():
                _fr, _code, _m, ok = client.handshake_ex(timeout=10)
                if ok:
                    self._hs_time = time.time()
                    _SHARED['hs_at'] = self._hs_time
                    # 会话一到手就把 6 个分类的第一页全备进缓存：
                    # 用户点任何分类都直接命中，不再等分类接口
                    # （电视实测：现拉要转十几圈）。
                    for _tid, _nm, _t1 in _SEED_TABS:
                        try:
                            self.categoryContent(_tid, '1', False, {})
                        except Exception:
                            pass
                else:
                    _SHARED['last_err'] = 'hs:%s' % (
                        (_fr or {}).get('err') or _code)
        except Exception as e:
            _SHARED['last_err'] = 'hs:%s' % repr(e)[:60]
        finally:
            _SHARED['warming_hs'] = False

    def _kick_tag(self):
        # 真表预热：payload 大，独立线程慢慢拉；种子表先顶着。
        self._ensure_state()
        with _SHARED['lock']:
            if _SHARED.get('warming_tag'):
                return
            if _SHARED.get('tag') and (
                    time.time() - (_SHARED.get('tag_at') or 0) <= 300):
                return
            _SHARED['warming_tag'] = True
        try:
            _threading.Thread(target=self._warmup_tag_run,
                              daemon=True).start()
        except Exception:
            _SHARED['warming_tag'] = False

    def _warmup_tag_run(self):
        try:
            client = self.client
            if client is None:
                return
            try:
                info = client.get_tag_cates(timeout=25) or {}
                cates = info.get('cates')
                if cates:
                    classes, filters, tab_map = self._parse_config(cates)
                    if classes:
                        _SHARED['tag'] = {'classes': classes,
                                          'filters': filters,
                                          'tab_map': tab_map}
                        _SHARED['tag_at'] = time.time()
                    else:
                        _SHARED['last_err'] = 'tag:parse0 n=%d' % len(cates)
                elif info.get('err'):
                    _SHARED['last_err'] = 'tag:%s' % str(
                        info.get('err'))[:60]
                else:
                    _SHARED['last_err'] = 'tag:empty status=%s' % info.get(
                        'status')
            except Exception as e:
                _SHARED['last_err'] = 'tag:%s' % repr(e)[:60]
        finally:
            _SHARED['warming_tag'] = False

    def destroy(self):
        self.client = None

    # ---------- 同步会话（当场握手，无后台、无轮询、无锁） ----------
    def _session_valid(self):
        c = self.client
        last = max(getattr(self, '_hs_time', 0.0) or 0.0,
                   _SHARED.get('hs_at', 0.0) or 0.0)
        return bool(c and c.session_pub) and (time.time() - last) < self.SESSION_TTL

    def _ensure_session_ex(self, timeout=None):
        """同步确保会话。返回 (client或None, hs_info)；hs_info 供 home
        降级短卡取数：{'cached', 'status', 'code', 'ok', 'err'}。
        会话有效（未过期）直接用；否则当场同步握手一次（≤timeout 秒），
        成败都立刻返回，绝不等、绝不重试循环。"""
        self._ensure_state()
        timeout = self.HS_TIMEOUT if timeout is None else timeout
        client = self.client
        if client is None:
            return None, {'cached': False, 'status': None, 'code': None,
                          'ok': False, 'err': '客户端构建失败'}
        if self._session_valid():
            return client, {'cached': True, 'status': None, 'code': None,
                            'ok': True, 'err': ''}
        fr, code, _msg, ok = client.handshake_ex(timeout=timeout)
        info = {'cached': False,
                'status': fr.get('status') if fr else None,
                'code': code, 'ok': ok,
                'err': fr.get('err', '') if fr else '未执行'}
        if ok:
            self._hs_time = time.time()
            _SHARED['hs_at'] = self._hs_time
            return client, info
        return None, info

    def _ensure_session(self, timeout=None):
        client, _info = self._ensure_session_ex(timeout)
        return client

    def _note_call_fail(self, code=None):
        # 只有服务端明确回了业务码（≠200）才判会话失效；网络抖动/超时
        # 不清会话——清掉又要等后台重握手，用户就反复撞上加载卡
        # （2026-11-28 电视实测：播得好好的，一次抖动后又出不来）。
        if code is not None and code != 200:
            self._invalidate_session()

    def _invalidate_session(self):
        # 业务调用失败即判会话失效：下次调用当场重握手，不留死会话。
        if self.client is not None:
            self.client.session_pub = ''
        self._hs_time = 0.0
        _SHARED['hs_at'] = 0.0

    # ---------- 工具（与正式版逐字一致） ----------
    @staticmethod
    def _vod(item):
        return {
            'vod_id': str(item.get('id', '')),
            'vod_name': item.get('name', ''),
            'vod_pic': item.get('pic', ''),
            'vod_remarks': item.get('remark', ''),
        }

    def _safe_list(self, items):
        out = []
        for it in items or []:
            if _is_nsfw(it.get('clazz', '')):
                continue
            out.append(self._vod(it))
        return out

    def _build_home_vods(self, sections):
        # 与正式版 homeVideoContent 的成品逻辑一致：raw = 各分区 vodList
        # 条数总和（过滤前）；vods = NSFW 过滤后的成品列表。
        raw = 0
        vods = []
        for sec in sections or []:
            for v in (sec or {}).get('vodList') or []:
                raw += 1
                if _is_nsfw(v.get('clazz', '')):
                    continue
                cover = v.get('coverImage') or {}
                vods.append({
                    'vod_id': str(v.get('id', '')),
                    'vod_name': v.get('name', ''),
                    'vod_pic': cover.get('path', ''),
                    'vod_remarks': v.get('remark', ''),
                })
        return raw, vods

    # ---------- 降级短卡（失败可见，不许静默空站） ----------
    @staticmethod
    def _face(status, err):
        if err:
            if '超时' in err or 'timed out' in err or 'Timeout' in err:
                return '超时'
            if 'DNS' in err:
                return 'DNS失败'
            return '异常'
        return str(status) if status is not None else '无'

    @staticmethod
    def _card(idx, name):
        return {'vod_id': 'diag%d' % idx, 'vod_name': name,
                'vod_pic': '', 'vod_remarks': ''}

    def _hs_cards(self, info, start=1):
        if info.get('cached'):
            hs_http = '已有'
        else:
            hs_http = self._face(info.get('status'), info.get('err'))
        code = info.get('code')
        return [
            self._card(start, '%02d 握手HTTP: %s' % (start, hs_http)),
            self._card(start + 1, '%02d 握手code: %s' % (
                start + 1, code if code is not None else '无')),
            self._card(start + 2, '%02d 会话: %s' % (
                start + 2, '已拿到' if info.get('ok') else '未拿到')),
        ]

    # ---------- 分类来源（第 19/20 节数据面：tag/list 解密链） ----------
    @staticmethod
    def _cate_enabled(it):
        """CateBean.enable() 的 dex 实证语义（scratch19 dump_cls 实测：
        enable()Z = (state == 1)；同类 show*/autoPlay 均为 ==1 判定；
        字段缺失时 Gson 默认 0 = 禁用）。app 侧 parseCateList 正是按
        enable()==false 逐条剔除（NOTES 第 19.3 节）。"""
        try:
            return int(it.get('state')) == 1
        except Exception:
            return False

    def _parse_config(self, cates):
        """把 tag/list 解出的 CateBean 条目解析成 classes/filters 并建
        tab 映射（结构沿用第 16 节）：tab_map[tid] = {'typeId1', 'mode',
        'sections', 'name'}。过滤与 app 同构：enable()==false
        （state!=1）剔除、id<0 剔除（FragmentHomeHost 口径）、无名与
        公告/直播 剔除。typeId1 = CateBean.typeId 原值（app 分类页发
        的就是它，第 16.1 节调用链）；typeId 缺失/为空时才回退条目 id。"""
        classes = []
        filters = {}
        tab_map = {}
        for it in cates or []:
            if not isinstance(it, dict):
                continue
            if not self._cate_enabled(it):
                continue
            name = str(it.get('name') or '')
            if not name or name in ('公告', '直播'):
                continue
            tid_raw = it.get('id')
            if tid_raw in (None, ''):
                continue
            try:
                if int(tid_raw) < 0:
                    continue
            except Exception:
                pass
            tid = str(tid_raw)
            if 'typeId' in it and it.get('typeId') not in (None, ''):
                t1 = str(it['typeId'])
            elif 'type_id' in it and it.get('type_id') not in (None, ''):
                t1 = str(it['type_id'])
            else:
                t1 = tid
            mode = it.get('mode')
            try:
                mode = int(mode) if mode is not None else None
            except Exception:
                mode = None
            tab_map[tid] = {'typeId1': t1, 'mode': mode,
                            'sections': it.get('sections') or [],
                            'name': name}
            classes.append({'type_id': tid, 'type_name': name})
            # 筛选：showOrderBy()==true（即 showOrderBy==1）时给排序
            # （app 滤单含 最新/最热，第 16 节 dex 核对）；其余 show*
            # 的值表不在条目里，暂不展开，分类页默认 最新。
            try:
                if int(it.get('showOrderBy') or 0) == 1:
                    filters[tid] = [{'key': 'extend_sort', 'name': '排序',
                                     'value': [{'n': '最新', 'v': '最新'},
                                               {'n': '最热', 'v': '最热'}]}]
            except Exception:
                pass
        return classes, filters, tab_map

    def _ensure_tag(self, timeout=6):
        """取分类来源 tag/list（300s 实例缓存；壳每次新建 Spider 时
        自然失效）。返回 (classes, filters, tab_map, info)；失败时前
        三项为空、info 带 status/err/code/decrypt/raw_n/cnt_reason
        供降级短卡取数。"""
        now = time.time()
        cache = getattr(self, '_tag_cache', None)
        if cache and (now - cache.get('at', 0)) < 300 and cache.get('classes'):
            return (cache['classes'], cache.get('filters') or {},
                    cache.get('tab_map') or {}, cache.get('info') or {})
        client = self.client
        if client is None:
            return [], {}, {}, {'status': None, 'err': '客户端构建失败',
                                'cnt_reason': '客户端构建失败'}
        info = client.get_tag_cates(timeout=timeout)
        cates = info.get('cates')
        if not cates:
            info['parsed_n'] = 0
            return [], {}, {}, info
        classes, filters, tab_map = self._parse_config(cates)
        info['parsed_n'] = len(classes)
        if classes:
            self._tag_cache = {'at': now, 'classes': classes,
                               'filters': filters, 'tab_map': tab_map,
                               'info': info}
        return classes, filters, tab_map, info

    def _tab_for(self, tid):
        """取某 tab 的映射：缓存命中直接用，未命中才拉一次 tag/list。"""
        cache = getattr(self, '_tag_cache', None) or {}
        tab_map = cache.get('tab_map') or {}
        if str(tid) in tab_map:
            return tab_map[str(tid)]
        _c, _f, tab_map, _i = self._ensure_tag(timeout=6)
        return (tab_map or {}).get(str(tid)) or {}

    def _section_vods(self, sections):
        """条目 sections 的 vodList/maxShowMovieList（DramaBean JSON 形态）
        转成品 vod 列表：id/name/coverImage.path 或 thumbnailPath/remark/clazz。
        与旧版 _build_home_vods 同口径（NSFW 按 clazz 过滤、按 id 去重）。"""
        raw = 0
        vods = []
        seen = set()
        for sec in sections or []:
            if not isinstance(sec, dict):
                continue
            for key in ('vodList', 'maxShowMovieList'):
                for v in sec.get(key) or []:
                    if not isinstance(v, dict):
                        continue
                    raw += 1
                    if _is_nsfw(v.get('clazz', '')):
                        continue
                    vid = str(v.get('id', ''))
                    if not vid or vid in seen:
                        continue
                    seen.add(vid)
                    cover = v.get('coverImage') or {}
                    pic = (cover.get('path') or cover.get('thumbnailPath')
                           or v.get('pic') or '')
                    vods.append({'vod_id': vid,
                                 'vod_name': v.get('name', ''),
                                 'vod_pic': pic,
                                 'vod_remarks': v.get('remark', '')})
        return raw, vods

    # ---------- 首页（全同步：tag/list ≤5s；失败降级短卡，总 ≤10s） ----------
    def homeContent(self, filter=False):
        # C 版：零同步网络。真表（后台预热）到了就用真表；没到先回写死
        # 的 6 个真分类（本地真数据验到手），壳永远秒得响应。
        self._ensure_state()
        try:
            self._kick_warmup()
        except Exception:
            pass
        tag = _SHARED.get('tag')
        if tag and tag.get('classes'):
            self._tag_cache = {'at': _SHARED.get('tag_at') or time.time(),
                               'classes': tag['classes'],
                               'filters': tag.get('filters') or {},
                               'tab_map': tag.get('tab_map') or {},
                               'info': {}}
            tmap = tag.get('tab_map') or {}
            shown = [c for c in tag['classes']
                     if (tmap.get(c['type_id']) or {}).get('mode') == 1]
            return {'class': shown or tag['classes'],
                    'filters': tag.get('filters') or {}}
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name, _t1 in _SEED_TABS]
        self._tag_cache = {'at': time.time(), 'classes': classes,
                           'filters': {}, 'tab_map': dict(_SEED_TAB_MAP),
                           'info': {}}
        return {'class': classes, 'filters': {}}
    def homeVideoContent(self):
        # 真表到了用真表 sections 的推荐；没到先回内置快照，首页永远
        # 秒出有数据（2026-11-28 电视实测：等真表拉回来太慢）。
        self._ensure_state()
        tag = _SHARED.get('tag')
        if tag:
            all_secs = []
            for tab in (tag.get('tab_map') or {}).values():
                all_secs.extend(tab.get('sections') or [])
            _raw, vods = self._section_vods(all_secs)
            if vods:
                return {'list': vods}
        return {'list': [self._vod({'id': i, 'name': n, 'pic': p,
                                    'remark': r})
                         for (i, n, p, r) in _SEED_HOME]}
    def categoryContent(self, tid, pg="1", filter=False, extend=None):
        # C 版：分类页只许等一步短请求。tab 先查真表缓存（预热），没有
        # 用种子；sections 型直接回；proto 型必须已有会话（预热备好），
        # 没会话不许当场串行握手——回一张加载卡并催预热，用户重点一次
        # 即是热的。有会话时 proto 一步 ≤5s，回空/异常出 K 组短卡。
        self._ensure_state()
        pg_i = int(pg or 1)
        tag = _SHARED.get('tag')
        tab = None
        src = '种子'
        if tag and str(tid) in (tag.get('tab_map') or {}):
            tab = tag['tab_map'][str(tid)]
            src = '真表'
        if tab is None and str(tid) in _SEED_TAB_MAP:
            tab = _SEED_TAB_MAP[str(tid)]
        if tab is None:
            tab = {'typeId1': str(tid), 'mode': 1, 'sections': [],
                   'name': ''}
        secs = tab.get('sections') or []
        mode = tab.get('mode')
        _raw, vods = self._section_vods(secs)
        if vods and mode != 1:
            if pg_i == 1:
                return {'list': vods, 'page': 1, 'pagecount': 1,
                        'limit': 21, 'total': len(vods)}
            return {'list': [], 'page': pg_i, 'pagecount': 1,
                    'limit': 21, 'total': len(vods)}
        type_id1 = tab.get('typeId1') or str(tid)
        _hit = (_SHARED.get('cat_cache') or {}).get((str(tid), pg_i))
        if _hit and (time.time() - _hit[0] <= 180):
            return {'list': _hit[1], 'page': pg_i, 'pagecount': 999,
                    'limit': 21, 'total': _hit[2] or 999}
        if not self._session_valid():
            # 先催后台，再当场补一次握手（一步 ≤5s）：补上直接查；
            # 补不上出 K 卡报原因，不再让用户对着加载卡反复点。
            try:
                self._kick_warmup()
            except Exception:
                pass
            _c, _info = self._ensure_session_ex(5)
            if _c is None:
                hs_err = str((_info or {}).get('err') or '无')
                details = dict(getattr(self, '_diag_details', None) or {})
                full = ('分类诊断 tid=%s 表=%s mode=%s typeId1=%s\n'
                        '会话: 当场补握手失败 err=%s 预热err=%s' % (
                            tid, src, mode, type_id1, hs_err,
                            _SHARED.get('last_err') or '无'))
                cards = [
                    self._card(21, 'K1 表: %s' % src),
                    self._card(22, 'K2 类ID: %s' % type_id1),
                    self._card(23, 'K3 会话: 未拿到'),
                    self._card(24, 'K4 握手错: %s' % hs_err[:8]),
                    self._card(25, 'K5 条数: 0'),
                ]
                for c in cards:
                    details[c['vod_id']] = full
                self._diag_details = details
                return {'list': cards, 'page': pg_i, 'pagecount': 1,
                        'limit': 21, 'total': len(cards)}
        client = self.client
        code = msg = None
        total = None
        n = 0
        err = ''
        try:
            code, msg, page_data = client.category(
                type_id1, pg, extend or {}, timeout=5)
            lst = (page_data or {}).get('list') or []
            n = len(lst)
            total = (page_data or {}).get('total')
            if lst:
                safe = self._safe_list(lst)
                _SHARED.setdefault('cat_cache', {})[
                    (str(tid), pg_i)] = (time.time(), safe, total)
                return {'list': safe,
                        'page': pg_i, 'pagecount': 999,
                        'limit': 21, 'total': total or 999}
        except Exception as e:
            err = repr(e)[:80]
            self._note_call_fail()
        if code is not None and code != 200:
            self._note_call_fail(code)
        details = dict(getattr(self, '_diag_details', None) or {})
        full = ('分类诊断 tid=%s 表=%s mode=%s typeId1=%s\n'
                '会话: 有效（本轮已用缓存会话） 预热err=%s\n'
                'proto分类: code=%s msg=%s total=%s 条数=%d err=%s' % (
                    tid, src, mode, type_id1,
                    _SHARED.get('last_err') or '无',
                    code, msg or '无', total, n, err or '无'))
        cards = [
            self._card(21, 'K1 表: %s' % src),
            self._card(22, 'K2 类ID: %s' % type_id1),
            self._card(23, 'K3 会话: 已备好'),
            self._card(24, 'K4 分类码: %s' % (
                code if code is not None else '无')),
            self._card(25, 'K5 条数: %d' % n),
        ]
        for c in cards:
            details[c['vod_id']] = full
        self._diag_details = details
        return {'list': cards, 'page': pg_i, 'pagecount': 1,
                'limit': 21, 'total': len(cards)}
    def searchContent(self, key, quick=False, pg="1"):
        client = self._ensure_session(4)
        if client is None:
            return {'list': []}
        try:
            _code, _msg, page_data = client.search(key, timeout=5)
            return {'list': self._safe_list(page_data.get('list'))}
        except Exception:
            self._note_call_fail()
            return {'list': []}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        # home 降级短卡的点开全文（diag 编号 → 该步独立全文）：不走网络、不碰会话。
        vod_id0 = ids[0] if isinstance(ids, (list, tuple)) else ids
        diag = getattr(self, '_diag_details', None) or {}
        if isinstance(vod_id0, str) and vod_id0 in diag:
            return {'list': [{
                'vod_id': vod_id0,
                'vod_name': '诊断详情',
                'vod_pic': '',
                'vod_content': diag[vod_id0],
                'vod_play_from': '',
                'vod_play_url': '',
            }]}
        vod_id = ids[0] if isinstance(ids, (list, tuple)) else ids
        _dh = (_SHARED.get('det_cache') or {}).get(str(vod_id))
        if _dh and (time.time() - _dh[0] <= 180):
            return {'list': [_dh[1]]}
        client = self._ensure_session(4)
        if client is None:
            return {'list': []}
        try:
            _code, _msg, det = client.detail(vod_id, timeout=6)
            groups = {}
            order = []
            for v in det.get('videos') or []:
                src = v.get('source_cn') or '橘汁'
                if src not in groups:
                    groups[src] = []
                    order.append(src)
                path = v.get('path') or ''
                title = v.get('title') or ''
                if _MEDIA_RE.match(path):
                    ep_id = path
                else:
                    payload = json.dumps({'vodPlayFrom': v.get('source') or '', 'playUrl': path},
                                         ensure_ascii=False)
                    ep_id = base64.b64encode(payload.encode('utf-8')).decode()
                groups[src].append('%s$%s' % (title, ep_id))
            # 线路排序（用户 2026-11-28 定）：自建蓝光第一、自营蓝光
            # 第二、神话蓝光第三，其余不动。只是换顺序、不删任何线：
            # 剧没有这几条时，剩下的线照样全在，播放链接不会丢。
            def _pin_rank(s):
                if s.startswith('自建蓝光'):
                    return 0
                if s.startswith('自营蓝光'):
                    return 1
                if s.startswith('神话蓝光'):
                    return 2
                return 3
            order.sort(key=lambda s: (_pin_rank(s),
                                      -_quality_score(s)))
            vod = {
                'vod_id': str(det.get('id', vod_id)),
                'vod_name': det.get('name', ''),
                'vod_pic': det.get('pic', ''),
                'vod_year': str(det.get('year', '') or ''),
                'vod_area': det.get('area', ''),
                'vod_actor': det.get('actor', ''),
                'vod_director': det.get('director', ''),
                'vod_remarks': det.get('remark', ''),
                'vod_content': det.get('content', ''),
                'vod_play_from': '$$$'.join(order),
                'vod_play_url': '$$$'.join('#'.join(groups[s]) for s in order),
            }
            _SHARED.setdefault('det_cache', {})[str(vod_id)] = (
                time.time(), vod)
            self._prefetch_play(groups, order)
            return {'list': [vod]}
        except Exception:
            self._note_call_fail()
            return {'list': []}

    def _prefetch_play(self, groups, order):
        # 详情一回来就后台预解析第一条线（置顶的自建蓝光）第一集的
        # 播放地址：用户点播时 playerContent 直接命中缓存，省掉整个
        # 播放接口的等待。
        try:
            if not order:
                return
            first = (groups.get(order[0]) or [None])[0]
            if not first or '$' not in first:
                return
            ep_id = first.rsplit('$', 1)[1]
            if _MEDIA_RE.match(ep_id) or ep_id.startswith('http'):
                return
            client = self.client
            if client is None:
                return

            def _run():
                try:
                    payload = json.loads(
                        base64.b64decode(ep_id).decode('utf-8'))
                    _c, _m, res = client.play(
                        payload.get('vodPlayFrom', ''),
                        payload.get('playUrl', ''), timeout=8)
                    if res and res.get('url'):
                        _SHARED.setdefault('play_cache', {})[ep_id] = (
                            time.time(), res)
                except Exception:
                    pass

            _threading.Thread(target=_run, daemon=True).start()
        except Exception:
            pass

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=None):
        url = id or ''
        result = {'parse': 0, 'playUrl': '', 'url': url, 'header': {'User-Agent': UA}}
        if _MEDIA_RE.match(url) or url.startswith('http'):
            return result
        _ph = (_SHARED.get('play_cache') or {}).get(url)
        if _ph and (time.time() - _ph[0] <= 180):
            _res = _ph[1] or {}
            if _res.get('url'):
                result['url'] = _res['url']
            if _res.get('headers'):
                result['header'] = _res['headers']
            return result
        client = self._ensure_session(4)
        if client is None:
            return result
        try:
            payload = json.loads(base64.b64decode(url).decode('utf-8'))
            _code, _msg, res = client.play(payload.get('vodPlayFrom', ''), payload.get('playUrl', ''), timeout=6)
            if res.get('url'):
                result['url'] = res['url']
            if res.get('headers'):
                result['header'] = res['headers']
            return result
        except Exception:
            self._note_call_fail()
            return result

    def isVideoFormat(self, url):
        return bool(url) and bool(_MEDIA_RE.match(str(url)))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None


# ================= 🔧检测分类（站点自检） =================
# 打开站点时后台自跑一轮：域名 / 首页 / 分类 / 详情 / 播放，逐项结论放在
# 分类栏第一个「🔧检测」里，点开卡片看全文。结果只存内存，不落盘；
# 每步走源文件自带的请求与超时，自检失败不影响正常使用。
import threading as _ck_th
import socket as _ck_socket
from urllib.parse import urlsplit as _ck_urlsplit

_CK = {'started': False, 'done': False, 'items': [], 'home': None}


def _ck_start(sp):
    if not _CK['started']:
        _CK['started'] = True
        t = _ck_th.Thread(target=_ck_run, args=(sp,), daemon=True)
        _CK['thread'] = t
        t.start()


def _ck_add(name, ok, info):
    _CK['items'].append({'name': name, 'ok': ok, 'info': str(info)})


def _ck_hosts():
    hosts = []

    def _take(v):
        if isinstance(v, str) and v.startswith('http'):
            hosts.append(v)
        elif isinstance(v, (list, tuple)):
            for x in v:
                _take(x)
        elif isinstance(v, dict):
            for kk in ('host', 'url', 'api'):
                if kk in v:
                    _take(v.get(kk))

    for k, v in list(globals().items()):
        ku = str(k).upper()
        if 'HOST' in ku or 'DOMAIN' in ku or ku in ('BASE', 'BASE_URL'):
            _take(v)
        elif isinstance(v, dict) and isinstance(v.get('host'), str):
            _take(v.get('host'))
    seen = set()
    out = []
    for h in hosts:
        h = h.rstrip('/')
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out[:4]


def _ck_run(sp):
    try:
        hs = _ck_hosts()
        if hs:
            oks = []
            msgs = []
            for h in hs:
                sp2 = _ck_urlsplit(h)
                hn = sp2.hostname or ''
                pt = sp2.port or (443 if sp2.scheme == 'https' else 80)
                try:
                    _ck_socket.create_connection((hn, pt), timeout=6).close()
                    oks.append(True)
                    msgs.append('%s:%s → 通' % (hn, pt))
                except Exception as e:
                    oks.append(False)
                    msgs.append('%s:%s → %s: %s' % (hn, pt, type(e).__name__, e))
            _ck_add('域名检测', any(oks), '；'.join(msgs))
        else:
            _ck_add('域名检测', None, '未取到域名表，跳过（看下面几项）')
        home = None
        for _ in range(25):
            if _CK.get('home') is not None:
                home = _CK['home']
                break
            _ck_th.Event().wait(0.2)
        try:
            if home is None:
                home = _ck_orig_home(sp, False)
            ok = isinstance(home, dict) and bool(home.get('list') or home.get('class'))
            nc = len(home.get('class', [])) if isinstance(home, dict) else 0
            nl = len(home.get('list', [])) if isinstance(home, dict) else 0
            _ck_add('首页检测', ok, '分类 %s 个，首页片单 %s 条' % (nc, nl))
        except Exception as e:
            _ck_add('首页检测', False, '%s: %s' % (type(e).__name__, e))
        vod = None
        classes = []
        if isinstance(home, dict):
            classes = [c for c in home.get('class', [])
                       if str(c.get('type_id')) != '__check__']
        if classes:
            tid = str(classes[0].get('type_id'))
            try:
                cat = _ck_orig_cat(sp, tid, '1', False, {})
                lst = cat.get('list', []) if isinstance(cat, dict) else []
                if lst:
                    vod = lst[0]
                _ck_add('分类检测', bool(lst),
                        '分类「%s」第一页 %s 条' % (classes[0].get('type_name'), len(lst)))
            except Exception as e:
                _ck_add('分类检测', False, '%s: %s' % (type(e).__name__, e))
        else:
            _ck_add('分类检测', False, '首页没拿到分类表')
        det = None
        if globals().get('_CK_NO_DETAIL'):
            _ck_add('详情检测', None, '本站点开直接转全网搜索，没有详情页（设计如此）')
            det = 'skip'
        elif vod:
            try:
                d = _ck_orig_detail(sp, [vod.get('vod_id')])
                dl = d.get('list', []) if isinstance(d, dict) else []
                if dl:
                    det = dl[0]
                ok = bool(det) and bool(det.get('vod_play_url') or det.get('vod_play_from')
                                         or det.get('vod_name'))
                _ck_add('详情检测', ok,
                        '%s：线路 %s' % (vod.get('vod_name'),
                                        (det.get('vod_play_from') or '无') if det else '打不开'))
            except Exception as e:
                _ck_add('详情检测', False, '%s: %s' % (type(e).__name__, e))
        else:
            _ck_add('详情检测', False, '分类没拿到片子，跳过')
        if det == 'skip':
            _ck_add('播放检测', None, '本站不提供播放，跳过')
        elif isinstance(det, dict) and det.get('vod_play_url'):
            try:
                flags = str(det.get('vod_play_from') or '').split('$$$')
                groups = str(det.get('vod_play_url') or '').split('$$$')
                flag = flags[0] if flags else ''
                ep = groups[0].split('#')[0] if groups and groups[0] else ''
                epid = ep.split('$', 1)[1] if '$' in ep else ep
                pr = _ck_orig_player(sp, flag, epid, [])
                url = pr.get('url') if isinstance(pr, dict) else None
                _ck_add('播放检测', bool(url),
                        '线路「%s」取址：%s %s' % (flag, '成功' if url else '空',
                                                   str(url)[:80] if url else ''))
            except Exception as e:
                _ck_add('播放检测', False, '%s: %s' % (type(e).__name__, e))
        elif det:
            _ck_add('播放检测', None, '本站无播放线路（只做推荐/展示），跳过')
        else:
            _ck_add('播放检测', False, '详情没打开，跳过')
    except Exception as e:
        _ck_add('检测异常', False, '%s: %s' % (type(e).__name__, e))
    finally:
        _CK['done'] = True


_ck_orig_home = Spider.homeContent
_ck_orig_cat = Spider.categoryContent
_ck_orig_detail = Spider.detailContent
_ck_orig_player = Spider.playerContent
_ck_orig_init = Spider.init


def _ck_init(self, extend=''):
    res = _ck_orig_init(self, extend)
    _ck_start(self)
    return res


Spider.init = _ck_init


def _ck_home(self, filter=True):
    _ck_start(self)
    res = _ck_orig_home(self, filter)
    if _CK.get('home') is None and isinstance(res, dict):
        _CK['home'] = res
    if isinstance(res, dict) and isinstance(res.get('class'), list):
        cls = [c for c in res['class'] if str(c.get('type_id')) != '__check__']
        res['class'] = [{'type_id': '__check__', 'type_name': '🔧检测'}] + cls
    return res


Spider.homeContent = _ck_home


def _ck_cat(self, tid, pg='1', filter=False, extend=None):
    if str(tid) == '__check__':
        _ck_start(self)
        t = _CK.get('thread')
        if t is not None and t.is_alive():
            t.join(25)
        cards = []
        if not _CK['done']:
            cards.append({'vod_id': '__check_running__',
                          'vod_name': '⏳ 检测进行中…', 'vod_pic': '',
                          'vod_remarks': '还没跑完，稍后再进来看'})
        for i, it in enumerate(_CK['items']):
            mark = '✅' if it['ok'] is True else ('❌' if it['ok'] is False else '⚪')
            cards.append({'vod_id': '__check_%d' % i,
                          'vod_name': '%s %s' % (mark, it['name']),
                          'vod_pic': '', 'vod_remarks': it['info'][:60]})
        if _CK['done'] and not cards:
            cards.append({'vod_id': '__check_none__', 'vod_name': '⚪ 暂无结果',
                          'vod_pic': '', 'vod_remarks': ''})
        return {'list': cards, 'page': 1, 'pagecount': 1,
                'limit': len(cards), 'total': len(cards)}
    return _ck_orig_cat(self, tid, pg, filter, extend)


Spider.categoryContent = _ck_cat


def _ck_detail(self, ids):
    if ids and str(ids[0]).startswith('__check_'):
        idx = str(ids[0])
        if idx == '__check_running__':
            return {'list': [{'vod_id': idx, 'vod_name': '⏳ 检测进行中',
                              'vod_content': '检测还在后台跑，稍等一会儿再进「🔧检测」看。'}]}
        try:
            i = int(idx.rsplit('_', 1)[1])
            it = _CK['items'][i]
            mark = '✅ 通过' if it['ok'] is True else ('❌ 失败' if it['ok'] is False else '⚪ 跳过')
            return {'list': [{'vod_id': idx,
                              'vod_name': '%s：%s' % (it['name'], mark),
                              'vod_content': it['info']}]}
        except Exception:
            return {'list': [{'vod_id': idx, 'vod_name': '检测结果',
                              'vod_content': '结果已过期，重新打开站点再看。'}]}
    return _ck_orig_detail(self, ids)


Spider.detailContent = _ck_detail
