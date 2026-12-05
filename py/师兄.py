"""
@header({
  searchable: 1,
  filterable: 0,
  quickSearch: 1,
  title: '师兄',
  lang: 'hipy',
})
================================================================================
师兄 (大师兄影视) — AppV7 4.0.6 protocol spider, pure Python / stdlib only.
Implements the /v7/logs protocol directly against the app server using the
public 4.0.6 parameter set — no jar, no Aowu, no third-party packages:
AES-CBC and RSA (PKCS#8 parse + PKCS#1 v1.5) are implemented in-file.
All shell-facing methods return dicts (hipy dialect).
================================================================================
"""

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # local testing / shells that inject the base differently
    class _BaseSpider(object):
        pass


# --------------------------------------------------------------------------
# Pure-python AES (128-bit key schedule; CBC; PKCS#7)
# --------------------------------------------------------------------------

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
            ns[4 * c] = _gmul(a0, 2) ^ _gmul(a1, 3) ^ a2 ^ a3
            ns[4 * c + 1] = a0 ^ _gmul(a1, 2) ^ _gmul(a2, 3) ^ a3
            ns[4 * c + 2] = a0 ^ a1 ^ _gmul(a2, 2) ^ _gmul(a3, 3)
            ns[4 * c + 3] = _gmul(a0, 3) ^ a1 ^ a2 ^ _gmul(a3, 2)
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
            ns[4 * c] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            ns[4 * c + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            ns[4 * c + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            ns[4 * c + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
        s = ns
    s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
    s = [_INV_SBOX[b] for b in s]
    return bytes(s[i] ^ rk[i] for i in range(16))


def aes_cbc_encrypt(key, iv, data):
    rk = _aes_round_keys(key)
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    out = bytearray()
    prev = iv
    for off in range(0, len(data), 16):
        blk = bytes(data[off + i] ^ prev[i] for i in range(16))
        enc = _aes_encrypt_block(rk, blk)
        out += enc
        prev = enc
    return bytes(out)


def aes_cbc_decrypt(key, iv, data):
    rk = _aes_round_keys(key)
    out = bytearray()
    prev = iv
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        dec = _aes_decrypt_block(rk, blk)
        out += bytes(dec[i] ^ prev[i] for i in range(16))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and bytes(out[-pad:]) == bytes([pad]) * pad:
            del out[-pad:]
    return bytes(out)


# --------------------------------------------------------------------------
# Pure-python RSA: PKCS#8 DER parse + PKCS#1 v1.5 block decrypt (either key)
# --------------------------------------------------------------------------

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


def _der_ints(seq_content):
    ints = []
    pos = 0
    while pos < len(seq_content):
        tag, val, pos = _der_tlv(seq_content, pos)
        if tag == 0x02:
            ints.append(int.from_bytes(val, 'big'))
    return ints


def rsa_parse_key(b64_text):
    """Return (n, e, d) from a base64 PKCS#8 (or bare PKCS#1) private key."""
    der = base64.b64decode(''.join(str(b64_text).split()))
    tag, content, _ = _der_tlv(der, 0)
    if tag != 0x30:
        raise ValueError('bad der')
    # PKCS#8: SEQ(version, algSEQ, OCTET STRING(pkcs1)) | PKCS#1: SEQ(ints...)
    t0, _v0, p1 = _der_tlv(content, 0)
    if t0 == 0x02:
        # could be PKCS#1 directly, or PKCS#8 version int followed by alg seq
        t1, v1, _p2 = _der_tlv(content, p1)
        if t1 == 0x30:  # alg identifier -> PKCS#8, next is octet string
            _t2, octs, _p3 = _der_tlv(content, _p2)
            itag, icontent, _ = _der_tlv(octs, 0)
            if itag != 0x30:
                raise ValueError('bad pkcs1')
            ints = _der_ints(icontent)
        else:
            ints = _der_ints(content)
    else:
        raise ValueError('bad key format')
    # RSAPrivateKey: version, n, e, d, p, q, ...
    return ints[1], ints[2], ints[3]


def _rsa_unpad(em):
    if len(em) < 11 or em[0] != 0 or em[1] not in (1, 2):
        return None
    i = em.find(b'\x00', 2)
    if i < 0:
        return None
    return em[i + 1:]


def rsa_decrypt_any(text, n, e, d):
    """Decrypt an RSA blob (base64 or hex, possibly multi-block).

    Tries private-key decrypt first (what the live parse servers use),
    then public-key decrypt (the jar's variant). Returns bytes or b''.
    """
    raw = None
    t = ''.join(str(text).split())
    try:
        raw = bytes.fromhex(t)
    except Exception:
        raw = None
    if raw is None:
        try:
            raw = base64.b64decode(t + '=' * (-len(t) % 4))
        except Exception:
            try:
                raw = base64.urlsafe_b64decode(t + '=' * (-len(t) % 4))
            except Exception:
                return b''
    if not raw:
        return b''
    k = (n.bit_length() + 7) // 8
    if len(raw) % k != 0:
        # tolerate a leading/trailing noise byte mismatch by giving up
        return b''
    for exp in (d, e):
        if not exp:
            continue
        out = bytearray()
        ok = True
        for off in range(0, len(raw), k):
            c = int.from_bytes(raw[off:off + k], 'big')
            if c >= n:
                ok = False
                break
            em = pow(c, exp, n).to_bytes(k, 'big')
            part = _rsa_unpad(em)
            if part is None:
                ok = False
                break
            out += part
        if ok and out:
            return bytes(out)
    return b''


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _b64url_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def _b64_decode_any(text):
    t = ''.join(str(text).split())
    try:
        return base64.urlsafe_b64decode(t + '=' * (-len(t) % 4))
    except Exception:
        return base64.b64decode(t + '=' * (-len(t) % 4))


def _s(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'true' if v else 'false'
    return str(v)


def _truthy(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    return str(v).strip().lower() in ('true', '1')


_URL_SAFE = "-_.!~*'()"


def _url_encode(text):
    out = []
    for b in str(text).encode('utf-8'):
        ch = chr(b)
        if ch.isalnum() and ch.isascii() or ch in _URL_SAFE:
            out.append(ch)
        else:
            out.append('%%%02X' % b)
    return ''.join(out)


_VIDEO_EXT = ('.m3u8', '.mp4', '.mkv', '.mov', '.flv', '.avi', '.ts')

# Player-route table shared across instances (mirrors the jar's static map),
# filled by detailContent and consumed by playerContent.
_ROUTES = {}

_DEFAULT_EXT = {
    'host': 'http://app2.dsx.ac/ndsx.php',
    'version': '4.0.6',
    'version_number': '4006',
    'pk_id': 'com.qdsj.zxt.hzjc',
    'build_time': '1790053427039',
    'sign_md5': '56a4bb80bd67422e9c5b48f003d445c8',
    'apk_length': '59954699',
    'platform': '',
    'platform_version': 'TP1A.220624.014',
    'user_agent': 'Dart/3.11 (dart:io)',
    'private_key': 'MIICdgIBADANBgkqhkiG9w0BAQEFAASCAmAwggJcAgEAAoGBAO9omsi+ys7fmBH3w1d0DfvRAQlj0wLB1BI3Xsb9WSiu4lEc1Me+XubnzTxaQPCBbnuZURerRrO981n9GhsQkDcWmtW+X1mpCllOWt8bbnWwKPsHqemRFxncDWE/d0nA9yrZn6nLVy/J7DJ3cVJlIs9bNLArqEiR8KVrAf1PNSLXAgMBAAECgYBGPn3z2q8s5cP7uaOSHFYiBZ/1PlniXDa6JY7ked9YJX/35qqz9LJps6evRpf5OTDOiRyXAkUbZedqBu5K9KArSGVyxp/Vym4b0siEVeM8qq9Gbf74lHPH+L+X/NmXemydwZHR1lU9PiLJVMsh8o6aAazkB8ijZcsNMyYZUSH36QJBAPvHq511Uz45lx5BtVSZClcUnqPRFSmNnRdjATikDzFTObemnGJU3eL/7VIPWtjEj9LvGP/WyX6gyo1zKc8BRtUCQQDza9oFnSmMHPkvrll/zMxcy3FeOTW0hctBhdIMbBmjJJyhlfTmBOvxwm8I91F05ydkSZ1yLuLhAjLxbjqs2fD7AkB/KOHQvW+UTqu22ULGfiCNyFkyrSc9/EqphBQa0ijmJX1R9nCm7Ou/eLgYKK8eKW/l/WGn3IeZT4XdGJu185QdAkBthqmivQRktuSoP5qlllCdsCxiaPtxLoI2CTBpxnoCngab7g0zMiO3s/Sh5CYSo69lwHnHVrFe7M5fM2nTPHzhAkEAiJETUvYFwCVKNGTYMzUg7v3QblqYXB+IhzcU37sHZOn6a46V5eJDadavIvuEmoxJHWTybi+1ZkN7LeUUg4ylCw==',
}

_CLASSES = [
    {'type_id': '1', 'type_name': '电影'},
    {'type_id': '2', 'type_name': '电视剧'},
    {'type_id': '3', 'type_name': '综艺'},
    {'type_id': '4', 'type_name': '动漫'},
]


class Spider(_BaseSpider):

    def __init__(self):
        self.p = dict(_DEFAULT_EXT)
        self._aes_key = None
        self._rsa = None

    # -- shell lifecycle ---------------------------------------------------

    def getName(self):
        return '师兄'

    def init(self, extend=''):
        ext = None
        if isinstance(extend, dict):
            ext = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                ext = json.loads(extend)
            except Exception:
                try:
                    ext = json.loads(_b64_decode_any(extend).decode('utf-8'))
                except Exception:
                    ext = None
        if isinstance(ext, dict):
            for k in self.p:
                if k in ext and ext[k] is not None:
                    v = _s(ext[k])
                    if v or k == 'platform':
                        self.p[k] = v
        self._aes_key = None
        self._rsa = None

    def destroy(self):
        pass

    # -- transport ----------------------------------------------------------

    def _http(self, url, data=None, headers=None, timeout=20):
        req = urllib.request.Request(url, data=data, headers=headers or {},
                                     method='POST' if data is not None else 'GET')
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode('utf-8', 'replace')

    def _api_headers(self):
        p = self.p
        return {
            'User-Agent': p['user_agent'],
            'Content-Type': 'text/plain',
            'version': p['version'],
            'version-number': p['version_number'],
            'pk-id': p['pk_id'],
            'build-time': p['build_time'],
            'platform': p['platform'],
            'platform-version': p['platform_version'],
        }

    def _key(self):
        if self._aes_key is None:
            src = (self.p['build_time'] + '^~!@#[-' + self.p['pk_id']).encode('utf-8')
            self._aes_key = hashlib.md5(src).digest()
        return self._aes_key

    def _rsa_params(self):
        if self._rsa is None:
            try:
                self._rsa = rsa_parse_key(self.p['private_key'])
            except Exception:
                self._rsa = (0, 0, 0)
        return self._rsa

    def _decode_body(self, text):
        """Decode an API/parse response body to a JSON value (or raise)."""
        t = (text or '').strip()
        if not t:
            raise ValueError('empty body')
        if t[0] in '{[':
            return json.loads(t)
        # AES form: base64url(IV + ciphertext)
        try:
            blob = _b64_decode_any(t)
            if len(blob) > 16:
                pt = aes_cbc_decrypt(self._key(), blob[:16], blob[16:])
                return json.loads(pt.decode('utf-8'))
        except Exception:
            pass
        # RSA form (parse servers): base64/hex of PKCS#1 blocks
        n, e, d = self._rsa_params()
        if n:
            raw = rsa_decrypt_any(t, n, e, d)
            if raw:
                return json.loads(raw.decode('utf-8'))
        raise ValueError('undecodable body')

    def _api(self, method, data):
        payload_data = dict(data or {})
        payload_data['token'] = ''
        payload = {
            'method': method,
            'data': payload_data,
            'csrf': int(time.time() * 1000),
        }
        iv = os.urandom(16)
        ct = aes_cbc_encrypt(self._key(), iv,
                             json.dumps(payload, ensure_ascii=False).encode('utf-8'))
        body = _b64url_encode(iv + ct)
        text = self._http(self.p['host'] + '/v7/logs',
                          data=body.encode('utf-8'),
                          headers=self._api_headers(), timeout=25)
        obj = self._decode_body(text)
        if not isinstance(obj, dict) or _s(obj.get('code')) != '1':
            raise ValueError('api code=%s' % _s(obj.get('code')) if isinstance(obj, dict) else 'api bad resp')
        return obj

    # -- protocol mapping ---------------------------------------------------

    def _search_list(self, text, pg, tid=''):
        data = {'text': text, 'pg': int(pg)}
        if tid and str(tid).strip():
            data['tid'] = str(tid).strip()
        return self._api('search', data)

    @staticmethod
    def _vod_item(o):
        if not isinstance(o, dict):
            return None
        vid, name = _s(o.get('vod_id')), _s(o.get('vod_name'))
        if not vid or not name:
            return None
        remarks = _s(o.get('vod_remarks')) or _s(o.get('vod_year'))
        return {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': _s(o.get('vod_pic')),
            'vod_remarks': remarks,
        }

    @staticmethod
    def _result(lst, page=1, pagecount=1, limit=20, total=0):
        return {
            'code': 1, 'msg': 'success', 'page': int(page),
            'pagecount': int(pagecount), 'limit': int(limit),
            'total': int(total), 'list': lst,
        }

    @staticmethod
    def _empty_result():
        return Spider._result([], 1, 1, 20, 0)

    def _list_from_search(self, resp):
        out = []
        data = resp.get('data') if isinstance(resp, dict) else None
        if isinstance(data, list):
            for o in data:
                item = self._vod_item(o)
                if item:
                    out.append(item)
        return out

    # -- shell API ------------------------------------------------------------

    def homeContent(self, filter=True):
        return {'class': _CLASSES, 'filters': {}}

    def homeVideoContent(self):
        try:
            resp = self._search_list(' ', 1)
            lst = self._list_from_search(resp)
            return self._result(lst, 1, 1, len(lst), 0)
        except Exception:
            return self._empty_result()

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            resp = self._search_list(' ', pg, _s(tid).strip())
            lst = self._list_from_search(resp)
            return self._result(
                lst,
                resp.get('page', pg) or pg,
                resp.get('pagecount', 1) or 1,
                resp.get('limit', len(lst)) or len(lst),
                resp.get('total', 0) or 0,
            )
        except Exception:
            return self._empty_result()

    def searchContent(self, key, quick=False, pg='1'):
        try:
            resp = self._search_list(_s(key), pg)
            lst = self._list_from_search(resp)
            return self._result(lst, 1, 1, len(lst), 0)
        except Exception:
            return self._empty_result()

    def detailContent(self, ids):
        try:
            vid = ''
            if ids:
                vid = _s(ids[0]).strip()
            if not vid:
                return self._empty_result()
            resp = self._api('video_detail', {
                'id': vid,
                'sign_md5': self.p['sign_md5'],
                'apk_path': '',
                'apk_length': self.p['apk_length'],
            })
            data = resp.get('data') if isinstance(resp, dict) else None
            info = data.get('vod_info') if isinstance(data, dict) else None
            if not isinstance(info, dict) or not info:
                return self._empty_result()
            vod = {
                'vod_id': _s(info.get('vod_id')) or vid,
                'vod_name': _s(info.get('vod_name')),
                'vod_pic': _s(info.get('vod_pic')),
                'vod_remarks': _s(info.get('vod_remarks')) or _s(info.get('vod_state')),
                'vod_year': _s(info.get('vod_year')),
                'vod_area': _s(info.get('vod_area')),
                'vod_actor': _s(info.get('vod_actor')),
                'vod_director': _s(info.get('vod_director')),
                'vod_content': _s(info.get('vod_content')),
                'type_name': _s(info.get('vod_class')),
            }
            players = info.get('vod_url_with_player')
            if not isinstance(players, list):
                players = []
            froms, groups = [], []
            seen = {}
            for pl in players:
                if not isinstance(pl, dict):
                    continue
                code = _s(pl.get('code')) or _s(pl.get('name'))
                disp = _s(pl.get('name')).replace('$', '').replace('#', '').strip()
                if not disp:
                    disp = code
                if not disp:
                    disp = '线路'
                raw_url = _s(pl.get('url')) or _s(pl.get('urls'))
                if not raw_url:
                    continue
                episodes = []
                for seg in raw_url.split('#'):
                    idx = seg.find('$')
                    if idx >= 1:
                        nm, u = seg[:idx].strip(), seg[idx + 1:].strip()
                        if nm and u:
                            episodes.append('%s$%s' % (nm, u))
                if not episodes and raw_url.startswith('http'):
                    episodes.append('播放$' + raw_url)
                if not episodes:
                    continue
                if disp in seen:
                    seen[disp] += 1
                    route = '%s_%d' % (disp, seen[disp])
                else:
                    seen[disp] = 1
                    route = disp
                _ROUTES[route] = {
                    'code': code,
                    'parse_api': _s(pl.get('parse_api')),
                    'extra_parse_api': _s(pl.get('extra_parse_api')),
                    'parse_secret': _truthy(pl.get('parse_secret')),
                }
                froms.append(route)
                groups.append('#'.join(episodes))
            if not froms:
                return self._empty_result()
            vod['vod_play_from'] = '$$$'.join(froms)
            vod['vod_play_url'] = '$$$'.join(groups)
            return self._result([vod], 1, 1, 1, 1)
        except Exception:
            return self._empty_result()

    # -- play resolution ------------------------------------------------------

    @staticmethod
    def _extract_play_url(obj):
        if obj is None:
            return ''
        if isinstance(obj, str):
            return obj if obj.startswith('http') else ''
        if isinstance(obj, list):
            for item in obj:
                r = Spider._extract_play_url(item)
                if r:
                    return r
            return ''
        if isinstance(obj, dict):
            if 'code' in obj:
                try:
                    code = int(str(obj.get('code')).strip())
                except Exception:
                    code = -1
                if code not in (1, 200):
                    return ''
            url = _s(obj.get('url'))
            if url.startswith('http'):
                return url
            if 'data' in obj:
                return Spider._extract_play_url(obj.get('data'))
            return ''
        return ''

    def _resolve_via_parse(self, route, target):
        apis = []
        for cand in (route.get('parse_api', '') + '\n' + route.get('extra_parse_api', '')).split('\n'):
            cand = cand.strip()
            if cand.startswith('http') and cand not in apis:
                apis.append(cand)
            if len(apis) >= 3:
                break
        enc = _url_encode(target)
        for api in apis:
            full = api.replace('{url}', enc) if '{url}' in api else api + enc
            try:
                text = self._http(full, headers={'User-Agent': self.p['user_agent']}, timeout=12)
            except Exception:
                continue
            text = (text or '').strip()
            if not text:
                continue
            try:
                if text[0] in '{[':
                    r = self._extract_play_url(json.loads(text))
                elif text.startswith('http'):
                    r = text
                else:
                    r = self._extract_play_url(self._decode_body(text))
            except Exception:
                r = ''
            if r:
                return r
        return ''

    def playerContent(self, flag, id, vipFlags=None):
        target = _s(id).strip()
        resolved = ''
        route = _ROUTES.get(_s(flag))
        if route is not None and target:
            try:
                if route.get('parse_secret'):
                    resp = self._api('secret_parse_api_url', {
                        'url': target,
                        'player_code': route.get('code', ''),
                    })
                    resolved = self._extract_play_url(resp.get('data'))
                else:
                    resolved = self._resolve_via_parse(route, target)
            except Exception:
                resolved = ''
        final = resolved if (resolved or not self.isVideoFormat(target)) else target
        header = {}
        if final:
            header['User-Agent'] = self.p['user_agent']
            try:
                u = urllib.parse.urlparse(final)
                if u.scheme and u.netloc:
                    header['Referer'] = '%s://%s/' % (u.scheme, u.netloc)
            except Exception:
                pass
        return {'parse': 0, 'jx': 0, 'url': final, 'header': header}

    def isVideoFormat(self, url):
        if not url:
            return False
        u = str(url).lower()
        return any(ext in u for ext in _VIDEO_EXT)

    def manualVideoCheck(self):
        return False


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
