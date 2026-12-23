# -*- coding: utf-8 -*-
# 咕噜模块：协议客户端(握手/boot/目录/现签)与纯标准库密码学。
# 本地直播服务(18977)、合并名单、目录状态/预热/预签在豆瓣调度主页，
# 本文件只管协议，坏了只换这个文件。接口：protocol(timeout)。
import base64
import hashlib
import hmac
import re
import threading as _mg_threading
import time
import urllib.error
import urllib.request
import secrets as _gl_secrets
import zlib as _gl_zlib
import gzip as _gl_gzip

_GL_API_URL = "http://103.45.132.22:19987/app/bn/v2"
_GL_HOST = "http://103.45.132.22:19987"
_GL_UA = "Dart/3.10 (dart:io)"
_GL_APP_VERSION = "2.3.0"
# 服务器按声明版本鉴权，旧版会被停用（2.1.3、2.2.5 先后中招）。
# boot 响应 config 里带当前最新版，boot 后自动采纳跟随；
# 采纳的版本若被拒，按 config 候选队列逐个退回重试。
_GL_BUILD_NUMBER = "20109"
_GL_APP_SIGNATURE = "32E0AB4FF93A29CE0E6F0BFB01F2F1B788E76262731F3F30F509CB822428ED58"
_GL_DEVICE_BUILD = "pangu-build-component-system-513739-s9vkd-rlxnj-p3rhm"
_GL_GUARD_MARKERS = ("__v99_", "glgl.tv", "111.170.58.215", "shu.jpg")
_GL_FALLBACK_PARSERS = {
    28: {"name": "咕噜咕噜", "url": "http://111.170.58.215:5499/api.php?id=",
         "mode": "json", "result_key": "url", "server": False},
}



def _gl_varint(value):
    if value < 0:
        raise ValueError("negative protobuf varint")
    output = bytearray()
    while value >= 0x80:
        output.append((value & 0x7F) | 0x80)
        value >>= 7
    output.append(value)
    return bytes(output)


