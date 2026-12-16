"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '红果2',
  lang: 'hipy',
})
================================================================================
红果2短剧 — 自家 app 协议 spider（单独站，24分类形态+弹幕），纯 Python / 标准库实现。
首页与分类走官网 SSR 接口；详情、搜索、播放走 app 接口（匿名设备注册 +
请求签名，参数均为公开固定值，不含任何账号信息）。播放流是加密 MP4，
本源在 init 时起一个本机回环服务做 Range 取流与解密后输出标准 MP4，
播放地址指向该本机服务（parse=0 直链形态）。
所有壳方法返回 dict（hipy 方言），每步带超时，绝不挂死。
================================================================================
"""

# --------------------------------------------------------------------------
# 主机与常量表
# --------------------------------------------------------------------------

HOST_WEB = 'https://hongguoduanju.com'
HOST_LOG = 'https://log.snssdk.com'
HOST_SEARCH = 'https://api5-normal-lq.fqnovel.com'
HOST_PLAYER = 'https://api5-normal-sinfonlinea.fqnovel.com'
API_REGISTER = HOST_LOG + '/service/2/device_register/'
API_SEARCH = HOST_SEARCH + '/reading/bookapi/search/tab/v'
API_DETAIL = HOST_PLAYER + '/novel/player/video_detail/v1/'
API_MODEL = HOST_PLAYER + '/novel/player/video_model/v1/'
API_DANMU = HOST_PLAYER + '/novel/commentapi/comment/list/%s/v1/'

UA_713 = 'com.phoenix.read/71332 (Linux; U; Android 16; zh_CN; 25053RT47C; Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 QuicVersion:c67e9834 2025-09-08)'
UA_743 = 'com.phoenix.read/74332 (Linux; U; Android 16; zh_CN; 25053RT47C; Build/BP2A.250605.031.A3; Cronet/TTNetVersion:8d40f833 2026-03-03 QuicVersion:21ac1950 2025-11-18)'
REFERER_CDN = 'https://novel.snssdk.com/'

PROXY_PORTS = (18981, 18982, 18983)
PAGE_SIZE = 24
CACHE_TTL = 180

CLASSES = [
    {'type_id': 'human', 'type_name': '真人剧', 'route': 'real-drama'},
    {'type_id': 'comic', 'type_name': '漫剧', 'route': 'comic-drama'},
    {'type_id': 'ai', 'type_name': 'AI剧', 'route': 'ai-drama'},
    {'type_id': 'rank_hot', 'type_name': '红果热播榜', 'rank': 'hot-drama'},
    {'type_id': 'rank_human', 'type_name': '真人剧热播榜', 'rank': 'hot-real-drama'},
    {'type_id': 'rank_comic', 'type_name': '漫剧热播榜', 'rank': 'hot-comic-drama'},
    {'type_id': 'rank_ai', 'type_name': 'AI剧热播榜', 'rank': 'hot-ai-drama'},
]

BASE_PARAMS = {
    'iid': '',
    'device_id': '',
    'ac': 'wifi',
    'channel': 'update_64',
    'aid': '8662',
    'app_name': 'novelread',
    'version_code': '71332',
    'version_name': '7.1.3.32',
    'device_platform': 'android',
    'os': 'android',
    'ssmix': 'a',
    'device_type': '25053RT47C',
    'device_brand': 'Redmi',
    'language': 'zh',
    'os_api': '36',
    'os_version': '16',
    'manifest_version_code': '71332',
    'resolution': '1280*2772',
    'dpi': '520',
    'update_version_code': '71332',
    'host_abi': 'arm64-v8a',
    'dragon_device_type': 'phone',
    'pv_player': '71332',
    'compliance_status': '0',
    'need_personal_recommend': '1',
    'player_so_load': '1',
    'is_android_pad_screen': '0',
}

import base64
import gzip
import hashlib
import json
import os
import random
import re
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # local testing / shells that inject the base differently
    class _BaseSpider(object):
        pass

_RND = random.SystemRandom()
_M32 = 0xFFFFFFFF
_M64 = 0xFFFFFFFFFFFFFFFF


def _s(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'true' if v else 'false'
    return str(v)


def _pi(x):
    return x & _M32


def _rol32(x, n):
    n &= 31
    x &= _M32
    if n == 0:
        return x
    return ((x << n) | (x >> (32 - n))) & _M32


def _ror32(x, n):
    n &= 31
    x &= _M32
    if n == 0:
        return x
    return ((x >> n) | (x << (32 - n))) & _M32


def _ror64(x, n):
    n &= 63
    x &= _M64
    if n == 0:
        return x
    return ((x >> n) | (x << (64 - n))) & _M64


# --------------------------------------------------------------------------
# SM3
# --------------------------------------------------------------------------

_SM3_IV = (0x7380166f, 0x4914b2b9, 0x172442d7, 0xda8a0600,
           0xa96f30bc, 0x163138aa, 0xe38dee4d, 0xb0fb0e4e)


def _sm3_p0(x):
    return x ^ _rol32(x, 9) ^ _rol32(x, 17)


def _sm3_p1(x):
    return x ^ _rol32(x, 15) ^ _rol32(x, 23)


def _sm3_compress(v, block):
    w = list(struct.unpack('>16I', block))
    for j in range(16, 68):
        w.append(_sm3_p1(w[j - 16] ^ w[j - 9] ^ _rol32(w[j - 3], 15)) ^ _rol32(w[j - 13], 7) ^ w[j - 6])
    wp = [w[j] ^ w[j + 4] for j in range(64)]
    a, b, c, d, e, f, g, h = v
    for j in range(64):
        t = 0x79cc4519 if j < 16 else 0x7a879d8a
        ss1 = _rol32((_rol32(a, 12) + e + _rol32(t, j)) & _M32, 7)
        ss2 = ss1 ^ _rol32(a, 12)
        if j < 16:
            ff = a ^ b ^ c
            gg = e ^ f ^ g
        else:
            ff = (a & b) | (a & c) | (b & c)
            gg = (e & f) | ((~e & _M32) & g)
        tt1 = (ff + d + ss2 + wp[j]) & _M32
        tt2 = (gg + h + ss1 + w[j]) & _M32
        d = c
        c = _rol32(b, 9)
        b = a
        a = tt1
        h = g
        g = _rol32(f, 19)
        f = e
        e = _sm3_p0(tt2)
    return tuple(x ^ y for x, y in zip((a, b, c, d, e, f, g, h), v))


def _sm3(data):
    data = bytes(data)
    bitlen = len(data) * 8
    pad = b'\x80' + b'\x00' * ((56 - (len(data) + 1) % 64) % 64) + struct.pack('>Q', bitlen)
    msg = data + pad
    v = _SM3_IV
    for off in range(0, len(msg), 64):
        v = _sm3_compress(v, msg[off:off + 64])
    return struct.pack('>8I', *v)


# --------------------------------------------------------------------------
# AES-128（CBC 慢速版 + T 表快速 CTR）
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


_TE = None
_RK_CACHE = {}


def _te_tables():
    global _TE
    if _TE is None:
        Te0, Te1, Te2, Te3 = [], [], [], []
        for x in range(256):
            s = _SBOX[x]
            s2 = _gmul(s, 2)
            s3 = s2 ^ s
            Te0.append((s2 << 24) | (s << 16) | (s << 8) | s3)
            Te1.append((s3 << 24) | (s2 << 16) | (s << 8) | s)
            Te2.append((s << 24) | (s3 << 16) | (s2 << 8) | s)
            Te3.append((s << 24) | (s << 16) | (s3 << 8) | s2)
        _TE = (Te0, Te1, Te2, Te3)
    return _TE


def _rk_words(key):
    key = bytes(key)
    w = _RK_CACHE.get(key)
    if w is None:
        b = _aes_round_keys(key)
        w = [struct.unpack_from('>I', bytes(b), i * 4)[0] for i in range(44)]
        if len(_RK_CACHE) > 64:
            _RK_CACHE.clear()
        _RK_CACHE[key] = w
    return w


def _aes_encrypt_block_fast(key, block):
    Te0, Te1, Te2, Te3 = _te_tables()
    rk = _rk_words(key)
    a0, a1, a2, a3 = struct.unpack('>4I', bytes(block))
    a0 ^= rk[0]
    a1 ^= rk[1]
    a2 ^= rk[2]
    a3 ^= rk[3]
    for rnd in range(1, 10):
        k = rnd * 4
        t0 = Te0[a0 >> 24] ^ Te1[(a1 >> 16) & 255] ^ Te2[(a2 >> 8) & 255] ^ Te3[a3 & 255] ^ rk[k]
        t1 = Te0[a1 >> 24] ^ Te1[(a2 >> 16) & 255] ^ Te2[(a3 >> 8) & 255] ^ Te3[a0 & 255] ^ rk[k + 1]
        t2 = Te0[a2 >> 24] ^ Te1[(a3 >> 16) & 255] ^ Te2[(a0 >> 8) & 255] ^ Te3[a1 & 255] ^ rk[k + 2]
        t3 = Te0[a3 >> 24] ^ Te1[(a0 >> 16) & 255] ^ Te2[(a1 >> 8) & 255] ^ Te3[a2 & 255] ^ rk[k + 3]
        a0, a1, a2, a3 = t0, t1, t2, t3
    s = _SBOX
    o0 = ((s[a0 >> 24] << 24) | (s[(a1 >> 16) & 255] << 16) | (s[(a2 >> 8) & 255] << 8) | s[a3 & 255]) ^ rk[40]
    o1 = ((s[a1 >> 24] << 24) | (s[(a2 >> 16) & 255] << 16) | (s[(a3 >> 8) & 255] << 8) | s[a0 & 255]) ^ rk[41]
    o2 = ((s[a2 >> 24] << 24) | (s[(a3 >> 16) & 255] << 16) | (s[(a0 >> 8) & 255] << 8) | s[a1 & 255]) ^ rk[42]
    o3 = ((s[a3 >> 24] << 24) | (s[(a0 >> 16) & 255] << 16) | (s[(a1 >> 8) & 255] << 8) | s[a2 & 255]) ^ rk[43]
    return struct.pack('>4I', o0, o1, o2, o3)


def _aes_ctr_crypt(key, iv, data):
    out = bytearray()
    counter = int.from_bytes(bytes(iv), 'big')
    for off in range(0, len(data), 16):
        ks = _aes_encrypt_block_fast(key, counter.to_bytes(16, 'big'))
        chunk = data[off:off + 16]
        out += bytes(chunk[i] ^ ks[i] for i in range(len(chunk)))
        counter = (counter + 1) & ((1 << 128) - 1)
    return bytes(out)


# --------------------------------------------------------------------------
# 签名基础件：杂凑链 / protobuf / 查询串编码 / x-gorgon / ttencrypt
# --------------------------------------------------------------------------

def _f5(t, data):
    r = _pi(t)
    for idx, byte in enumerate(bytes(data)):
        if idx & 1 == 0:
            r = _pi((r >> 4) ^ r ^ (r << 6) ^ byte)
        else:
            r = _pi(~((r >> 7) ^ r ^ (byte | (r << 12))))
    return r


def _bft(data, e=0):
    r = _pi(e)
    for idx, byte in enumerate(bytes(data)):
        if idx % 2 == 0:
            r = _pi((r >> 3) ^ byte ^ (r << 7) ^ r)
        else:
            r = _pi(~(r ^ (byte | (r << 11)) ^ (r >> 5)))
    return r


def _mft(t):
    e = 539100192
    for r in range(12):
        n = _pi((e >> 3) ^ e) if r & 1 == 0 else _pi((e >> 5) ^ e)
        if r & 1 == 0:
            e = _pi(t[r] ^ (e << 7))
        else:
            e = _pi(t[r] | (e << 11))
            e = _pi(~e)
        e = _pi(e ^ n)
    return _pi((e | 4) ^ 16777216)


def _sc32(t):
    return struct.pack('<I', _pi(t))


def _gve32(t):
    return struct.pack('>I', _pi(t))


def _varint(v):
    v = int(v) & _M64
    out = bytearray()
    while v > 0x7f:
        out.append((v & 0x7f) | 0x80)
        v >>= 7
    out.append(v & 0x7f)
    return bytes(out)


def _zigzag(v):
    v = int(v)
    return (v << 1) if v >= 0 else ((-v) << 1) - 1


def _pb_field(num, val, kind):
    if val is None or (isinstance(val, str) and val == ''):
        return b''
    if kind == 'sint':
        return _varint(num << 3) + _varint(_zigzag(val))
    if kind == 'string':
        b = str(val).encode('utf-8')
        return _varint((num << 3) | 2) + _varint(len(b)) + b
    if kind in ('bytes', 'message'):
        b = bytes(val)
        return _varint((num << 3) | 2) + _varint(len(b)) + b
    if kind == 'float':
        return _varint((num << 3) | 5) + struct.pack('<f', float(val))
    return _varint(num << 3) + _varint(val)


def _pb(fields):
    return b''.join(_pb_field(n, v, k) for n, v, k in fields)


def _enc_component(s):
    out = []
    for b in str(s).encode('utf-8'):
        ch = chr(b)
        if (ch.isalnum() and ch.isascii()) or ch in '-_.~*':
            out.append(ch)
        else:
            out.append('%%%02X' % b)
    return ''.join(out)


def _ift(params):
    return '&'.join('%s=%s' % (_enc_component(k), _enc_component('' if v is None else v))
                    for k, v in params.items())


def _bitrev8(t):
    e = 0
    for r in range(8):
        e = (e << 1) | ((t >> r) & 1)
    return e


def _rc4_like(data, key):
    s = list(range(256))
    n = 0
    for i in range(256):
        n = (n + s[i] + key[i % len(key)]) & 255
        s[i], s[n] = s[n], s[i]
    i = 0
    n = 0
    out = bytearray()
    for byte in data:
        i = (i + 1) & 255
        n = (n + s[i]) & 255
        s[i], s[n] = s[n], s[i]
        out.append(byte ^ s[(s[i] + s[n]) & 255])
    return bytes(out)


def _gorgon(query, body, khronos, nonce):
    s = b''.join([
        hashlib.md5(query.encode('utf-8') if isinstance(query, str) else bytes(query)).digest()[:4],
        hashlib.md5(bytes(body)).digest()[:4] if body else b'\x00' * 4,
        b'\x00' * 4,
        struct.pack('<I', 67503104),
        _gve32(khronos),
    ])
    key = [74, 64, 22, (nonce >> 8) & 255, 71, 108, 1, nonce & 255]
    o = bytearray(_rc4_like(list(s), key))
    for c in range(len(o)):
        u = o[c]
        u = ((u >> 4) | (u << 4)) & 255
        nxt = o[c + 1] if c + 1 < len(o) else o[0]
        o[c] = (~(_bitrev8((nxt ^ u) & 255) ^ 20)) & 255
    return (bytes.fromhex('8404') + bytes([nonce & 255, (nonce >> 8) & 255, 64, 1]) + bytes(o)).hex()


_TT_KEYMAT = bytes.fromhex(
    '4dd4c2e6b83162090e52b3c7a6733ba41cb2462b829ab58a196b39db57177524'
    'f49baf7f08e8d68d26a72e37c1a95a2f1f05a51892aef2949732b62a38aadd58')


def _ttencrypt(json_bytes, rand32):
    gz = gzip.compress(bytes(json_bytes))
    h_e = hashlib.sha512(bytes(rand32)).digest()
    s = hashlib.sha512(h_e + _TT_KEYMAT).digest()
    pt = hashlib.sha512(gz).digest() + gz
    ct = _aes_cbc_encrypt(s[:16], s[16:32], pt, pad=True)
    return bytes.fromhex('746305100000') + bytes(rand32) + ct


# --------------------------------------------------------------------------
# 搜索侧签名：x-helios / x-medusa（搜索版）
# --------------------------------------------------------------------------

def _helios(ts, salt='1588093228', rnd=None):
    if rnd is None:
        rnd = _RND.getrandbits(32)
    n = _sc32(rnd) + b'8662'
    digest = hashlib.md5(n).digest()
    s = digest.hex().encode('ascii')
    a = [struct.unpack_from('<Q', s, f * 8)[0] for f in range(4)]
    o = [a[0]]
    c = a[0]
    u = a[1]
    a = a[2:]
    for f in range(34):
        p = (_ror64(u, 8) + c) & _M64
        p ^= f
        a.append(p)
        p = (p ^ _ror64(c, 61)) & _M64
        o.append(p)
        c = p
        u = a.pop(0)
    l = ('%d-%s-8662' % (ts, salt)).encode('utf-8')
    padlen = 16 - (len(l) % 16)
    x = l + bytes([padlen]) * padlen
    out = []
    for f in range(0, len(x), 16):
        p = struct.unpack_from('<Q', x, f)[0]
        h = struct.unpack_from('<Q', x, f + 8)[0]
        for g in range(34):
            h = (o[g] ^ ((p + _ror64(h, 8)) & _M64)) & _M64
            p = (h ^ _ror64(p, 61)) & _M64
        out.append(struct.pack('<Q', p) + struct.pack('<Q', h))
    return base64.b64encode(_sc32(rnd) + b''.join(out)).decode('ascii')


def _sign_branch(url, body, ts):
    q = url.split('?', 1)[1] if '?' in url else ''
    i = _sm3(q.encode('utf-8'))
    n = hashlib.md5(bytes(body)).digest() if body else bytes(16)
    a = _f5(_f5(_f5(539167016, i), n), _sc32(ts)) & 15
    return a - (a * 171 >> 9) * 3


def _l_dollar_r(t, e):
    t = bytes(t)
    e = bytes(e)
    r = bytearray(len(t))
    for a in range(len(t)):
        o = (a * 4) & 28
        c = e[o]
        u = e[o + 1]
        l = (((t[a] << 4) | (t[a] >> 4)) & 255) + c
        l = ((~l) ^ u) & 255
        l = ((l << 3) | (l >> 5)) & 255
        l = (l + u) & 255
        l = (l ^ c) & 255
        r[len(t) - a - 1] = (~l) & 255
    n = r[-1] ^ r[-2]
    i0 = r[0]
    r[0] = ((~n) + i0) & 255
    r[1] = ((r[0] ^ r[-1] ^ 254) + r[1]) & 255
    r[2] = (r[2] + ((n - i0) ^ (((r[1] << 3) | (r[1] >> 5)) & 255) ^ 2)) & 255
    for a in range(len(r) - 4):
        o = (((r[a + 2] << 3) | (r[a + 2] >> 5)) & 255) ^ r[a + 1] ^ (a + 3)
        r[a + 3] = ((~o) + r[a + 3]) & 255
    r[-1] ^= r[-2]
    s = sum(r[a + 1] for a in range(len(r) - 1))
    r[0] = ((r[0] ^ r[1]) + s) & 255
    return bytes(r)


_DHI = [2813263392, 1900671446, 1206176263, 3920990055, 2478384350, 3323252981, 951050479, 2998644083, 3796124867, 2637884571, 3749394404, 3635506496, 4172034488, 1991878923, 836252654, 2503986788, 892704164, 1175044411, 915558408, 2355956005, 1576386935, 486274347, 2320476144, 290235230, 2173958532, 2054850355, 829076693, 1008783305, 2799191123, 974671884, 2039399546, 2544331560, 1724186518, 1366385731, 231930939, 3043585447, 3152755397, 1548997124, 3542485198, 1920580076, 4095250127, 4158100443, 858571921, 2876681749, 2615928615, 413143940, 1542060199, 1603315540, 968254400, 912735363, 2090005780, 2642253015, 3806910890, 1602133673, 2059224401, 1453196762, 1084380722, 1039509925, 3132325248, 1161987804, 1063079544, 64468829, 2986232567, 2779457187]
_KHI = bytes.fromhex('0f0704000908030a060b050d0e010c020f05080c0009020103070e060b0a0d04060500070c000a04080f010b0d09020e060b02050403080101070a000d0c090e0d070e0f0b0208030c0509010004060a0d0902060f0b0a040807000c0503010e0c090f07060f030e020d0405010b0a000c050a090e0802040407030f01060b000b0f0408020a0700090d06010e03050c0b060a0508020c03070f0e090d0001040906080f050800040a0b030d01020c0e090d0c0604070a03030f00080105020e01000d0f090a0b0e0402080703060c0501080a0c0f0905060b000304020e070d04080f000c0f0e0d0a01060207090503040205080d0b0a0606000e0f070c09030a08040f000b01060d0c0709030e05020a070b050f00020e0108030d0c0609040d070f08050f06040b0a0e0c090002030d0c020704010b0e0e08060f09050003')
_SHA_K = [3954593711, 128638146, 3476129727, 3759225087, 1829502207, 1513137086, 3021657656, 873991864, 4063488879, 2980414668, 3435335111, 1204935505, 3579204574, 1890078625, 1464286226, 4151247496, 738688778, 3658336976, 4223168364, 4257533696, 1753874957, 3866543782, 2362848139, 440175886, 3437801579, 1792077067, 2689738519, 3698437251, 579197809, 3585400230, 1936688720, 1700802668, 1635574438, 3827515774, 172024131, 1414414386, 2296380202, 1902910176, 1279687304, 95566771, 3788552294, 3131301048, 2922607827, 3275233872, 386070363, 4268598120, 4038381384, 1309670328, 1923797261, 650459709, 4072464630, 3025499521, 1243971549, 2352054946, 2869640070, 1029569300, 1326462516, 3548074711, 1146027798, 3943314385, 1822977902, 2640807, 137919738, 1605596550]
_SHA_H0 = [2059030472, 1729520903, 1677982208, 873419055, 984304912, 3005047866, 2874125293, 2152413264]


def _fve(t, e, r, n, i, s, a, o):
    if t == 0:
        c = (r & n) | ((~r & _M32) & i)
    elif t == 1:
        c = (r & i) | (n & (~i & _M32))
    elif t == 2:
        c = r ^ n ^ i
    else:
        c = n ^ (r | (~i & _M32))
    return _pi(r + _rol32(_pi(e + c + s + o), a))


def _phi(t, e, r, n):
    iv = [_ror32(h, n) for h in _DHI]
    s = [_ror32(2044785403, e), _ror32(3367314800, e), _ror32(3955423437, e), _ror32(2081443219, e)]
    a = (e + 6) & 255
    o = [_ror32(431900774, a), _ror32(3898181300, a), _ror32(3785044590, a), _ror32(1909577684, a)]
    c = list(struct.unpack('<16I', bytes(t)))
    st = [s[0], s[1], s[2], s[3]]  # u, l, x, d

    def rnd(h, m, g):
        for y in range(16):
            b = y & 3
            if b == 0:
                st[0] = _fve(h, st[0], st[1], st[2], st[3], c[r[g + y]], m[y], iv[g + y])
            elif b == 1:
                st[3] = _fve(h, st[3], st[0], st[1], st[2], c[r[g + y]], m[y], iv[g + y])
            elif b == 2:
                st[2] = _fve(h, st[2], st[3], st[0], st[1], c[r[g + y]], m[y], iv[g + y])
            else:
                st[1] = _fve(h, st[1], st[2], st[3], st[0], c[r[g + y]], m[y], iv[g + y])

    rnd(0, [7, 12, 17, 22] * 4, 0)
    rnd(1, [5, 9, 14, 20] * 4, 16)
    rnd(2, [4, 11, 16, 23] * 4, 32)
    rnd(3, [6, 10, 15, 21] * 4, 48)
    p = struct.pack('<4I', _pi((s[0] + st[0]) ^ o[0]), _pi((s[1] + st[1]) ^ o[1]),
                    _pi((s[2] + st[2]) ^ o[2]), _pi((s[3] + st[3]) ^ o[3]))
    return p + _sc32(_mft(p))


def _ohi(t, e, r, n, i):
    s = (t & 13) * 86
    a = ((s >> 15) & 255) + ((s >> 8) & 255)
    o = [2306929307, 3948190847, 2961647323, 3557602790, 3908393444][a]
    c = (o + i + 1) & 255
    u = _pi(o + i)
    l = (u + 5) & 7
    x = [132, 150, 119, 157, 212, 21, 11, 248]
    d = bytes(((p | (p << 8)) >> l) & 255 for p in x)
    f = bytes(e) + bytes(r) + bytes(n) + d + bytes.fromhex('a0010000')
    return _phi(f, u, _KHI[a << 6:(a + 1) << 6], c)


def _lhi(t, e, r, n):
    i = _f5(_f5(_f5(539167016, t), e), r)
    s = i & 15
    a = (s * 171) >> 9
    o = s - a * 3
    if o == 2:
        return _ohi(i, t, e, r, n)
    if o != 0:
        return bytes(t)[:16] + bytes(e) + _sc32(_mft(bytes(t) + bytes(e)))
    u = [3299313024, 3015769401, 3314308742, 3383376807, 4121406962, 2520526545][a]
    l = (u + n + 1) & 255
    x = _pi(u + n)
    d = [_ror32(C, l) for C in _SHA_K]
    f = (x + 2) & 7
    h = bytes(((p | (p << 8)) >> f) & 255 for p in [250, 69, 97, 215])
    m = bytes(t) + bytes(e) + bytes(r) + h + bytes.fromhex('00000000000001a0')
    g = list(struct.unpack('>16I', m))
    y = g[0]
    for C in range(112):
        T = g[C + 1]
        D = g[C + 14]
        k = _rol32(T, 14) ^ _rol32(T, 25) ^ (T >> 3)
        B = _rol32(D, 13) ^ _rol32(D, 15) ^ (D >> 10)
        g.append(_pi(y + g[C + 9] + k + B))
        y = T
    b = [_ror32(C, x & 31) for C in _SHA_H0]
    A = [[101, 5, 7, 6, 3, 2, 1, 0, 5, 4, 3], [96, 0, 6, 7, 5, 3, 2, 1, 5, 4, 4],
         [96, 7, 6, 2, 1, 4, 0, 5, 4, 3, 5], [99, 3, 6, 2, 4, 5, 1, 0, 0, 7, 6],
         [96, 0, 5, 6, 7, 3, 1, 2, 5, 4, 4], [100, 2, 0, 3, 5, 4, 6, 7, 2, 1, 5]][a]
    v = b[:]
    for C in range(A[0]):
        T = u + C
        D = g[T & 127]
        k = ((v[A[3]] ^ v[A[4]]) & v[A[1]]) ^ v[A[3]]
        B = _rol32(v[A[1]], 26) ^ _rol32(v[A[1]], 21) ^ _rol32(v[A[1]], 7)
        P = _pi(D + k + B + d[T & 63] + v[A[5]])
        O = _rol32(v[A[2]], 30) ^ _rol32(v[A[2]], 19) ^ _rol32(v[A[2]], 10)
        q = (v[A[2]] & v[A[6]]) | ((v[A[2]] | v[A[6]]) & v[A[7]])
        j = _pi(O + q)
        Q = v[A[9]]
        v = [v[-1]] + v[:-1]
        v[A[10]] = _pi(j + P)
        v[A[8]] = _pi(Q + P)
    I = bytearray(struct.pack('>8I', *[_pi(v[C] + b[C]) for C in range(8)]))
    I[:16] = bytes(x_ ^ y_ for x_, y_ in zip(I[:16], I[16:32]))
    return bytes(I[:16]) + _sc32(_mft(bytes(I[:16])))


_YFT_BOX = base64.b64decode('+n0Ia5xZs0sEXznQOEqRmQBnpiCf9U2Ccybu3xhmgzOAAxn72f6uqqmwUsYL83klTni0NqxdGieeiNu9PGPsSRXBMB/cuFbUbM3KCUPINaPvHvSW0vwOcnuUhNHqRVpiAj/TEoE0K91+5ijypUYTATsh9mE3KSoN7Yyvv51cuyR2D3XkU4nhmI2xmmVwT1RMWKtub4sjxAcRDLrPoKSO2AU9FLLadMPX577Wf95IFj6FkKFVt3dCIsmGUC4X+WQxLJvxbRxEaOPpqJOXyzJX6+Vxaq3AzMfF/WAdoi1Hp+JRaV56zgpBtpWP97mH4DoGEIq1+FvV8LyS/3wvwugbQOwb2r26mJEMsiuDQTRn+wrYdrVGBVlhI3WQhyrjUBVMrLF5667llUcEaPCGPVGLD8qO5LlO8hKCvA7V9+8oJc9bXelqVQLhM76T5/WtnT45JKji+hdX0HoNCDDWuKON/QeaxB5uImSX0h2wv0VmP2zd2yeApxHcpsVS+MC2yFwAc2B7oBkTqsk1SEvTpM2fmfMQREBUfin0Bh+iq6EvPPavhWI2IX9e3yAas7Tm/3KEj2UmlFp36kN4x0rMLBRrxuh0U/zUHM4xcAMYjJY4MonxOl/X+alpt2M3WMI7w3HLnpIBigtNiJu7T21v4P6lSd5WFgntnMEt7oF92XzRLkJbTcGmXepE/UVOG6E/0YnhfS+q26utWcuxzpooyeD2cDlK1/8w9d28VzsRjbLuALbmGlp8+d7EzS6Au7lMpZ+ECMZvQmzwJ+eLOpxR+2chdUExp8ogQyq3v9l68rX4jCwjg0+PYKAEEzcU4wHFY2ZcdIHfWL1okD3SszT0GZMyKdZJrg1L2AeerB4tC0C4crp2EHGo5FYdSP7lwkeR2ocmnR+Ia8CYviUJlzOjhRZef9xuVOn3qcjow3fQgivsAmKKkg4+sA8F8/GWeDiGNhg8JM8KtFPMYWWkx5TVFX5t73kiNRJqjlIGVXtGZFCV4gzt0xcDopuZ6xz8r9Rzafpf9ywev8jh8592gHFIqpStZPuJxmDDMrNN0uBE3V+oscdoIzTJbRJ/t+sVvqnReJOgDJKk10fjisJwqyZBmnmn2BSFj8BvVtCMEbkuPOKdzw7eA11GPs04Qw8zWtkaZWwiO/wwpojqN6K0jY5RnNZA7vn4hPSul+nKCkVnVwQvg1zVxcSCtqORmB9KrJaBbssbCQivGJVJfVTt+hYxOtq4ZvWl8f4QAQZ0zGPffCgl9s6yT4vlvIdpu4YhBwA25wtQWZsc6GJYGWHyvSdeuh3mmUI9DSq13Fsp8C1MU3tqc04/df9LoTUXVXI5INOw/e8C7Hd+5CvbkMEFnnrUUmskEw==')


def _mve(t, e):
    return bytes(b ^ e[i % len(e)] for i, b in enumerate(bytes(t)))


class _Yft(object):
    def __init__(self, key, khronos):
        self.word_size = khronos & 3
        self.box = _YFT_BOX[self.word_size * 256:(self.word_size + 1) * 256]
        self.con2 = [[1, 0, 2, 3], [2, 0, 3, 1], [0, 1, 3, 2], [1, 0, 2, 3]][self.word_size]
        self.order = [[0, 9, 14, 11, 4, 13, 2, 7, 8, 1, 6, 15, 12, 5, 10, 3],
                      [0, 9, 14, 15, 4, 13, 2, 7, 8, 1, 6, 3, 12, 5, 10, 11],
                      [0, 9, 14, 7, 4, 13, 2, 11, 8, 1, 6, 3, 12, 5, 10, 15],
                      [0, 9, 14, 11, 4, 13, 2, 7, 8, 1, 6, 15, 12, 5, 10, 3]][self.word_size]
        n = [3389152732, 2185086278, 3376547203, 3264750175][self.word_size]
        i = struct.pack('<4I', n, n, n, n)
        s = _mve(i, bytes(key))
        a = bytearray(s + bytes(32))
        o = 8
        for c in range(4, 12):
            u = 4 * (c - 1)
            l, x, d, f = a[u], a[u + 1], a[u + 2], a[u + 3]
            if (c & 3) == 0:
                p = ((n >> (o & 24)) ^ self.box[x]) & 255
                x = self.box[d]
                d = self.box[f]
                f = self.box[l]
                l = p
            o += 2
            a[u + 4] = l ^ a[u - 12]
            a[u + 5] = x ^ a[u - 11]
            a[u + 6] = d ^ a[u - 10]
            a[u + 7] = f ^ a[u - 9]
        self.keys = [[a[u * 4 + k] for k in range(4)] for u in range(12)]

    def _add(self, e, r):
        for n in range(4):
            for i in range(4):
                e[n][i] ^= r[n][i]

    def _add_con(self, e, r):
        for n in range(4):
            for i in range(4):
                e[n][i] ^= r[n][self.con2[i]]

    def _sub(self, e):
        for n in range(4):
            for i in range(4):
                e[n][i] = self.box[e[n][i]]
        r = [row[:] for row in e]
        for n in range(4):
            e[n] = r[self.con2[n]]

    def _shift(self, e):
        flat = [e[n][i] for n in range(4) for i in range(4)]
        for n in range(16):
            e[n // 4][n % 4] = flat[self.order[n]]

    def _shift_con(self, e):
        r = [row[:] for row in e]
        for n in range(4):
            e[n] = [r[n][self.con2[i]] for i in range(4)]

    @staticmethod
    def _mix(t):
        def dbl(s):
            return ((s << 1) ^ (27 if s & 128 else 0)) & 255

        for e in range(4):
            r = t[0][e] ^ t[1][e] ^ t[2][e] ^ t[3][e]
            n0 = t[0][e]
            t[0][e] ^= r ^ dbl(t[0][e] ^ t[1][e])
            t[1][e] ^= r ^ dbl(t[1][e] ^ t[2][e])
            t[2][e] ^= r ^ dbl(t[2][e] ^ t[3][e])
            t[3][e] ^= r ^ dbl(t[3][e] ^ n0)

    def _block(self, data):
        r = [[data[u * 4 + k] for k in range(4)] for u in range(4)]
        self._add_con(r, self.keys[0:4])
        for n in (1, 2):
            self._sub(r)
            self._shift(r)
            if n == 1:
                self._shift_con(r)
                self._mix(r)
            self._add_con(r, self.keys[n * 4:])
        self._add(r, self.keys[4:])
        return bytes(r[n][i] for n in range(4) for i in range(4))

    def encrypt(self, data, seed):
        n = bytes(data)
        i = bytearray(32)
        for u in range(31):
            l = u * 8
            g = ((n[l] >> 4) & 2) | (n[l + 1] & 64) | ((n[l + 2] >> 2) & 1) | \
                ((n[l + 3] << 3) & 128) | ((n[l + 4] >> 1) & 4) | ((n[l + 5] << 3) & 16) | \
                ((n[l + 6] << 5) & 32)
            i[u] = g | ((n[l + 7] >> 4) & 8)
        i[31] = 1
        s = []
        a = bytes(seed)
        for u in range(0, len(i), 16):
            blk = self._block(_mve(bytes(i[u:u + 16]), a))
            s.append(blk)
            a = blk
        o = b''.join(s)
        c = bytearray(n)
        for u in range(31):
            l = u * 8
            x = o[u]
            c[l] = (c[l] & 223) | ((x << 4) & 32)
            c[l + 1] = (c[l + 1] & 191) | (x & 64)
            c[l + 2] = (c[l + 2] & 251) | ((x << 2) & 4)
            c[l + 3] = (c[l + 3] & 239) | ((x >> 3) & 16)
            c[l + 4] = (c[l + 4] & 247) | ((x + x) & 8)
            c[l + 5] = (c[l + 5] & 253) | ((x >> 3) & 2)
            c[l + 6] = (c[l + 6] & 254) | ((x >> 5) & 1)
            c[l + 7] = (c[l + 7] & 127) | ((x << 4) & 128)
        return o[-1:] + bytes(c)


def _fhi(t, e):
    r = bytes(t) + _sc32(e) + bytes(t)
    n = _sm3(r)
    i = (e >> 16) & 255
    s = (((i << 11) | (e >> 24)) ^ (i >> 5) ^ i) & _M32
    s = (~s) & _M32
    return n, _sc32(s)


def _uhi(device_id, version_name):
    S = 'string'
    return _pb([
        (1, 1, 'sint'), (2, 2, 'sint'), (3, '8662', S), (4, device_id, S),
        (5, 'Ai6svO3PyrwDOUSmO6ZcResxu', S), (6, '!noperm!', S),
        (7, -888888, 'sint'), (8, -888888, 'sint'), (9, 3, 'sint'), (10, -888888, 'sint'),
        (11, '!notset!', S), (12, 'Asia/Shanghai,8', S), (13, 'zh_CN', S), (14, 4, 'sint'),
        (16, 255.24993896484375, 'float'), (17, 35.58599090576172, 'float'),
        (18, 3.467449188232422, 'float'), (19, 3.467449188232422, 'float'),
        (20, 255.1754913330078, 'float'), (21, 42.17544174194336, 'float'),
        (22, '16', S), (23, 41, 'sint'), (24, 36, 'sint'),
        (25, 1728388016635, 'sint'), (26, 1728388016635, 'sint'), (27, 1728388016635, 'sint'),
        (28, 1728388016637, 'sint'), (29, -1, 'sint'),
        (30, '25053RT47C', S), (31, 'Redmi', S), (32, '25053RT47C', S), (33, '25053RT47C', S),
        (34, 'Xiaomi', S), (35, 'Redmi', S), (36, 'Redmi', S), (38, 31, 'sint'),
    ])


def _medusa_search(url, body, khronos, device_id, version_name):
    qs = url.split('?', 1)[1] if '?' in url else ''
    i = hashlib.md5(bytes(body)).digest() if body else bytes(16)
    s = _sm3(qs.encode('utf-8'))
    a = _sc32(khronos)
    o = _lhi(s, i, a, khronos)
    c = _pb([(1, 111, 'sint'), (2, 10, 'sint'), (3, 694367, 'sint'), (5, 586952199, 'sint')])
    u = _RND.getrandbits(32)
    lv = _RND.randint(100, 120)
    xv = _RND.randint(10001, 12000)
    now_s = int(time.time())
    d = _pb([
        (1, lv, 'sint'), (2, 146331399, 'sint'), (3, 146331396, 'sint'), (5, 7, 'sint'),
        (6, 'v04.06.04.03-bugfix', 'string'), (7, xv, 'sint'),
        (12, _uhi(device_id, version_name), 'message'),
        (13, _pb([(1, now_s, 'sint'), (2, -2, 'sint'), (4, 200, 'sint')]), 'message'),
        (14, version_name, 'string'),
    ])
    f = _sm3(qs.encode('utf-8') + i + b'none')
    p = _pb([
        (1, bytes.fromhex('f7e85ffad7d7dc3bd62ac87057cf6118'), 'bytes'),
        (2, 3, 'sint'), (3, u, 'sint'), (4, '8662', 'string'), (5, device_id, 'string'),
        (6, '1588093228', 'string'), (7, version_name, 'string'),
        (8, 'v04.06.04-ml-android', 'string'), (9, 67503104, 'sint'),
        (10, bytes.fromhex('4001000000000000'), 'bytes'), (12, khronos, 'sint'),
        (13, o, 'bytes'), (14, s[:6], 'bytes'), (15, c, 'message'),
        (16, 'AXYQOS6n2m60x1fVZHIrH3iol', 'string'), (17, khronos, 'sint'),
        (19, f, 'bytes'), (20, 'none', 'string'), (21, 312, 'sint'),
        (23, d, 'message'),
        (24, '{"cmr":16777216,"cmr2":16777216,"un_h":1879194040,"vpn":0,"kd":0,"fkd":3672518972,"pd":-1872573247,"dyn":"","do":0,"tk":true}', 'string'),
    ])
    h = _RND.getrandbits(32)
    m, g = _fhi(bytes.fromhex('8ebdfa3806ecc5cee79423e6029ed82540bc2218bb7eaef71cb691f7aa8aa2f5'), h)
    y = _l_dollar_r(p, m)
    y = (bytes.fromhex('4001000000000000') + y)[::-1]
    y = bytes(y[T] ^ g[(~T) & 3] for T in range(len(y)))
    b = ((s[0] & 63) << 14) | 402653185 | ((o[0] & 63) << 8)
    A = _RND.getrandbits(32)
    v = bytes([53]) + _sc32(A) + _sc32(b) + y + bytes([(h >> 16) & 255, (h >> 24) & 255])
    enc = _Yft(bytes.fromhex('f1593376766ea98d34f31b057a9d5be4'), khronos).encrypt(
        v, bytes.fromhex('1fe109a4125283f418de9e051a969e12'))
    w = bytes.fromhex('03000000f7e85ffad7d7dc3bd62ac87057cf6118')
    C = bytearray(20)
    for T in range(0, 20, 4):
        struct.pack_into('<I', C, T, struct.unpack_from('<I', w, T)[0] ^ khronos)
    return base64.b64encode(bytes(C) + bytes([h & 255, (h >> 8) & 255, 0, 1]) + enc).decode('ascii')


# --------------------------------------------------------------------------
# 播放侧签名：x-medusa（播放版）
# --------------------------------------------------------------------------

_ZV = base64.b64decode('sjwqRwog0QXcP4xEOPgnLtRtbIn/3N7dUQhpjSbpSJ0=')
_AFT_BOX = base64.b64decode('UykP6eUfMW+Q90p+A002d4SrSSN80BNc3GMsMi/Tvg4mJKQX7NkVGn/2T2BzCof5RF7GraL4ZdIraWxBiPJMDfN7dVELk59rwv5og+aLyMciGBugvbCMmHG1DJoWtG7qju0gukuKFOD88UaNu+8FqT5anX3PBomGNcH9mfXeKHqAxZTaqrGbYnn711Bwy1LrJVXEVuOeeDmFOHTi8AE6wLZHQtjKEOS3nJVd6LhDzk7UZKanLtUICRyS57Pu3R4d0Sr6wyFhj6PWX5FnyYL0PWalPGoZl1hbNG2/lnL/N828BzstrhFFMwTfAIFUdrKhP8zbMLlXqKyv4SdAAkhZEjiSJWPjZAbTeiQQC3kCoCgETiGEU8KjmRmcnRPcQMVbpn5QInOFDr3BouIYi48tnjy5CbjEaiqfSm3ZMAfq+mW3s6iBqpCMx08K12u7tYYXw3ASygWkaf1E5i7s8eQnLOhgwK5erfmbINjwI0F0AG8/EQ12V9AWRdTv+PcUccv+HLL1Jkhye/PJ3lUVPgMbTWF1fbY9v3eC7q/pAYqIkTYvsUdZrDK6sDs0mutaN3xRVr5MjfvhOmhL2jnPg2aXyJRUX+DySRrOqfxiUvT/Hg/nK9Lfbmen9jXlvMbRpd2VHYmWCIehjrQMeFzbH4DtQimTM6uYzdZ/MWzVQ0ZYXczXWftyJ4mwiAfMD9opP35eGBm7A1NRcCCzHT0AN0lSvqLEIehiBAqeyJKgWyZreg0Mwxb0g7ga85cVZX/+Mq2N4MEwd2RgNSNu5TY+X5AOmnz4UKgc2ZYLbfczFyJvmeqm//Fc7DSsuYJGY5uRirKFFGanzfxK0bUsKulaWNNzTkfd1bdWAZP2RO+cQIt97jm01qq/Tedh4yUtTHujhDGHdF1V5qXbBdQrRcrtQ8DF0LZL+p2UpKnY8vDhoQjc/SiP0rwfx71nVBITgWnLCSSYdbo7aM+xEYCvrhBPyXiVccbfzgJBOIZ5auIePEiMwhufQjoGbC6r+Y4v3utXduT10JpRW6WMu6s+N7Cf1PbZJE34BRLoTNeVa+MBz2TxQp1YV3zCQfOixlUUT4Gq+VpOEI2olLOJcFYa6QAmGfu6yR+pIu0gK/xiywjg3ip/NjFDX4tHyKPFY7TbQHHOdMRtpvppap4oLR6CXWY7k7/VbEjc4YhLsQ/M6gY5KfdGRD/YMKQjLlPaIaHy0b3+vDoCwQobitMdBP1hZZDScqxzfpjrM69gUocWvueOwO6GmQMRdyd9nP8yVCxnyvX0RZFoEzWuDhePNAmngD24OJLd5bm38MdQ4krvB3ut1nigm4ULhOwVl+SWPLXmdd8cDW+2GEluzXbDXHmDJVkML7J6Xg==')
_ZHI = [[[0, 1, 3, 7, 4, 5, 2, 6], 7, 15, 100], [[5, 3, 6, 4, 0, 2, 7, 1], 2, 13, 96],
        [[7, 6, 5, 4, 3, 1, 0, 2], 3, 62, 94], [[6, 7, 4, 0, 2, 5, 1, 3], 4, 79, 97],
        [[3, 5, 2, 7, 1, 0, 4, 6], 7, 66, 96], [[6, 2, 7, 4, 1, 3, 0, 5], 6, 127, 99]]
_HHI = [3149258354, 3563294043, 2460350267, 2314772937]
_VHI = [[2, 0, 3, 1], [1, 3, 2, 0], [3, 2, 1, 0], [2, 3, 1, 0]]
_GHI = [[15, 7, 3, 11], [11, 3, 15, 7], [3, 15, 11, 7], [15, 3, 11, 7]]
_QHI = [[5, 7], [0, 6], [4, 2], [2, 3], [6, 1], [7, 0], [3, 4], [1, 5]]


def _yhi(t, e, r):
    n = bytes(t) + bytes(e) + _sc32(r)
    i = _f5(539167016, n) & 15
    if i % 3 != 0:
        raise ValueError('player sign branch invalid')
    s, a, o, c = _ZHI[i // 3]
    u = (r + o + 2) & 7
    l = bytes(((y >> u) | (y << (8 - u))) & 255 for y in [250, 69, 97, 215])
    x = n + l + bytes.fromhex('00000000000001a0')
    d = list(struct.unpack('>16I', x))
    for yy in range(16, 128):
        b_ = d[yy - 15]
        A_ = d[yy - 2]
        d.append(_pi(d[yy - 16] + (_ror32(b_, 7) ^ _ror32(b_, 18) ^ (b_ >> 3)) + d[yy - 7] +
                     (_ror32(A_, 19) ^ _ror32(A_, 17) ^ (A_ >> 10))))
    f = [_ror32(C, r + o) for C in _SHA_H0]
    p = [_ror32(C, r + o + 1) for C in _SHA_K]
    h = f[:]
    for yy in range(o, o + c):
        b_, A_, v_, I_, w_, C_, T_, D_ = (h[idx] for idx in s)
        k = _pi(D_ + (_ror32(w_, 25) ^ _ror32(w_, 11) ^ _ror32(w_, 6)) +
                (T_ ^ (w_ & (C_ ^ T_))) + p[yy & 63] + d[yy & 127])
        B = [h[7]] + h[:7]
        B[(s[3] + 1) & 7] = _pi(I_ + k)
        B[a] = _pi(k + (_ror32(b_, 2) ^ _ror32(b_, 13) ^ _ror32(b_, 22)) +
                   (((b_ | A_) & v_) | (b_ & A_)))
        h = B
    m = struct.pack('>8I', *[_pi(h[j] + f[j]) for j in range(8)])
    g = bytes(x_ ^ y_ for x_, y_ in zip(m[:16], m[16:]))
    tail = (_bft(g[:8], 539100192) & ((-37) & _M32)) ^ 16777216
    return g + _sc32(tail)


class _Aft(object):
    def __init__(self, e):
        self.mode = e & 3
        self.box = _AFT_BOX[self.mode * 256:(self.mode + 1) * 256]
        self.order = _VHI[self.mode]
        r = _HHI[self.mode]
        n = hashlib.md5(_ZV[:16]).digest()
        self.iv = hashlib.md5(_ZV[16:]).digest()
        self.keys = bytearray(48)
        for a in range(16):
            self.keys[a] = n[a] ^ ((r >> ((a % 4) * 8)) & 255)
        for a in range(4, 12):
            o = list(self.keys[(a - 1) * 4:a * 4])
            if a % 4 == 0:
                o = [self.box[o[1]], self.box[o[2]], self.box[o[3]], self.box[o[0]]]
                o[0] ^= (r >> ((a << 1) & 24)) & (249 if self.mode == 3 else 255)
            for cc in range(4):
                self.keys[a * 4 + cc] = o[cc] ^ self.keys[(a - 4) * 4 + cc]
        i = [(oo % 4) + self.order[oo // 4] * 4 for oo in range(16)]
        self.shift = i[:]
        s = [1, 9, 5, 13, 9, 1, 13, 5, 2, 14, 6, 2, 10, 6, 14, 10]
        for a in range(0, 16, 2):
            self.shift[s[a]] = i[s[a + 1]]
        for idx, a in enumerate([3, 7, 11, 15]):
            self.shift[a] = i[_GHI[self.mode][idx]]

    def _add(self, e, r):
        for n in range(16):
            e[n] ^= self.keys[r + (n // 4) * 4 + self.order[n % 4]]

    def _substitute(self, e):
        return bytearray(self.box[e[self.shift[k]]] for k in range(16))

    def _block(self, data):
        e = bytearray(data)
        self._add(e, 0)
        e = self._substitute(e)
        perm = [e[(i // 4) * 4 + self.order[i % 4]] for i in range(16)]
        mat = [[perm[u * 4 + k] for k in range(4)] for u in range(4)]
        _Yft._mix(mat)
        e = bytearray(mat[u][k] for u in range(4) for k in range(4))
        self._add(e, 16)
        e = self._substitute(e)
        self._add(e, 32)
        for n in range(16):
            e[n] ^= self.keys[n + 16]
        return bytes(e)

    def encrypt(self, data):
        e = bytes(data)
        pairs = []
        oo = 0
        while oo < 8 and len(pairs) < 31:
            for cc in range(len(e) // 8):
                if len(pairs) >= 31:
                    break
                pairs.append([(cc * 8 + uu, (ll + oo) & 7) for uu, ll in _QHI])
            oo += 1
        if len(pairs) != 31:
            raise ValueError('aft frame too short')
        n = bytearray(32)
        for oo in range(31):
            for ll, (cc, uu) in enumerate(pairs[oo]):
                n[oo] |= ((e[cc] >> uu) & 1) << ll
        n[31] = 1
        i = bytearray(32)
        s = self.iv
        for oo in range(0, 32, 16):
            s = self._block(_mve(bytes(n[oo:oo + 16]), s))
            i[oo:oo + 16] = s
        a = bytearray(e)
        for oo in range(31):
            for ll, (cc, uu) in enumerate(pairs[oo]):
                a[cc] = (a[cc] & (~(1 << uu) & 255)) | (((i[oo] >> ll) & 1) << uu)
        return bytes(i[31:32]) + bytes(a)


def _khi(t, e, r, n, i=b''):
    s = _sc32(r)
    a = _sm3(_ZV + s + _ZV)
    o = _l_dollar_r(t, a)
    c = _gve32(_bft(s[2:4]))
    u = (bytes(i) + o)[::-1]
    u = bytes(u[f] ^ c[f % 4] for f in range(len(u)))
    l = struct.pack('<Q', n & _M64)
    x = bytes([_bft(_ZV) & 255]) + l + u + s[2:4]
    d = b''.join(_sc32(v ^ e) for v in [5, 3394194221, 1124955465, 749647167, 1456237858])
    return base64.b64encode(d + s[:2] + bytes([0, 1]) + _Aft(e).encrypt(x)).decode('ascii')


def _whi(query_str, body, khronos, device_id, counter=1, rnd12=None):
    if rnd12 is None:
        rnd12 = os.urandom(12)
    o = _sm3(query_str.encode('utf-8'))
    c = hashlib.md5(bytes(body)).digest() if body else bytes(16)
    u = _yhi(o, c, khronos)
    l = [struct.unpack_from('<I', rnd12, h * 4)[0] & 2147483647 for h in range(3)]
    x = bytes(8)
    d = _pb([
        (1, bytes.fromhex('2d4b4fca49750d433fb5ae2c226dcc56'), 'bytes'),
        (2, 5, 'sint'), (3, l[0], 'sint'), (4, '8662', 'string'),
        (5, device_id, 'string'), (6, '646637794', 'string'),
        (8, 'v04.10.03-ml-android', 'string'), (9, 67764992, 'sint'),
        (10, x, 'bytes'), (12, khronos, 'sint'), (13, u, 'bytes'),
        (14, o[:6], 'bytes'),
        (15, _pb([(1, counter, 'sint'), (2, 694367, 'sint'), (3, 694367, 'sint'),
                  (5, 694367, 'sint')]), 'message'),
        (17, khronos, 'sint'),
    ])
    f = 0x1800000100000000 | ((o[0] & 63) << 46) | ((u[0] & 63) << 40) | l[2]
    return {
        'x-medusa': _khi(d, khronos, l[1], f, x),
        'x-argus': base64.b64encode(_sc32(khronos)).decode('ascii'),
        'x-ladon': base64.b64encode(_gve32(khronos)).decode('ascii'),
    }


# --------------------------------------------------------------------------
# 传输与设备注册
# --------------------------------------------------------------------------

_DEVICE = {'device_id': '', 'iid': ''}
_DEVICE_LOCK = threading.Lock()
_COUNTER = {'device': None, 'n': 0}
_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _http(url, data=None, headers=None, timeout=20):
    h = {'User-Agent': UA_713}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h,
                                 method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _cache_get(key):
    with _CACHE_LOCK:
        ent = _CACHE.get(key)
        if ent and time.time() - ent[0] < CACHE_TTL:
            return ent[1]
    return None


def _cache_put(key, value):
    with _CACHE_LOCK:
        if len(_CACHE) > 256:
            _CACHE.clear()
        _CACHE[key] = (time.time(), value)
    return value


def _params():
    p = dict(BASE_PARAMS)
    p['device_id'] = _DEVICE['device_id']
    p['iid'] = _DEVICE['iid']
    return p


def _valid_id(v):
    return isinstance(v, str) and v.isdigit() and not v.startswith('0') and 10 <= len(v) <= 20


def _js_json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _register_device():
    now_ms = int(time.time() * 1000)
    now_s = now_ms // 1000
    cdid = str(uuid.uuid4())
    openudid = os.urandom(8).hex()
    header = {
        'aid': 8662,
        'app_name': 'novelread',
        'package': 'com.phoenix.read',
        'display_name': '红果短剧',
        'app_version': '7.1.3.32',
        'version_code': 71332,
        'update_version_code': 71332,
        'manifest_version_code': 71332,
        'channel': 'update_64',
        'os': 'Android',
        'os_version': '16',
        'os_api': 36,
        'device_model': '25053RT47C',
        'device_brand': 'Redmi',
        'device_manufacturer': 'Xiaomi',
        'resolution': '1280*2772',
        'density_dpi': 520,
        'language': 'zh',
        'access': 'wifi',
        'sdk_version': '3.9.0',
        'sdk_target_version': 29,
        'timezone': 8,
        'tz_name': 'Asia/Shanghai',
        'tz_offset': 28800,
        'region': 'CN',
        'cdid': cdid,
        'openudid': openudid,
        'clientudid': str(uuid.uuid4()),
        'req_id': str(uuid.uuid4()),
    }
    payload = {'magic_tag': 'ss_app_log', 'header': header, '_gen_time': now_ms}
    body = _ttencrypt(_js_json(payload), os.urandom(32))
    q = _params()
    q['iid'] = ''
    q['device_id'] = ''
    q['cdid'] = cdid
    q['openudid'] = openudid
    q['ts'] = str(now_s)
    q['_rticket'] = str(now_ms)
    qs = _ift(q)
    headers = {
        'Content-Type': 'application/octet-stream;tt-data=a',
        'x-ss-stub': hashlib.md5(body).hexdigest().upper(),
        'x-khronos': str(now_s),
        'x-ss-req-ticket': str(now_ms),
        'x-gorgon': _gorgon(qs, body, now_s, _RND.getrandbits(16)),
    }
    status, raw = _http(API_REGISTER + '?' + qs, data=body, headers=headers, timeout=10)
    obj = json.loads(raw.decode('utf-8', 'replace'), parse_int=str)
    did = obj.get('device_id_str') or obj.get('device_id')
    iid = obj.get('install_id_str') or obj.get('install_id')
    if status != 200 or not _valid_id(str(did)) or not _valid_id(str(iid)):
        raise RuntimeError('device register failed: HTTP %s' % status)
    _DEVICE['device_id'] = str(did)
    _DEVICE['iid'] = str(iid)
    return _DEVICE


def _ensure_device(force=False):
    with _DEVICE_LOCK:
        if force or not _valid_id(_DEVICE['device_id']):
            _register_device()
    return _DEVICE


def _params743():
    p = _params()
    p['channel'] = 'update_64'
    p['version_code'] = '74332'
    p['version_name'] = '7.4.3.32'
    p['manifest_version_code'] = '74332'
    p['update_version_code'] = '74332'
    p['pv_player'] = '74332'
    return p


def _next_counter(device_id):
    if _COUNTER['device'] != device_id:
        _COUNTER['device'] = device_id
        _COUNTER['n'] = 0
    _COUNTER['n'] += 1
    return _COUNTER['n']


def _jhi(body, endpoint, extra):
    n = _params743()
    now_ms = int(time.time() * 1000)
    now_s = now_ms // 1000
    trace = os.urandom(16).hex()
    for o in range(128):
        c = now_ms + o
        q = dict(n)
        q.update(extra)
        q['ts'] = str(now_s)
        q['_rticket'] = str(c)
        qs = _ift(q)
        url = endpoint + '?' + qs
        if _sign_branch(url, body, now_s) == 0:
            headers = {
                'User-Agent': UA_743,
                'Content-Encoding': 'gzip',
                'Content-Type': 'application/json; charset=UTF-8',
                'Accept': 'application/json; charset=utf-8,application/x-protobuf',
                'x-khronos': str(now_s),
                'x-ss-req-ticket': str(c),
                'x-ss-stub': hashlib.md5(body).hexdigest().upper(),
                'x-gorgon': _gorgon(qs, body, now_s, _RND.getrandbits(16)),
                'x-helios': _helios(now_s, '646637794'),
                'x-xs-from-web': '0',
                'sdk-version': '2',
                'lc': '101',
                'x-ss-dp': '8662',
                'passport-sdk-version': '5051452',
                'x-vc-bdturing-sdk-version': '4.0.3.cn',
                'X-Tt-Store-Region': 'cn',
                'X-Tt-Store-Region-Src': 'did',
                'x-reading-request': '%d-%d' % (c, _RND.randint(0, 2000000000)),
                'x-tt-trace-id': '00-%s-%s-01' % (trace, trace[:16]),
            }
            headers.update(_whi(qs, body, now_s, n['device_id'],
                                counter=_next_counter(n['device_id'])))
            return url, headers
    raise RuntimeError('player sign failed')


def _signed_post(endpoint, extra, body_obj, label, parse_fn):
    _ensure_device()
    body = gzip.compress(_js_json(body_obj))
    last = ''
    for attempt in range(2):
        url, headers = _jhi(body, endpoint, extra)
        status, raw = _http(url, data=body, headers=headers, timeout=20)
        text = raw.decode('utf-8', 'replace')
        retryable = status in (401, 403)
        if status == 200:
            if not text.strip():
                last = 'HTTP 200 empty body'
                retryable = True
            else:
                try:
                    obj = json.loads(text)
                except Exception:
                    obj = None
                if not isinstance(obj, dict):
                    last = 'HTTP 200 not a JSON object'
                else:
                    code = None
                    base_resp = obj.get('BaseResp') or {}
                    for cand in (obj.get('Code'), obj.get('code'), obj.get('status_code'),
                                 base_resp.get('StatusCode')):
                        try:
                            cc = int(cand)
                        except Exception:
                            continue
                        if cc != 0:
                            code = cc
                            break
                    if code is not None:
                        last = 'HTTP 200 biz code %s' % code
                        retryable = code in (401, 403, 101000)
                    else:
                        try:
                            return parse_fn(obj)
                        except Exception as ex:
                            last = 'parse: %s' % ex
        else:
            last = 'HTTP %s' % status
        if attempt == 0 and retryable:
            _ensure_device(force=True)
    raise RuntimeError('%s failed: %s' % (label, last))


# --------------------------------------------------------------------------
# 播放地址解析（spade 解密）与搜索/详情/片库接口
# --------------------------------------------------------------------------

def _spade_url(t, seed):
    r = str(t or '')
    if not r:
        return ''
    n = base64.b64decode(r)
    if len(n) < 5:
        raise ValueError('spade url too short')
    if n[0] != 168 or n[2] != 1 or n[3] != 0:
        raise ValueError('spade url header error')
    blocks = ((len(n) - 4) // 16) * 16
    if not blocks:
        raise ValueError('spade url no block')
    a = hashlib.sha512(bytes(seed)).digest()
    o = hashlib.sha512(a + _TT_KEYMAT).digest()
    u = _aes_cbc_decrypt(o[:16], o[16:32], n[4:4 + blocks], unpad=False)
    if u:
        l = u[-1]
        if 1 <= l <= 16 and l <= len(u):
            u = u[:-l]
    while u and u[-1] == 0:
        u = u[:-1]
    return u.decode('utf-8')


def _spade_key(spade_a):
    e = base64.b64decode(str(spade_a).replace('-', '+').replace('_', '/'))
    if len(e) < 3:
        raise ValueError('spade_a too short')
    r = len(e) - (e[0] ^ e[1] ^ e[2]) + 47
    r = min(r, len(e) - 1)
    if r < 33:
        raise ValueError('spade_a key length invalid')
    n = bytearray(e[1:1 + r])
    i_, s_ = 85, 246
    for a in range(r):
        o = n[a]
        c = i_ if a & 1 else s_
        if a & 1:
            i_ = o
        else:
            s_ = o
        u = bin(a).count('1')
        n[a] = (-21 - u + (c ^ o)) & 255
    return bytes.fromhex(bytes(n[1:33]).decode('ascii'))


def _pve(t):
    t = str(t or '')
    m = {'1920': 1080, '1280': 720, '1024': 576, '960': 540, '854': 480, '640': 360}
    if t in m:
        return m[t]
    mm = re.search(r'(2160|1440|1080|720|576|540|480|360)', t)
    return int(mm.group(1)) if mm else 0


def _zhi_fb(t):
    if isinstance(t, str):
        try:
            o = json.loads(t)
            return o.get('fallback_api') or t
        except Exception:
            return t
    if isinstance(t, list):
        return str(t[0]) if t else ''
    if isinstance(t, dict):
        return t.get('fallback_api') or ''
    return ''


def _fetch_video_url(vid):
    def parse_fn(obj):
        r = obj.get('data') or {}
        node = r if 'video_model' in r else r.get(str(vid))
        if not isinstance(node, dict):
            raise ValueError('video_model missing node')
        vm = node.get('video_model')
        if isinstance(vm, str):
            vm = json.loads(vm)
        if not isinstance(vm, dict):
            raise ValueError('video_model empty')
        fb = _zhi_fb(vm.get('fallback_api'))
        if not re.match(r'^https?://', fb or ''):
            raise ValueError('fallback api empty')
        status, raw = _http(fb, timeout=20)
        if status != 200:
            raise ValueError('fallback HTTP %s' % status)
        info = (json.loads(raw.decode('utf-8', 'replace')).get('video_info') or {}).get('data') or {}
        vlist = info.get('video_list')
        rows = []
        if isinstance(vlist, dict):
            for k, item in vlist.items():
                if not isinstance(item, dict):
                    continue
                q = str(item.get('quality_desc') or item.get('height') or item.get('vheight')
                        or item.get('quality') or k)
                if item.get('main_url') and re.match(r'^video_\d+$', k):
                    rows.append((k, q, item))
        rows.sort(key=lambda x: -_pve(x[1] or x[0]))
        if not rows:
            raise ValueError('no quality rows')
        seed_b64 = info.get('key_seed')
        seed = base64.b64decode(seed_b64) if seed_b64 else b''
        playable = []
        for k, q, item in rows:
            url = str(item.get('main_url') or '')
            try:
                if seed:
                    url = _spade_url(url, seed)
                elif not re.match(r'^https?://', url):
                    url = base64.b64decode(url).decode('utf-8')
            except Exception:
                continue
            if not re.match(r'^https?://', url or ''):
                continue
            key = None
            if item.get('spade_a'):
                try:
                    key = _spade_key(item['spade_a'])
                except Exception:
                    continue
                if len(key) != 16:
                    continue
            playable.append((_pve(q or k), url, key.hex() if key else ''))
        if not playable:
            raise ValueError('no playable row')
        # 选档：优先 ≤720 里最高的一档（码率低、代理供得上）；全是高档时取最低档
        under = [p for p in playable if 0 < p[0] <= 720]
        if under:
            chosen = max(under, key=lambda p: p[0])
        else:
            known = [p for p in playable if p[0] > 0]
            chosen = min(known, key=lambda p: p[0]) if known else playable[0]
        return chosen[1], chosen[2]

    body = {
        'video_id': str(vid),
        'content_type': 1004,
        'biz_param': {
            'detail_page_version': 0,
            'device_level': 4,
            'disable_digg_stat': False,
            'disable_video_relate_book': False,
            'from_video_id': '',
            'need_all_video_definition': True,
            'need_mp4_align': False,
            'use_os_player': False,
            'use_server_dns': True,
            'use_server_dns_scene': 'cold_start_stage',
            'source': 4,
            'video_platform': 3,
        },
    }
    return _signed_post(API_MODEL, {}, body, 'video model', parse_fn)


_SEASON_SUFFIX = re.compile(r'第[0-9一二三四五六七八九十百]+[季部]$')


def _title_norm(s):
    s = re.sub(r'[《》\s]+', '', str(s or ''))
    return _SEASON_SUFFIX.sub('', s)


def _relevant_rows(rows, keyword):
    """搜索相关性收口：接口会把不相干的真短剧当推荐塞进来，这里按片名与
    搜索词的包含关系只留真匹配；一条都不匹配时只留第一条兜底。"""
    q = _title_norm(keyword)
    if not q or len(rows) <= 1:
        return rows
    hits = []
    for r in rows:
        t = _title_norm(r.get('vod_name'))
        if t and (q in t or t in q):
            hits.append(r)
    return hits if hits else rows[:1]


def _search_rows(keyword, page):
    _ensure_device()
    now_ms = int(time.time() * 1000)
    now_s = now_ms // 1000
    offset = str((int(page) - 1) * 100)
    built = None
    for o in range(32):
        rticket = now_ms + o
        p = _params()
        p['bookshelf_search_plan'] = '1'
        p['use_correct'] = 'true'
        p['query'] = keyword
        p['count'] = '100'
        p['tab_type'] = '11'
        p['offset'] = offset
        p['ts'] = str(now_s)
        p['_rticket'] = str(rticket)
        qs = _ift(p)
        url = API_SEARCH + '?' + qs
        if _sign_branch(url, None, now_s) != 1:
            headers = {
                'x-khronos': str(now_s),
                'x-ss-req-ticket': str(rticket),
                'x-gorgon': _gorgon(qs, None, now_s, _RND.getrandbits(16)),
                'x-helios': _helios(now_s),
                'x-medusa': _medusa_search(url, None, now_s, p['device_id'], '7.1.3.32'),
                'x-ladon': base64.b64encode(_gve32(now_s)).decode('ascii'),
                'x-argus': base64.b64encode(_sc32(now_s)).decode('ascii'),
                'x-xs-from-web': '0',
                'x-tt-request-tag': 't=0;n=0',
                'sdk-version': '2',
                'passport-sdk-version': '50561',
                'x-vc-bdturing-sdk-version': '3.7.2.cn',
            }
            built = (url, headers)
            break
    if built is None:
        raise RuntimeError('search sign failed')
    url, headers = built
    status, raw = _http(url, headers=headers, timeout=20)
    text = raw.decode('utf-8', 'replace')
    if status != 200 or not text.strip():
        raise RuntimeError('search HTTP %s' % status)
    obj = json.loads(text)
    if obj.get('code') != 0:
        raise RuntimeError('search code %s' % obj.get('code'))
    tab = None
    for t in obj.get('search_tabs') or []:
        if isinstance(t, dict) and t.get('tab_type') == 11:
            tab = t
            break
    rows = []
    if tab:
        for item in tab.get('data') or []:
            vd = item.get('video_data') or []
            if not vd:
                continue
            v = vd[0]
            sid = str(v.get('series_id') or '')
            if not sid.isdigit():
                continue
            if v.get('content_type') not in (1, 1004):
                continue
            if v.get('use_video_model') is not True or v.get('video_platform') != 3:
                continue
            if v.get('vertical') is not True:
                continue
            epc = v.get('episode_cnt') or 0
            if epc < 1:
                continue
            rows.append({
                'vod_id': sid,
                'vod_name': v.get('title') or '',
                'vod_pic': v.get('cover') or '',
                'vod_remarks': '全%d集' % epc,
            })
    return _relevant_rows(rows, keyword)


def _detail_vod(series_id):
    def parse_fn(obj):
        vd = (obj.get('data') or {}).get('video_data')
        if not vd:
            raise ValueError('empty detail')
        eps = []
        for it in vd.get('video_list') or []:
            vid = str(it.get('vid') or '')
            if vid:
                eps.append('第%d集$%s' % (it.get('vid_index') or 0, vid))
        info = {
            'vod_id': str(vd.get('series_id') or series_id),
            'vod_name': vd.get('series_title') or '',
            'vod_pic': vd.get('series_cover') or '',
            'vod_content': vd.get('series_intro') or '',
            'vod_remarks': '全%s集' % vd.get('episode_cnt', ''),
            'vod_year': '',
            'type_name': '',
            'vod_play_from': '红果',
            'vod_play_url': '#'.join(eps),
        }
        try:
            schema = json.loads(vd.get('category_schema') or '[]')
            info['type_name'] = ' / '.join(
                s.get('show_name', '') for s in schema if s.get('show_name'))
        except Exception:
            pass
        return info

    return _signed_post(API_DETAIL, {},
                        {'biz_param': {'detail_page_version': 0, 'device_level': 3,
                                       'from_video_id': '', 'need_all_video_definition': True,
                                       'need_mp4_align': False, 'source': 4,
                                       'use_os_player': False, 'use_video_detail_cache': False,
                                       'video_platform': 3},
                         'series_id': str(series_id)},
                        'detail', parse_fn)


def _site_json(path, loader_key, extra_query=''):
    url = 'https://hongguoduanju.com' + path + '?__loader=' + urllib.parse.quote(
        loader_key, safe='') + '&__ssrDirect=true' + extra_query
    req = urllib.request.Request(url, headers={'User-Agent': UA_713})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode('utf-8', 'replace'))


def _row_from_item(item):
    sid = item.get('series_id')
    if not sid:
        return None
    remarks = item.get('episode_right_text') or ''
    if not remarks and item.get('episode_cnt'):
        remarks = '全%s集' % item['episode_cnt']
    if not remarks and item.get('rating'):
        remarks = '%s分' % item['rating']
    return {
        'vod_id': str(sid),
        'vod_name': item.get('series_name') or '',
        'vod_pic': item.get('series_cover') or '',
        'vod_remarks': remarks,
    }


def _home_items():
    obj = _site_json('/category/real-drama', 'category_$')
    rows = []
    for item in obj.get('recommendList') or []:
        row = _row_from_item(item)
        if row:
            rows.append(row)
    return rows


def _rank_items(route):
    obj = _site_json('/rank/' + route, 'rank_' + route + '/page')
    rows = []
    for item in (obj.get('content') or {}).get('rankList') or []:
        sid = item.get('seriesId') or item.get('id')
        if not sid:
            continue
        rows.append({
            'vod_id': str(sid),
            'vod_name': item.get('title') or '',
            'vod_pic': item.get('cover') or '',
            'vod_remarks': item.get('primaryMetricText') or item.get('heatText') or '',
        })
    return rows


def _category_items(route, genre, page):
    path = '/category/' + route + (('/' + genre) if genre else '')
    obj = _site_json(path, 'category_$', ('&page=%d' % page) if page > 1 else '')
    rows = []
    for item in obj.get('recommendList') or []:
        row = _row_from_item(item)
        if row:
            rows.append(row)
    total_pages = (obj.get('pagination') or {}).get('totalPages') or (1 if rows else page)
    return rows, total_pages


# --------------------------------------------------------------------------
# 本机代理：CDN MP4 是加密样本流，壳播不了直链，代理在本机边取边解再回吐
# --------------------------------------------------------------------------

_SERVER_STARTED = False
_SERVER_PORT = 0
_SERVER_LOCK = threading.Lock()
_PREP_CACHE = {}
_CHUNK_CACHE = {}
_PROXY_LOCK = threading.Lock()
_PROXY_CHUNK = 1024 * 1024


def _read_box(t, e):
    if e < 0 or e + 8 > len(t):
        return None
    size = struct.unpack_from('>I', t, e)[0]
    typ = bytes(t[e + 4:e + 8]).decode('latin-1')
    header = 8
    if size == 1:
        if e + 16 > len(t):
            return None
        size = struct.unpack_from('>Q', t, e + 8)[0]
        if size > (1 << 63):
            return None
        header = 16
    elif size == 0:
        size = len(t) - e
    if size < header or e + size > len(t):
        return None
    return {'offset': e, 'size': size, 'type': typ, 'header': header, 'bodyStart': e + header}


def _find_box(t, typ, start=0):
    # 语义与逐字节扫描完全一致（返回 start 之后第一个能解析成该类型盒子的位置），
    # 但用 bytes.find 跳到类型字节出现处再校验，避免逐字节 _read_box 的百万级调用。
    tb = typ.encode('latin-1') if isinstance(typ, str) else bytes(typ)
    n = max(0, start)
    i = t.find(tb, n + 4)
    while i >= 4:
        b = _read_box(t, i - 4)
        if b and b['type'] == typ:
            return b
        i = t.find(tb, i + 1)
    return None


def _box_body(t, typ, start=0):
    b = _find_box(t, typ, start)
    if not b:
        return None
    return bytes(t[b['bodyStart']:b['offset'] + b['size']])


def _u64be(t, e):
    v = struct.unpack_from('>Q', t, e)[0]
    if v > (1 << 63):
        raise ValueError('MP4 offset too large')
    return v


def _parse_trak(t, trak_box):
    stbl = _find_box(t, 'stbl', trak_box['bodyStart'])
    if not stbl:
        return None
    stsz = _box_body(t, 'stsz', stbl['bodyStart'])
    stsc = _box_body(t, 'stsc', stbl['bodyStart'])
    co = _find_box(t, 'stco', stbl['bodyStart']) or _find_box(t, 'co64', stbl['bodyStart'])
    saiz = _box_body(t, 'saiz', stbl['bodyStart'])
    saio = _box_body(t, 'saio', stbl['bodyStart'])
    if not stsz or not stsc or not co or not saiz or not saio:
        return None
    if len(stsz) < 12 or len(stsc) < 8 or len(saiz) < 9 or len(saio) < 8:
        return None
    sample_size = struct.unpack_from('>I', stsz, 4)[0]
    count = struct.unpack_from('>I', stsz, 8)[0]
    if count > 1000000:
        raise ValueError('sample index too large')
    if sample_size:
        sizes = [sample_size] * count
    else:
        if 12 + count * 4 > len(stsz):
            return None
        sizes = list(struct.unpack_from('>%dI' % count, stsz, 12))
    if len(sizes) != count:
        return None
    x = struct.unpack_from('>I', t, co['bodyStart'] + 4)[0] if co['bodyStart'] + 8 <= co['offset'] + co['size'] else 0
    esz = 8 if co['type'] == 'co64' else 4
    if co['bodyStart'] + 8 + x * esz > co['offset'] + co['size']:
        return None
    if co['type'] == 'co64':
        offsets = list(struct.unpack_from('>%dQ' % x, t, co['bodyStart'] + 8)) if x else []
        if any(v > (1 << 63) for v in offsets):
            raise ValueError('MP4 offset too large')
    else:
        offsets = list(struct.unpack_from('>%dI' % x, t, co['bodyStart'] + 8)) if x else []
    f = struct.unpack_from('>I', stsc, 4)[0]
    stsc_entries = []
    for w in range(f):
        pos = 8 + w * 12
        if pos + 8 > len(stsc):
            return None
        stsc_entries.append((struct.unpack_from('>I', stsc, pos)[0],
                             struct.unpack_from('>I', stsc, pos + 4)[0]))
    spc = []
    if all(stsc_entries[i][0] <= stsc_entries[i + 1][0] for i in range(len(stsc_entries) - 1)):
        ei = 0
        v = 0
        for ci in range(len(offsets)):
            while ei < len(stsc_entries) and stsc_entries[ei][0] <= ci + 1:
                v = stsc_entries[ei][1]
                ei += 1
            spc.append(v)
    else:
        for ci in range(len(offsets)):
            v = 0
            for first_chunk, per in stsc_entries:
                if first_chunk <= ci + 1:
                    v = per
            spc.append(v)
    m = saiz[4]
    g = struct.unpack_from('>I', saiz, 5)[0]
    if g != count:
        raise ValueError('aux index mismatch')
    if struct.unpack_from('>I', saiz, 0)[0] & 16777215 or struct.unpack_from('>I', saio, 0)[0] & 16777215:
        raise ValueError('aux format unsupported')
    if m:
        aux_sizes = [m] * g
    else:
        aux_sizes = [saiz[9 + w] for w in range(g) if 9 + w < len(saiz)]
    if len(aux_sizes) != g or any(v != 8 for v in aux_sizes):
        raise ValueError('encrypted sample format unsupported')
    entry_size = 8 if (struct.unpack_from('>I', saio, 0)[0] >> 24) == 1 else 4
    if not struct.unpack_from('>I', saio, 4)[0] or 8 + entry_size > len(saio):
        return None
    aux_offset = _u64be(saio, 8) if entry_size == 8 else struct.unpack_from('>I', saio, 8)[0]
    return {'sizes': sizes, 'offsets': offsets, 'samplesPerChunk': spc,
            'auxOffset': aux_offset, 'auxSizes': aux_sizes, 'sampleCount': count}


def _build_sample_index(t, tracks):
    out = []
    for tr in tracks:
        i = 0
        s = 0
        total_aux = sum(max(v, 8) for v in tr['auxSizes'])
        if tr['auxOffset'] < 0 or tr['auxOffset'] + total_aux > len(t):
            raise ValueError('aux data out of range')
        aux = bytes(t[tr['auxOffset']:tr['auxOffset'] + total_aux])
        for ci in range(len(tr['offsets'])):
            u = tr['offsets'][ci]
            per = tr['samplesPerChunk'][ci] or 0
            for _ in range(per):
                if i >= tr['sampleCount']:
                    break
                d = tr['sizes'][i]
                f = max(tr['auxSizes'][i] or 8, 8)
                if s + f > len(aux):
                    raise ValueError('sample index out of range')
                iv = bytearray(16)
                iv[:min(8, f)] = aux[s:s + min(8, f)]
                out.append({'start': u, 'end': u + d, 'iv': bytes(iv)})
                u += d
                i += 1
                s += f
        if i != tr['sampleCount']:
            raise ValueError('sample index incomplete')
    out.sort(key=lambda x: x['start'])
    return out


def _strip_sinf(a):
    e = 0
    while True:
        idx = a.find(b'sinf', e)
        if idx < 0:
            return
        if idx < 4:
            e = idx + 4
            continue
        size = struct.unpack_from('>I', a, idx - 4)[0]
        end = idx - 4 + size
        if 8 <= size < 50000 and end <= len(a):
            a[idx:idx + 4] = b'free'
            for i in range(idx + 4, end):
                a[i] = 0
            e = end
        else:
            e = idx + 4


def _build_header(t, key):
    moov = _find_box(t, 'moov')
    if not moov:
        raise ValueError('MP4 missing moov')
    inner = bytes(t[moov['bodyStart']:moov['offset'] + moov['size']])
    infos = []
    pos = 0
    while True:
        trak = _find_box(inner, 'trak', pos)
        if not trak:
            break
        u = bytes(inner[trak['offset']:trak['offset'] + trak['size']])
        tb = _read_box(u, 0)
        info = _parse_trak(u, tb) if tb else None
        if info:
            infos.append(info)
        elif key and (_find_box(u, 'encv') or _find_box(u, 'enca')):
            raise ValueError('MP4 missing encrypted sample index')
        pos = trak['offset'] + trak['size']
    samples = _build_sample_index(t, infos) if key else []
    if key and not samples:
        raise ValueError('MP4 missing encrypted sample index')
    a = bytearray(t[:moov['offset'] + moov['size']])
    for name in ('encv', 'enca'):
        start = 0
        while True:
            b = _find_box(bytes(a), name, start)
            if not b:
                break
            ub = bytes(a[b['offset']:b['offset'] + b['size']])
            frma = _box_body(ub, 'frma')
            if not frma or len(frma) != 4:
                raise ValueError('MP4 missing original format')
            a[b['offset'] + 4:b['offset'] + 8] = frma
            start = b['offset'] + b['size']
    _strip_sinf(a)
    return bytes(a), samples


_JAVA = {}


def _java_env():
    if 'cls' in _JAVA:
        return _JAVA['cls']
    from java import jclass
    cls = {
        'Cipher': jclass('javax.crypto.Cipher'),
        'SecretKeySpec': jclass('javax.crypto.spec.SecretKeySpec'),
        'IvParameterSpec': jclass('javax.crypto.spec.IvParameterSpec'),
        'B64': jclass('java.util.Base64'),
    }
    cls['dec'] = cls['B64'].getDecoder()
    cls['enc'] = cls['B64'].getEncoder()
    _JAVA['cls'] = cls
    return cls


def _decrypt_range_java(data, base, media_key, prep):
    import base64 as _b64l
    cls = _java_env()
    Cipher = cls['Cipher']
    jdec = cls['dec']
    jenc = cls['enc']

    def to_jb(b):
        return jdec.decode(_b64l.b64encode(b).decode('ascii'))

    def to_py(jb):
        return _b64l.b64decode(jenc.encodeToString(jb))

    out = bytearray(data)
    header = prep['header']
    if base < len(header):
        end = min(base + len(out), len(header))
        out[0:end - base] = header[base:end]
    ks = cls['SecretKeySpec'](to_jb(media_key), 'AES')
    cipher = Cipher.getInstance('AES/CTR/NoPadding')
    samples = prep['samples']
    end = base + len(out)
    idx = 0
    while idx < len(samples) and samples[idx]['end'] <= base:
        idx += 1
    while idx < len(samples):
        smp = samples[idx]
        if smp['start'] >= end:
            break
        c = max(base, smp['start'])
        u = min(end, smp['end'])
        if c < u:
            l = c - smp['start']
            blocks, rem = divmod(l, 16)
            iv = (int.from_bytes(smp['iv'], 'big') + blocks).to_bytes(16, 'big')
            seg = bytes(out[c - base:u - base])
            cipher.init(Cipher.DECRYPT_MODE, ks, cls['IvParameterSpec'](to_jb(iv)))
            dec = to_py(cipher.doFinal(to_jb(bytes(rem) + seg)))
            out[c - base:u - base] = dec[rem:]
        idx += 1
    return bytes(out)


def _decrypt_range_bulk(data, base, media_key, prep):
    import base64 as _b64l
    cls = _java_env()
    Cipher = cls['Cipher']
    jdec = cls['dec']
    jenc = cls['enc']

    def to_jb(b):
        return jdec.decode(_b64l.b64encode(b).decode('ascii'))

    def to_py(jb):
        return _b64l.b64decode(jenc.encodeToString(jb))

    out = bytearray(data)
    header = prep['header']
    if base < len(header):
        end = min(base + len(out), len(header))
        out[0:end - base] = header[base:end]
    samples = prep['samples']
    end = base + len(out)
    jobs = []
    ctr = bytearray()
    idx = 0
    while idx < len(samples) and samples[idx]['end'] <= base:
        idx += 1
    while idx < len(samples):
        smp = samples[idx]
        if smp['start'] >= end:
            break
        c = max(base, smp['start'])
        u = min(end, smp['end'])
        if c < u:
            l = c - smp['start']
            blocks, rem = divmod(l, 16)
            seg_len = u - c
            nblocks = (rem + seg_len + 15) // 16
            v = int.from_bytes(smp['iv'], 'big') + blocks
            koff = len(ctr)
            for _ in range(nblocks):
                ctr += v.to_bytes(16, 'big')
                v += 1
            jobs.append((c, u, koff, rem, seg_len))
        idx += 1
    if jobs:
        cipher = Cipher.getInstance('AES/ECB/NoPadding')
        cipher.init(Cipher.ENCRYPT_MODE, cls['SecretKeySpec'](to_jb(media_key), 'AES'))
        ks = to_py(cipher.doFinal(to_jb(bytes(ctr))))
        for c, u, koff, rem, seg_len in jobs:
            seg = bytes(out[c - base:u - base])
            kseg = ks[koff + rem:koff + rem + seg_len]
            out[c - base:u - base] = (int.from_bytes(seg, 'big') ^ int.from_bytes(kseg, 'big')).to_bytes(seg_len, 'big')
    return bytes(out)


def _decrypt_range(data, base, media_key, prep):
    if media_key:
        try:
            return _decrypt_range_bulk(data, base, media_key, prep)
        except Exception:
            pass
        try:
            return _decrypt_range_java(data, base, media_key, prep)
        except Exception:
            pass
    return _decrypt_range_py(data, base, media_key, prep)


def _decrypt_range_py(data, base, media_key, prep):
    out = bytearray(data)
    header = prep['header']
    if base < len(header):
        end = min(base + len(out), len(header))
        out[0:end - base] = header[base:end]
    if not media_key:
        return bytes(out)
    samples = prep['samples']
    end = base + len(out)
    idx = 0
    while idx < len(samples) and samples[idx]['end'] <= base:
        idx += 1
    while idx < len(samples):
        smp = samples[idx]
        if smp['start'] >= end:
            break
        c = max(base, smp['start'])
        u = min(end, smp['end'])
        if c < u:
            l = c - smp['start']
            blocks, rem = divmod(l, 16)
            iv = (int.from_bytes(smp['iv'], 'big') + blocks).to_bytes(16, 'big')
            seg = bytes(out[c - base:u - base])
            dec = _aes_ctr_crypt(media_key, iv, bytes(rem) + seg)
            out[c - base:u - base] = dec[rem:]
        idx += 1
    return bytes(out)


_CDN_CONN = {}
_CDN_CONN_LOCK = threading.Lock()
_CDN_NO_KEEPALIVE = set()


def _cdn_drop(host):
    conn = _CDN_CONN.pop(host, None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def _range_fetch_once_urllib(url, start, end):
    req = urllib.request.Request(url, headers={
        'Referer': REFERER_CDN,
        'Range': 'bytes=%d-%d' % (start, end),
        'User-Agent': UA_713,
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            crange = resp.headers.get('Content-Range') or ''
            try:
                data = resp.read()
            except Exception as ex:
                data = getattr(ex, 'partial', None) or b''
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            data = e.read()
        except Exception as ex:
            data = getattr(ex, 'partial', None) or b''
        crange = (e.headers.get('Content-Range') or '') if e.headers else ''
    except Exception:
        return 0, b'', ''
    return status, data, crange


def _range_fetch_once(url, start, end):
    # 长连接版：同一 CDN 主机复用一条 HTTPS 连接（建一次用到底），
    # 避免每段都重新握手——电视盒子上反复建连接慢得要命。
    # 若某主机直连建不起来（连响应都拿不到），该主机自动退回 urllib 老路。
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname
    if not host or host in _CDN_NO_KEEPALIVE:
        return _range_fetch_once_urllib(url, start, end)
    path = parts.path or '/'
    if parts.query:
        path += '?' + parts.query
    headers = {
        'Referer': REFERER_CDN,
        'Range': 'bytes=%d-%d' % (start, end),
        'User-Agent': UA_713,
    }
    with _CDN_CONN_LOCK:
        conn = _CDN_CONN.get(host)
        if conn is None:
            conn = http.client.HTTPSConnection(host, timeout=20)
            _CDN_CONN[host] = conn
        try:
            conn.request('GET', path, headers=headers)
            resp = conn.getresponse()
        except Exception:
            _cdn_drop(host)
            _CDN_NO_KEEPALIVE.add(host)
            return _range_fetch_once_urllib(url, start, end)
        status = resp.status
        crange = resp.getheader('Content-Range') or ''
        try:
            data = resp.read()
        except Exception as ex:
            data = getattr(ex, 'partial', None) or b''
            _cdn_drop(host)
            return status, data, crange
        if getattr(resp, 'will_close', False):
            _cdn_drop(host)
        return status, data, crange


def _range_fetch(url, start, end):
    # CDN 偶发提前断流（少给尾巴几 KB）：单次读不全不算失败，
    # 从断点续拉缺口，拼满整段再返回（最多续拉 8 次）。
    got = bytearray()
    total = None
    for _ in range(12):
        want = end if total is None else min(end, total - 1)
        cur = start + len(got)
        if got and cur > want:
            break
        status, data, crange = _range_fetch_once(url, cur, want)
        if status == 0:
            time.sleep(0.3)
            continue
        m = re.match(r'^bytes (\d+)-(\d+)/(\d+)$', crange)
        if status != 206 or not m:
            raise RuntimeError('CDN range unsupported: HTTP %s' % status)
        s, a, total = (int(m.group(i)) for i in (1, 2, 3))
        if s != cur:
            raise RuntimeError('CDN range start mismatch')
        take = a - s + 1
        if len(data) > take:
            data = data[:take]
        got += data
        if len(got) <= want - start:
            time.sleep(0.3)
    if total is None:
        raise RuntimeError('CDN range unsupported')
    want_len = min(end, total - 1) - start + 1
    if len(got) != want_len:
        raise RuntimeError('CDN range incomplete')
    return bytes(got), total


_URL_CACHE = {}
_URL_TTL = 1200


def _fetch_video_url_cached(ep):
    now = time.time()
    hit = _URL_CACHE.get(ep)
    if hit and now - hit[0] < _URL_TTL:
        return hit[1], hit[2]
    url, key = _fetch_video_url(ep)
    if url:
        if len(_URL_CACHE) > 64:
            _URL_CACHE.clear()
        _URL_CACHE[ep] = (now, url, key)
    return url, key


def _warm_episode(ep):
    try:
        url, key = _fetch_video_url_cached(ep)
        if url and key:
            _get_prep(url, bytes.fromhex(key))
    except Exception:
        pass


_PREP_BUILDING = {}


def _get_prep(cdn_url, key_bytes):
    ck = 'prep:%s' % cdn_url
    ev = None
    while True:
        with _PROXY_LOCK:
            if ck in _PREP_CACHE:
                return _PREP_CACHE[ck]
            ev = _PREP_BUILDING.get(ck)
            if ev is None:
                ev = threading.Event()
                _PREP_BUILDING[ck] = ev
                break
        ev.wait()
    try:
        return _build_prep(ck, cdn_url, key_bytes)
    finally:
        with _PROXY_LOCK:
            _PREP_BUILDING.pop(ck, None)
        ev.set()


def _build_prep(ck, cdn_url, key_bytes):
    data, total = _range_fetch(cdn_url, 0, 262143)
    if len(data) < 16 or data[4:8] != b'ftyp':
        raise RuntimeError('not MP4')
    n = struct.unpack_from('>I', data, 0)[0]
    if n < 8 or n + 8 > len(data) or data[n + 4:n + 8] != b'moov':
        raise RuntimeError('MP4 head layout unsupported')
    end = n + struct.unpack_from('>I', data, n)[0]
    if end <= n + 8 or end > total or end > 8 * _PROXY_CHUNK:
        raise RuntimeError('MP4 index too large')
    if end > len(data):
        more, _ = _range_fetch(cdn_url, len(data), end - 1)
        data = data + more
    data = data[:end]
    if key_bytes:
        header, samples = _build_header(data, key_bytes)
    else:
        header, samples = data, []
    prep = {'total': total, 'header': header, 'samples': samples}
    with _PROXY_LOCK:
        _PREP_CACHE[ck] = prep
    return prep


def _get_chunk(cdn_url, key_bytes, idx):
    ck = 'chunk:%s:%d' % (cdn_url, idx)
    with _PROXY_LOCK:
        if ck in _CHUNK_CACHE:
            return _CHUNK_CACHE[ck]
    prep = _get_prep(cdn_url, key_bytes)
    start = idx * _PROXY_CHUNK
    end = min(start + _PROXY_CHUNK, prep['total'])
    parts = []
    cur = start
    if cur < len(prep['header']):
        take = min(end, len(prep['header']))
        parts.append(prep['header'][cur:take])
        cur = take
    if cur < end:
        data, _ = _range_fetch(cdn_url, cur, end - 1)
        parts.append(_decrypt_range(data, cur, key_bytes, prep))
    blob = b''.join(parts)
    with _PROXY_LOCK:
        if len(_CHUNK_CACHE) > 32:
            _CHUNK_CACHE.clear()
        _CHUNK_CACHE[ck] = blob
    return blob


def _parse_range(header, total):
    if not header:
        return None
    m = re.match(r'^bytes=(\d*)-(\d*)$', header.strip(), re.I)
    if not m or (not m.group(1) and not m.group(2)):
        return 'invalid'
    if m.group(1):
        start = int(m.group(1))
        end = min(int(m.group(2)), total - 1) if m.group(2) else total - 1
    else:
        start = max(0, total - int(m.group(2)))
        end = total - 1
    if start < 0 or start >= total or start > end:
        return 'invalid'
    return (start, end)


class _ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    def do_HEAD(self):
        self._serve(head_only=True)

    def do_GET(self):
        self._serve(head_only=False)

    def _serve(self, head_only):
        try:
            if urllib.parse.urlsplit(self.path).path == '/danmu':
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                vid = (qs.get('vid') or [''])[0]
                body = _danmu_xml(vid) if re.match(r'^\d+$', vid or '') else b'<?xml version="1.0" encoding="UTF-8"?><i></i>'
                self.send_response(200)
                self.send_header('Content-Type', 'text/xml; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                if not head_only:
                    self.wfile.write(body)
                return
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            cdn_url = (qs.get('u') or [''])[0]
            key_hex = (qs.get('k') or [''])[0]
            if not cdn_url or not key_hex:
                self.send_response(400)
                self.end_headers()
                return
            key_bytes = bytes.fromhex(key_hex)
            prep = _get_prep(cdn_url, key_bytes)
            total = prep['total']
            rng = _parse_range(self.headers.get('Range'), total)
            if rng == 'invalid':
                self.send_response(416)
                self.send_header('Content-Range', 'bytes */%d' % total)
                self.end_headers()
                return
            start, end = rng if rng else (0, total - 1)
            self.send_response(206 if rng else 200)
            self.send_header('Content-Type', 'video/mp4')
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(end - start + 1))
            if rng:
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, total))
            self.end_headers()
            if head_only:
                return
            pos = start
            while pos <= end:
                blob = _get_chunk(cdn_url, key_bytes, pos // _PROXY_CHUNK)
                off = pos - (pos // _PROXY_CHUNK) * _PROXY_CHUNK
                take = min(len(blob) - off, end - pos + 1)
                if take <= 0:
                    break
                self.wfile.write(blob[off:off + take])
                pos += take
        except Exception:
            try:
                self.send_response(502)
                self.end_headers()
            except Exception:
                pass


def _ensure_server():
    global _SERVER_STARTED, _SERVER_PORT
    if _SERVER_STARTED:
        return _SERVER_PORT
    with _SERVER_LOCK:
        if _SERVER_STARTED:
            return _SERVER_PORT
        last_err = None
        for port in PROXY_PORTS:
            try:
                srv = ThreadingHTTPServer(('127.0.0.1', port), _ProxyHandler)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                _SERVER_STARTED = True
                _SERVER_PORT = port
                return port
            except Exception as ex:
                last_err = ex
        raise RuntimeError('local proxy start failed: %s' % last_err)


# --------------------------------------------------------------------------
# Spider
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# 红果2: 官方分类(genre)顶层分类 + 弹幕
# 分类照官方官网 SSR selectorList 现拉同步; 拉不到用上次官方清单兜底, 首页不空。
# --------------------------------------------------------------------------

_GENRE_FALLBACK = [
    ('romance', '爱情'), ('period', '年代'), ('comeback', '逆袭'),
    ('legend', '传奇'), ('growth', '成长'), ('family', '家庭'),
    ('clan', '家族'), ('cute-kids', '萌宝'), ('suspense', '悬疑'),
    ('thriller', '惊悚'), ('horror', '恐怖'), ('supernatural', '志怪'),
    ('costume', '古装'), ('fantasy', '玄幻'), ('wonder', '奇幻'),
    ('urban', '都市'), ('youth', '青春'), ('comedy', '喜剧'),
    ('sci-fi', '科幻'), ('disaster', '灾难'), ('war', '战争'),
    ('variety', '综艺'), ('drama', '剧情'), ('action', '动作'),
    ('adventure', '冒险'),
]
_ROUTE_FILTER = [{'n': '真人剧', 'v': 'real-drama'},
                 {'n': '漫剧', 'v': 'comic-drama'},
                 {'n': 'AI剧', 'v': 'ai-drama'}]


def _genre_list():
    cached = _cache_get('genres')
    if cached:
        return cached
    genres = None
    try:
        obj = _site_json('/category/real-drama', 'category_$')
        items = []
        for sel in obj.get('selectorList') or []:
            for it in sel.get('items') or []:
                gid = str(it.get('selector_item_id') or '')
                name = str(it.get('show_name') or '')
                if re.match(r'^[a-z0-9-]+$', gid) and name:
                    items.append((gid, name))
        if items:
            genres = items
    except Exception:
        genres = None
    if not genres:
        genres = list(_GENRE_FALLBACK)
    return _cache_put('genres', genres)


def _classes2():
    classes = [{'type_id': c['type_id'], 'type_name': c['type_name']} for c in CLASSES]
    for gid, name in _genre_list():
        classes.append({'type_id': 'genre:' + gid, 'type_name': name})
    return classes


def _filters2():
    f = {}
    route_filter = [{'key': 'route', 'name': '类型', 'init': 'real-drama',
                     'value': _ROUTE_FILTER}]
    for gid, _name in _genre_list():
        f['genre:' + gid] = route_filter
    return f


def _xml_escape(t):
    return (str(t).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def _danmu_rows(obj, rows, depth=0):
    if depth > 8 or len(rows) >= 3000:
        return
    if isinstance(obj, dict):
        text = ''
        for k in ('text', 'content', 'comment_text', 'danmaku_text', 'title'):
            v = obj.get(k)
            if isinstance(v, str) and v.strip():
                text = v.strip()
                break
        tsec = None
        for k in ('time_offset', 'offset_ms', 'start_ms', 'play_time_ms',
                  'video_time_ms', 'timestamp_ms', 'time_ms', 'offset',
                  'play_time', 'video_time', 'time'):
            v = obj.get(k)
            if isinstance(v, (int, float)) and v >= 0:
                tsec = v / 1000.0 if v > 3600 else float(v)
                break
        if text and tsec is not None and len(text) <= 100:
            rows.append((tsec, text))
        for v in obj.values():
            _danmu_rows(v, rows, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            _danmu_rows(v, rows, depth + 1)


def _danmu_xml(vid):
    rows = []
    try:
        for win in range(12):
            start_ms = win * 64000
            body = {'start_ms': start_ms, 'end_ms': start_ms + 64000,
                    'count': 200, 'sort_type': 1}
            got = []

            def parse_fn(obj, got=got):
                _danmu_rows(obj, got)
                return got

            try:
                _signed_post(API_DANMU % vid, {}, body, 'danmu', parse_fn)
            except Exception:
                break
            if not got:
                if win >= 2:
                    break
                continue
            rows.extend(got)
    except Exception:
        pass
    seen = set()
    out = ['<?xml version="1.0" encoding="UTF-8"?><i>']
    for tsec, text in sorted(rows):
        key = (round(tsec, 1), text)
        if key in seen:
            continue
        seen.add(key)
        out.append('<d p="%.1f,1,25,16777215,0,0,0,0">%s</d>'
                   % (tsec, _xml_escape(text)))
    out.append('</i>')
    return ''.join(out).encode('utf-8')


class Spider(_BaseSpider):
    def getName(self):
        return '红果2'

    def init(self, extend=''):
        try:
            _ensure_server()
        except Exception:
            pass
        try:
            threading.Thread(target=_ensure_device, daemon=True).start()
        except Exception:
            pass

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        result = {'class': _classes2(), 'filters': _filters2()}
        try:
            result['list'] = _cache_get('home') or _cache_put('home', _home_items())
        except Exception:
            result['list'] = []
        return result

    def homeVideoContent(self):
        try:
            return {'list': _cache_get('home') or _cache_put('home', _home_items())}
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        key = 'cat:%s:%s:%s:%s' % (tid, (extend or {}).get('genre', ''), (extend or {}).get('route', ''), pg)
        cached = _cache_get(key)
        if cached is not None:
            return cached
        if str(tid).startswith('genre:'):
            genre = str(tid)[6:]
            route = (extend or {}).get('route') or 'real-drama'
            if route not in ('real-drama', 'comic-drama', 'ai-drama'):
                route = 'real-drama'
            rows, total_page = _category_items(route, genre, pg)
            result = {'list': rows, 'page': pg, 'pagecount': total_page,
                      'limit': 24, 'total': 999999}
            return _cache_put(key, result)
        entry = None
        for c in CLASSES:
            if c['type_id'] == tid:
                entry = c
                break
        if entry is None:
            return {'list': [], 'page': pg, 'pagecount': pg, 'limit': 24, 'total': 0}
        if 'rank' in entry:
            rows = _rank_items(entry['rank'])
            total_page = 1
            total = len(rows)
        else:
            rows, total_page = _category_items(entry['route'], (extend or {}).get('genre', ''), pg)
            total = 999999
        result = {'list': rows, 'page': pg, 'pagecount': total_page,
                  'limit': 24, 'total': total}
        return _cache_put(key, result)

    def detailContent(self, ids):
        sid = str(ids[0]) if ids else ''
        vod = _cache_get('detail:' + sid)
        if vod is None:
            vod = _cache_put('detail:' + sid, _detail_vod(sid))
        try:
            froms = (vod.get('vod_play_url') or '').split('$$$')
            eps = froms[0].split('#') if froms else []
            if eps:
                ep0 = eps[0].split('$')[-1]
                if ep0:
                    threading.Thread(target=_warm_episode, args=(ep0,), daemon=True).start()
        except Exception:
            pass
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        main_url, key = _fetch_video_url_cached(str(id))
        if not key:
            try:
                port = _ensure_server()
                danmu = 'http://127.0.0.1:%d/danmu?vid=%s' % (
                    port, urllib.parse.quote(str(id), safe=''))
            except Exception:
                danmu = ''
            return {'parse': 0, 'url': main_url, 'header': {},
                    'danmaku': danmu, 'extra': {'danmaku': danmu}}
        try:
            kb = bytes.fromhex(key)
            threading.Thread(target=lambda: _get_prep(main_url, kb), daemon=True).start()
        except Exception:
            pass
        port = _ensure_server()
        proxy = 'http://127.0.0.1:%d/play?u=%s&k=%s' % (
            port, urllib.parse.quote(main_url, safe=''),
            urllib.parse.quote(key, safe=''))
        danmu = 'http://127.0.0.1:%d/danmu?vid=%s' % (
            port, urllib.parse.quote(str(id), safe=''))
        return {'parse': 0, 'url': proxy, 'header': {},
                'danmaku': danmu, 'extra': {'danmaku': danmu}}

    def searchContent(self, key, quick, pg=1):
        rows = _cache_get('search:%s:%s' % (key, pg))
        if rows is None:
            rows = _cache_put('search:%s:%s' % (key, pg),
                              _search_rows(key, int(pg or 1)))
        return {'list': rows}

    def destroy(self):
        return '0'