def _gl_field_bytes(number, value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return _gl_varint((number << 3) | 2) + _gl_varint(len(value)) + value


def _gl_field_varint(number, value):
    return _gl_varint(number << 3) + _gl_varint(value)


def _gl_read_varint(data, position):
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


def _gl_parse_fields(data):
    fields = []
    position = 0
    while position < len(data):
        key, position = _gl_read_varint(data, position)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise ValueError("invalid protobuf field zero")
        if wire == 0:
            value, position = _gl_read_varint(data, position)
        elif wire == 1:
            value = data[position:position + 8]
            position += 8
        elif wire == 2:
            size, position = _gl_read_varint(data, position)
            value = data[position:position + size]
            position += size
        elif wire == 5:
            value = data[position:position + 4]
            position += 4
        else:
            raise ValueError("unsupported protobuf wire type %d" % wire)
        if position > len(data):
            raise ValueError("truncated protobuf field")
        fields.append((number, wire, value))
    return fields


def _gl_field_values(data, number, wire=None):
    return [v for n, w, v in _gl_parse_fields(data)
            if n == number and (wire is None or w == wire)]


def _gl_field_value(data, number, default=None, wire=None):
    values = _gl_field_values(data, number, wire)
    return values[-1] if values else default


def _gl_text(value, default=""):
    if not isinstance(value, bytes):
        return value
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return default


def _gl_packed_varints(data):
    values = []
    position = 0
    while position < len(data):
        value, position = _gl_read_varint(data, position)
        values.append(value)
    return values


def _gl_raw_deflate(data):
    compressor = _gl_zlib.compressobj(level=9, method=_gl_zlib.DEFLATED, wbits=-15,
                                  memLevel=8, strategy=_gl_zlib.Z_RLE)
    return compressor.compress(data) + compressor.flush()


# ============ 纯标准库密码学 ============

def _gl_xtime(a):
    b = a << 1
    if b & 0x100:
        b ^= 0x11B
    return b & 0xFF


def _gl_gf256_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return result


def _gl_build_aes_tables():
    exp = [0] * 256
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x = _gl_gf256_mul(x, 0x03)
    sbox = [0] * 256
    inv_sbox = [0] * 256
    for i in range(256):
        inv = 0 if i == 0 else exp[(255 - log[i]) % 255]
        t = inv
        s = inv
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            t ^= s
        sbox[i] = t ^ 0x63
        inv_sbox[sbox[i]] = i
    return bytes(sbox), bytes(inv_sbox)


_GL_SBOX, _GL_INV_SBOX = _gl_build_aes_tables()


def _gl_expand_key(key):
    rcon = 1
    words = [list(key[i:i + 4]) for i in range(0, 32, 4)]
    while len(words) < 60:
        temp = words[-1][:]
        if len(words) % 8 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_GL_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _gl_xtime(rcon)
        elif len(words) % 8 == 4:
            temp = [_GL_SBOX[b] for b in temp]
        words.append([words[-8][i] ^ temp[i] for i in range(4)])
    return [sum((words[i:i + 4]), []) for i in range(0, 60, 4)]


def _gl_shift_rows(state, encrypt=True):
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            out[r + 4 * c] = state[r + 4 * ((c + (r if encrypt else -r)) % 4)]
    return out


def _gl_mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        t = a ^ b ^ d ^ e
        out[0 + 4 * c] = a ^ t ^ _gl_xtime(a ^ b)
        out[1 + 4 * c] = b ^ t ^ _gl_xtime(b ^ d)
        out[2 + 4 * c] = d ^ t ^ _gl_xtime(d ^ e)
        out[3 + 4 * c] = e ^ t ^ _gl_xtime(e ^ a)
    return out


def _gl_mul9(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ x


def _gl_mul11(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(x) ^ x


def _gl_mul13(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(_gl_xtime(x)) ^ x


def _gl_mul14(x):
    return _gl_xtime(_gl_xtime(_gl_xtime(x))) ^ _gl_xtime(_gl_xtime(x)) ^ _gl_xtime(x)


def _gl_inv_mix_columns(state):
    out = state[:]
    for c in range(4):
        a = out[0 + 4 * c]
        b = out[1 + 4 * c]
        d = out[2 + 4 * c]
        e = out[3 + 4 * c]
        out[0 + 4 * c] = _gl_mul14(a) ^ _gl_mul11(b) ^ _gl_mul13(d) ^ _gl_mul9(e)
        out[1 + 4 * c] = _gl_mul9(a) ^ _gl_mul14(b) ^ _gl_mul11(d) ^ _gl_mul13(e)
        out[2 + 4 * c] = _gl_mul13(a) ^ _gl_mul9(b) ^ _gl_mul14(d) ^ _gl_mul11(e)
        out[3 + 4 * c] = _gl_mul11(a) ^ _gl_mul13(b) ^ _gl_mul9(d) ^ _gl_mul14(e)
    return out


def _gl_aes_encrypt_block(block, round_keys):
    state = [s ^ k for s, k in zip(block, round_keys[0])]
    for r in range(1, 14):
        state = [_GL_SBOX[b] for b in state]
        state = _gl_shift_rows(state, True)
        state = _gl_mix_columns(state)
        state = [s ^ k for s, k in zip(state, round_keys[r])]
    state = [_GL_SBOX[b] for b in state]
    state = _gl_shift_rows(state, True)
    return bytes([s ^ k for s, k in zip(state, round_keys[14])])


def _gl_aes_decrypt_block(block, round_keys):
    state = [s ^ k for s, k in zip(block, round_keys[14])]
    for r in range(13, 0, -1):
        state = _gl_shift_rows(state, False)
        state = [_GL_INV_SBOX[b] for b in state]
        state = [s ^ k for s, k in zip(state, round_keys[r])]
        state = _gl_inv_mix_columns(state)
    state = _gl_shift_rows(state, False)
    state = [_GL_INV_SBOX[b] for b in state]
    return bytes([s ^ k for s, k in zip(state, round_keys[0])])


def _gl_pkcs7_pad(data):
    size = 16 - (len(data) % 16)
    return data + bytes([size] * size)


def _gl_pkcs7_unpad(data):
    if not data:
        raise ValueError("empty plaintext")
    size = data[-1]
    if size < 1 or size > 16 or data[-size:] != bytes([size] * size):
        raise ValueError("invalid PKCS7 padding")
    return data[:-size]


def _gl_aes256_cbc_encrypt(key, iv, data):
    round_keys = _gl_expand_key(key)
    previous = iv
    out = bytearray()
    data = _gl_pkcs7_pad(data)
    for i in range(0, len(data), 16):
        block = bytes(b ^ p for b, p in zip(data[i:i + 16], previous))
        enc = _gl_aes_encrypt_block(block, round_keys)
        out += enc
        previous = enc
    return bytes(out)


def _gl_aes256_cbc_decrypt(key, iv, data):
    round_keys = _gl_expand_key(key)
    previous = iv
    out = bytearray()
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        dec = _gl_aes_decrypt_block(block, round_keys)
        out += bytes(b ^ p for b, p in zip(dec, previous))
        previous = block
    return _gl_pkcs7_unpad(bytes(out))


_GL_GCM_REDUCTION = 0xE1000000000000000000000000000000


def _gl_ghash_mul(x, y):
    z = 0
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= y
        if y & 1:
            y = (y >> 1) ^ _GL_GCM_REDUCTION
        else:
            y >>= 1
    return z


def _gl_ghash(h, aad, ciphertext):
    y = 0
    for i in range(0, len(aad), 16):
        block = int.from_bytes(aad[i:i + 16].ljust(16, b"\x00"), "big")
        y = _gl_ghash_mul(y ^ block, h)
    for i in range(0, len(ciphertext), 16):
        block = int.from_bytes(ciphertext[i:i + 16].ljust(16, b"\x00"), "big")
        y = _gl_ghash_mul(y ^ block, h)
    lengths = (len(aad) * 8).to_bytes(8, "big") + (len(ciphertext) * 8).to_bytes(8, "big")
    return _gl_ghash_mul(y ^ int.from_bytes(lengths, "big"), h)


def _gl_aes256_gcm_encrypt(key, nonce, data, aad=b""):
    round_keys = _gl_expand_key(key)
    h = int.from_bytes(_gl_aes_encrypt_block(b"\x00" * 16, round_keys), "big")
    j0 = nonce + b"\x00\x00\x00\x01"
    counter = int.from_bytes(j0, "big")
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        keystream = _gl_aes_encrypt_block(counter.to_bytes(16, "big"), round_keys)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, keystream))
    ciphertext = bytes(out)
    s = _gl_ghash(h, aad, ciphertext)
    tag_block = _gl_aes_encrypt_block(j0, round_keys)
    tag = (s ^ int.from_bytes(tag_block, "big")).to_bytes(16, "big")[:16]
    return ciphertext, tag


def _gl_aes256_gcm_decrypt(key, nonce, data, tag, aad=b""):
    round_keys = _gl_expand_key(key)
    h = int.from_bytes(_gl_aes_encrypt_block(b"\x00" * 16, round_keys), "big")
    j0 = nonce + b"\x00\x00\x00\x01"
    s = _gl_ghash(h, aad, data)
    tag_block = _gl_aes_encrypt_block(j0, round_keys)
    expected = (s ^ int.from_bytes(tag_block, "big")).to_bytes(16, "big")[:16]
    if not hmac.compare_digest(expected, tag):
        raise ValueError("GCM tag mismatch")
    counter = int.from_bytes(j0, "big")
    out = bytearray()
    for i in range(0, len(data), 16):
        counter += 1
        keystream = _gl_aes_encrypt_block(counter.to_bytes(16, "big"), round_keys)
        chunk = data[i:i + 16]
        out += bytes(b ^ k for b, k in zip(chunk, keystream))
    return bytes(out)


# P-256 (secp256r1) 椭圆曲线

_gl_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_gl_P256_A = _gl_P256_P - 3
_gl_P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_gl_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_gl_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _gl_modinv(a, m):
    if m == 1:
        return 0
    t, newt = 0, 1
    r, newr = m, a % m
    while newr:
        q = r // newr
        t, newt = newt, t - q * newt
        r, newr = newr, r - q * newr
    if r != 1:
        raise ValueError("no modular inverse")
    return t % m


def _gl_p256_double(point):
    if point is None:
        return None
    x, y = point
    if y == 0:
        return None
    lam = (3 * x * x + _gl_P256_A) * _gl_modinv(2 * y, _gl_P256_P) % _gl_P256_P
    x3 = (lam * lam - 2 * x) % _gl_P256_P
    y3 = (lam * (x - x3) - y) % _gl_P256_P
    return (x3, y3)


def _gl_p256_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % _gl_P256_P == 0:
            return None
        return _gl_p256_double(p1)
    lam = (y2 - y1) * _gl_modinv(x2 - x1, _gl_P256_P) % _gl_P256_P
    x3 = (lam * lam - x1 - x2) % _gl_P256_P
    y3 = (lam * (x1 - x3) - y1) % _gl_P256_P
    return (x3, y3)


def _gl_p256_mul(k, point):
    result = None
    addend = point
    while k:
        if k & 1:
            result = _gl_p256_add(result, addend)
        addend = _gl_p256_double(addend)
        k >>= 1
    return result


def _gl_p256_ecdh_x(private_d, server_point):
    shared = _gl_p256_mul(private_d, server_point)
    if shared is None:
        raise ValueError("ECDH point at infinity")
    return shared[0].to_bytes(32, "big")


def _gl_sec1_export_public(point):
    return b"\x04" + point[0].to_bytes(32, "big") + point[1].to_bytes(32, "big")


def _gl_sec1_import_public(data):
    raw = bytes(data or b"")
    if len(raw) == 65 and raw[0] == 4:
        x = int.from_bytes(raw[1:33], "big")
        y = int.from_bytes(raw[33:65], "big")
        return (x, y)
    if len(raw) == 33 and raw[0] in (2, 3):
        x = int.from_bytes(raw[1:], "big")
        y2 = (pow(x, 3, _gl_P256_P) - 3 * x + _gl_P256_B) % _gl_P256_P
        y = pow(y2, (_gl_P256_P + 1) // 4, _gl_P256_P)
        if (y * y) % _gl_P256_P != y2:
            raise ValueError("point not on curve")
        if (y & 1) != (raw[0] & 1):
            y = _gl_P256_P - y
        return (x, y)
    raise ValueError("invalid P-256 SEC1 public key")


def _gl_derive_key(session_id, shared_x):
    prk = hmac.new(session_id.encode("ascii"), shared_x, hashlib.sha256).digest()
    return hmac.new(prk, b"v2-session\x01", hashlib.sha256).digest()


# ============ HTTP（纯 urllib） ============

def _gl_http_post(url, body, headers, timeout=30):
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        raise RuntimeError("HTTP %s: %s" % (error.code, error.read(200)))
    except urllib.error.URLError as error:
        raise RuntimeError("request failed: %s" % (error.reason,))
    content = response.read()
    encoding = response.headers.get("Content-Encoding", "")
    if "gzip" in encoding.lower() or content[:2] == b"\x1f\x8b":
        try:
            content = _gl_gzip.decompress(content)
        except Exception:
            pass
    return content


def _gl_http_get(url, headers, timeout=30):
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return error.code, error.read(200)
    except urllib.error.URLError as error:
        raise RuntimeError("request failed: %s" % (error.reason,))
    content = response.read()
    encoding = response.headers.get("Content-Encoding", "")
    if "gzip" in encoding.lower() or content[:2] == b"\x1f\x8b":
        try:
            content = _gl_gzip.decompress(content)
        except Exception:
            pass
    return response.status, content


# ============ 协议客户端 ============

class _GlProtocol:
    def __init__(self, timeout=60):
        self.timeout = timeout
        self.session_id = ""
        self.session_key = b""
        self.device_id = _gl_secrets.token_hex(8)
        self.request_id = 0
        self.players = {}
        self.parsers = {}
        self.last_detail_error = ""
        self.app_version = _GL_APP_VERSION
        self._version_queue = []
        self._version_adopted = False
        self.lock = _mg_threading.RLock()

    def _post(self, body, header_name, header_value, extra_headers=None):
        headers = {
            "User-Agent": _GL_UA, header_name: header_value,
            "Content-Type": "application/x-protobuf", "Accept-Encoding": "gzip",
            "Content-Length": str(len(body)), "Host": "103.45.132.22:19987",
        }
        if extra_headers:
            headers.update(extra_headers)
        return _gl_http_post(_GL_API_URL, body, headers, self.timeout)

    def handshake(self):
        private_d = int.from_bytes(_gl_secrets.token_bytes(32), "big") % (_gl_P256_N - 1) + 1
        public_point = _gl_p256_mul(private_d, _gl_P256_G)
        public_key = _gl_sec1_export_public(public_point)
        capabilities = _gl_field_varint(1, 1) + _gl_field_varint(2, 0) + _gl_field_varint(3, 1)
        request = (_gl_field_bytes(1, public_key) + _gl_field_bytes(2, b"1.0.0")
                   + _gl_field_bytes(3, capabilities))
        handshake_key = _gl_secrets.token_hex(16)
        iv = _gl_secrets.token_bytes(16)
        encrypted = base64.b64encode(
            iv + _gl_aes256_cbc_encrypt(handshake_key.encode("ascii"), iv,
                                     _gl_zlib.compress(request, 4)))
        content = self._post(encrypted, "x-handshake-key", handshake_key)
        raw = base64.b64decode(content)
        response_cipher_key = handshake_key.encode("ascii")
        plain = _gl_zlib.decompress(
            _gl_aes256_cbc_decrypt(response_cipher_key, raw[:16], raw[16:]))
        session_id = _gl_field_value(plain, 1, wire=2)
        server_public = _gl_field_value(plain, 2, wire=2)
        if not session_id or not server_public:
            raise RuntimeError("invalid handshake response")
        self.session_id = session_id.decode("ascii")
        server_point = _gl_sec1_import_public(server_public)
        shared_x = _gl_p256_ecdh_x(private_d, server_point)
        self.session_key = _gl_derive_key(self.session_id, shared_x)
        self.request_id = 0

    def _encrypt(self, data):
        nonce = _gl_secrets.token_bytes(12)
        ciphertext, tag = _gl_aes256_gcm_encrypt(self.session_key, nonce, _gl_raw_deflate(data))
        return nonce + ciphertext + tag

    def _decrypt(self, data):
        if len(data) < 28:
            raise ValueError("invalid GCM payload")
        nonce = data[:12]
        ciphertext = data[12:-16]
        tag = data[-16:]
        compressed = _gl_aes256_gcm_decrypt(self.session_key, nonce, ciphertext, tag)
        return _gl_zlib.decompress(compressed, -15)

    def request(self, method, payload=b"", scope=3, extra_headers=None):
        try:
            return self._request_once(method, payload, scope, extra_headers)
        except RuntimeError as error:
            message = str(error)
            if ("版本已停用" not in message and "未登记" not in message) \
                    or not self._version_queue:
                raise
            self.app_version = self._version_queue.pop(0)
            self._version_adopted = True
            self.reset_session()
            self.handshake()
            self.boot()
            return self._request_once(method, payload, scope, extra_headers)

    def _request_once(self, method, payload=b"", scope=3, extra_headers=None):
        with self.lock:
            if not self.session_id:
                self.handshake()
            self.request_id += 1
            request_id = self.request_id
            core = (_gl_field_varint(1, request_id) + _gl_field_varint(2, scope)
                    + _gl_field_varint(3, method) + _gl_field_bytes(4, self.device_id)
                    + _gl_field_bytes(5, b"") + _gl_field_bytes(6, payload)
                    + _gl_field_varint(7, int(time.time() * 1000)))
            body = _gl_field_varint(1, request_id) + _gl_field_bytes(2, self._encrypt(core))
            content = self._post(body, "x-session-id", self.session_id,
                                 extra_headers=extra_headers)
            encrypted = _gl_field_value(content, 2, wire=2)
            if encrypted is None:
                error = _gl_text(_gl_field_value(content, 3, b"", wire=2))
                raise RuntimeError(error or "server rejected request")
            plain = self._decrypt(encrypted)
            status = _gl_text(_gl_field_value(plain, 3, b"", wire=2))
            if status and status not in ("ok", "success"):
                raise RuntimeError(status)
            return plain

    def boot(self):
        now_us = int(time.time() * 1_000_000)
        app = (_gl_field_bytes(1, "咕噜咕噜") + _gl_field_bytes(2, self.app_version)
               + _gl_field_bytes(3, b"com.hehefankuai.app") + _gl_field_bytes(4, _GL_APP_SIGNATURE)
               + _gl_field_bytes(5, _GL_BUILD_NUMBER) + _gl_field_varint(6, now_us)
               + _gl_field_varint(7, now_us))
        device = (_gl_field_bytes(1, self.device_id) + _gl_field_varint(2, 1)
                  + _gl_field_bytes(3, b"15") + _gl_field_bytes(4, b"Redmi K50 Ultra")
                  + _gl_field_bytes(5, b"Redmi/diting/diting:15/AQ3A.240912.001/OS2.0.215.0.VOACNXM:user/release-keys")
                  + _gl_field_bytes(6, b"Redmi") + _gl_field_bytes(7, b"qcom")
                  + _gl_field_varint(8, 0) + _gl_field_bytes(9, b"unknown")
                  + _gl_field_bytes(10, _GL_DEVICE_BUILD) + _gl_field_varint(11, 0)
                  + _gl_field_varint(12, 35))
        payload = (_gl_field_bytes(1, b"v2") + _gl_field_bytes(2, b"android")
                   + _gl_field_bytes(3, b"gulu") + _gl_field_bytes(4, app)
                   + _gl_field_bytes(5, device))
        response = self.request(0, payload, scope=1)
        config = _gl_field_value(response, 4, b"", wire=2)
        players = {}
        for item in _gl_field_values(config, 4, wire=2):
            code = _gl_text(_gl_field_value(item, 3, b"", wire=2))
            if not code:
                continue
            parser_ids = []
            for packed in _gl_field_values(item, 8, wire=2):
                parser_ids.extend(_gl_packed_varints(packed))
            players[code] = {"id": _gl_field_value(item, 1, 0, wire=0),
                             "name": _gl_text(_gl_field_value(item, 4, b"", wire=2)),
                             "parser_ids": parser_ids}
        parsers = {}
        for item in _gl_field_values(config, 7, wire=2):
            parser_id = _gl_field_value(item, 1, 0, wire=0)
            if parser_id:
                parsers[parser_id] = {
                    "name": _gl_text(_gl_field_value(item, 2, b"", wire=2)),
                    "url": _gl_text(_gl_field_value(item, 3, b"", wire=2)),
                    "mode": _gl_text(_gl_field_value(item, 4, b"", wire=2)),
                    "result_key": _gl_text(_gl_field_value(item, 10, b"url", wire=2)),
                    "server": bool(_gl_field_value(item, 20, 0, wire=0))}
        self.players = players
        self.parsers = parsers
        self._adopt_latest_version(config)

    @staticmethod
    def _version_key(version):
        try:
            return tuple(int(x) for x in str(version).split("."))
        except ValueError:
            return (0,)

    def _adopt_latest_version(self, config):
        """boot 响应 config 的子消息里带版本信息（field3=版本串，field4=版本码），
        取最大者；比当前声明新则采纳并同会话 re-boot 一次，免得下次停用又无数据。"""
        if self._version_adopted:
            return
        candidates = []
        for _n, _w, sub in _gl_parse_fields(config):
            if _w != 2:
                continue
            try:
                ver = _gl_text(_gl_field_value(sub, 3, b"", wire=2))
                code = _gl_field_value(sub, 4, None, wire=0)
            except Exception:
                continue
            if code is not None and re.fullmatch(r"\d+\.\d+\.\d+", ver or ""):
                candidates.append(ver)
        if not candidates:
            return
        queue = sorted(set(candidates), key=self._version_key, reverse=True)
        if self.app_version not in queue:
            queue.append(self.app_version)
        latest = queue[0]
        self._version_queue = [v for v in queue if v != latest]
        if self._version_key(latest) > self._version_key(self.app_version):
            self.app_version = latest
            self._version_adopted = True
            self.boot()

    def search(self, keyword, page=1, limit=21, category_id="", genre="", area="",
               sort="vod_hits_month", year="", lang=""):
        sort = str(sort or "vod_hits_month")
        filters = _gl_field_bytes(18, sort.encode("utf-8")) + _gl_field_varint(19, 1)
        category_id = str(category_id or "").strip()
        if category_id:
            filters += _gl_field_bytes(3, category_id) + _gl_field_bytes(4, category_id)
        genre = str(genre or "").strip()
        if genre:
            filters += _gl_field_bytes(8, genre)
        area = str(area or "").strip()
        if area:
            filters += _gl_field_bytes(6, area)
        year = str(year or "").strip()
        if year:
            filters += _gl_field_bytes(12, year.encode("utf-8"))
        lang = str(lang or "").strip()
        if lang:
            filters += _gl_field_bytes(7, lang.encode("utf-8"))
        payload = (_gl_field_bytes(1, keyword) + _gl_field_varint(2, int(page))
                   + _gl_field_varint(3, int(limit)) + _gl_field_bytes(5, filters))
        response = self.request(61, payload)
        data = _gl_field_value(response, 4, b"", wire=2)
        videos = []
        for message in _gl_field_values(data, 1, wire=2):
            videos.append({
                "vod_id": str(_gl_field_value(message, 1, 0, wire=0)),
                "vod_name": _gl_text(_gl_field_value(message, 3, b"", wire=2)),
                "vod_pic": _gl_text(_gl_field_value(message, 6, b"", wire=2)),
                "vod_remarks": _gl_text(_gl_field_value(message, 11, b"", wire=2)),
            })
        page_info = _gl_field_value(data, 2, b"", wire=2)
        return {"videos": videos,
                "page": _gl_field_value(page_info, 1, int(page), wire=0),
                "pagecount": _gl_field_value(page_info, 3, 1, wire=0),
                "limit": _gl_field_value(page_info, 2, int(limit), wire=0),
                "total": _gl_field_value(page_info, 4, len(videos), wire=0)}

    def detail(self, vod_id):
        self.last_detail_error = ""
        payload = (_gl_field_varint(1, int(vod_id)) + _gl_field_bytes(3, self.app_version)
                   + _gl_field_bytes(4, b"1") + _gl_field_varint(5, 1))
        response = self.request(62, payload,
                                extra_headers={"x-player-page-protection": "1"})
        data = _gl_field_value(response, 4, b"", wire=2)
        name = _gl_text(_gl_field_value(data, 5, b"", wire=2))
        guard_text = " ".join(
            [_gl_text(_gl_field_value(data, field, b"", wire=2)) for field in (5, 13, 21)]
            + [_gl_text(_gl_field_value(source, 1, b"", wire=2))
               for source in _gl_field_values(data, 75, wire=2)]).lower()
        if any(marker in guard_text for marker in _GL_GUARD_MARKERS):
            self.last_detail_error = "server_version_guard"
            return None
        if not name or name.startswith("最新版本下载地址") or _gl_field_value(data, 1, 0, wire=0) == 0:
            self.last_detail_error = "invalid_detail"
            return None
        sources = []
        for source in _gl_field_values(data, 75, wire=2):
            code = _gl_text(_gl_field_value(source, 1, b"", wire=2))
            if not code or code.startswith("__v99_"):
                continue
            config = self.players.get(code, {})
            episodes = []
            for episode in _gl_field_values(source, 2, wire=2):
                episode_id = _gl_text(_gl_field_value(episode, 3, b"", wire=2))
                if not episode_id:
                    continue
                episodes.append({
                    "index": _gl_field_value(episode, 1, len(episodes) + 1, wire=0),
                    "id": episode_id,
                    "name": _gl_text(_gl_field_value(episode, 4, b"", wire=2)) or "第%d集" % (len(episodes) + 1)})
            if episodes:
                sources.append({"code": code,
                                "name": config.get("name", code),
                                "parser_id": (config.get("parser_ids") or [0])[0],
                                "episodes": episodes})
        return {"id": str(_gl_field_value(data, 1, vod_id, wire=0)),
                "actor": ",".join(t for t in (_gl_text(v) for v in _gl_field_values(data, 17, wire=2)) if t),
                "director": _gl_text(_gl_field_value(data, 18, b"", wire=2)),
                "name": name, "pic": _gl_text(_gl_field_value(data, 13, b"", wire=2)),
                "remarks": _gl_text(_gl_field_value(data, 22, b"", wire=2)),
                "content": _gl_text(_gl_field_value(data, 21, b"", wire=2)),
                "area": _gl_text(_gl_field_value(data, 28, b"", wire=2)),
                "year": _gl_text(_gl_field_value(data, 30, b"", wire=2)),
                "sources": sources}

    def play(self, parser_id, play_id):
        payload = _gl_field_varint(1, int(parser_id)) + _gl_field_bytes(2, play_id)
        response = self.request(69, payload)
        data = _gl_field_value(response, 4, b"", wire=2)
        return _gl_text(_gl_field_value(data, 2, b"", wire=2))

    def reset_session(self):
        self.session_id = ""
        self.session_key = b""
        self.request_id = 0


def protocol(timeout=60):
    return _GlProtocol(timeout=timeout)


def aes128_cbc_decrypt(key, iv, data):
    # 供主页锋彩备胎解密借用本模块 AES 表，不再跨文件借内部名
    rcon = 1
    words = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    while len(words) < 44:
        temp = words[-1][:]
        if len(words) % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_GL_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _gl_xtime(rcon)
        words.append([words[-4][i] ^ temp[i] for i in range(4)])
    round_keys = [sum(words[i:i + 4], []) for i in range(0, 44, 4)]
    previous = iv
    out = bytearray()
    for i in range(0, len(data) - 15, 16):
        block = data[i:i + 16]
        state = [b ^ k for b, k in zip(block, round_keys[10])]
        for r in range(9, 0, -1):
            state = _gl_shift_rows(state, False)
            state = [_GL_INV_SBOX[b] for b in state]
            state = [b ^ k for b, k in zip(state, round_keys[r])]
            state = _gl_inv_mix_columns(state)
        state = _gl_shift_rows(state, False)
        state = [_GL_INV_SBOX[b] for b in state]
        dec = bytes(b ^ k for b, k in zip(state, round_keys[0]))
        out += bytes(b ^ p for b, p in zip(dec, previous))
        previous = block
    return _gl_pkcs7_unpad(bytes(out))
