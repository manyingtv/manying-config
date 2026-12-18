# -*- coding: utf-8 -*-
"""广西探针1：测电视AES后端、广西分片下载耗时、整片解密耗时。"""
from __future__ import annotations
import hashlib, json, threading, time, urllib.parse, urllib.request

GX_LIST_API = 'https://api2019.gxtv.cn/memberApi/channel/channelList'
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
       '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_report = ['探针启动中']
_lock = threading.Lock()

def _set(lines):
    with _lock:
        _report[:] = lines

def _get(url, headers=None, timeout=20, data=None):
    h = {'User-Agent': _UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def _backend():
    try:
        from Crypto.Cipher import AES
        AES.new(b'\x00' * 16, AES.MODE_ECB).decrypt(b'\x00' * 16)
        return 'Crypto'
    except Exception as e:
        r1 = 'Crypto无'
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(b'\x00' * 16), modes.ECB()).decryptor()
        d.update(b'\x00' * 16) + d.finalize()
        return 'cryptography'
    except Exception:
        pass
    try:
        import ctypes
        for libname in ('libcrypto.so', 'libcrypto.so.3', 'libcrypto.so.1.1'):
            try:
                lib = ctypes.CDLL(libname)
                if lib:
                    return 'libcrypto:' + libname
            except Exception:
                pass
    except Exception:
        pass
    return '纯Python'

def _aes_dec(data, key, mode):
    try:
        from Crypto.Cipher import AES
        return AES.new(key, AES.MODE_ECB).decrypt(data)
    except Exception:
        pass
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
        return d.update(data) + d.finalize()
    except Exception:
        pass
    try:
        import ctypes
        lib = None
        for libname in ('libcrypto.so', 'libcrypto.so.3', 'libcrypto.so.1.1'):
            try:
                lib = ctypes.CDLL(libname)
                break
            except Exception:
                lib = None
        if lib:
            lib.EVP_CIPHER_CTX_new.restype = ctypes.c_void_p
            lib.EVP_aes_128_ecb.restype = ctypes.c_void_p
            cipher = lib.EVP_aes_128_ecb()
            ctx = lib.EVP_CIPHER_CTX_new()
            out = ctypes.create_string_buffer(len(data) + 32)
            olen = ctypes.c_int(0)
            tlen = ctypes.c_int(0)
            lib.EVP_DecryptInit_ex(ctypes.c_void_p(ctx), ctypes.c_void_p(cipher), None, key, b'\x00' * 16)
            lib.EVP_CIPHER_CTX_set_padding(ctypes.c_void_p(ctx), 0)
            lib.EVP_DecryptUpdate(ctypes.c_void_p(ctx), out, ctypes.byref(olen), data, len(data))
            lib.EVP_DecryptFinal_ex(ctypes.c_void_p(ctx), ctypes.byref(out, olen.value), ctypes.byref(tlen))
            lib.EVP_CIPHER_CTX_free(ctypes.c_void_p(ctx))
            return out.raw[:olen.value + tlen.value]
    except Exception:
        pass
    w = _aes_expand_key(key)
    out = b''
    for i in range(0, len(data), 16):
        out += _aes_aes_block(data[i:i + 16], w, decrypt=True)
    return out

def _aes_sbox():
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q
        s = x
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xFF
            s ^= x
        sbox[p] = (s ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv


_aes_SBOX, _aes_INV_SBOX = _aes_sbox()
_aes_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def _aes_expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_aes_SBOX[t[1]] ^ _aes_RCON[i // 4 - 1],
                 _aes_SBOX[t[2]], _aes_SBOX[t[3]], _aes_SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _aes_xtime(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF


def _aes_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _aes_xtime(a)
        b >>= 1
    return r


def _aes_aes_block(block, w, decrypt=False):
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]

    def add_rk(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    def sub(inv=False):
        box = _aes_INV_SBOX if inv else _aes_SBOX
        for r in range(4):
            for c in range(4):
                s[r][c] = box[s[r][c]]

    def shift(inv=False):
        for r in range(1, 4):
            row = [s[r][c] for c in range(4)]
            k = (4 - r) if inv else r
            for c in range(4):
                s[r][c] = row[(c + k) % 4]

    def mix(inv=False):
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            if inv:
                s[0][c] = _aes_mul(a[0], 14) ^ _aes_mul(a[1], 11) ^ _aes_mul(a[2], 13) ^ _aes_mul(a[3], 9)
                s[1][c] = _aes_mul(a[0], 9) ^ _aes_mul(a[1], 14) ^ _aes_mul(a[2], 11) ^ _aes_mul(a[3], 13)
                s[2][c] = _aes_mul(a[0], 13) ^ _aes_mul(a[1], 9) ^ _aes_mul(a[2], 14) ^ _aes_mul(a[3], 11)
                s[3][c] = _aes_mul(a[0], 11) ^ _aes_mul(a[1], 13) ^ _aes_mul(a[2], 9) ^ _aes_mul(a[3], 14)
            else:
                s[0][c] = _aes_mul(a[0], 2) ^ _aes_mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _aes_mul(a[1], 2) ^ _aes_mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _aes_mul(a[2], 2) ^ _aes_mul(a[3], 3)
                s[3][c] = _aes_mul(a[0], 3) ^ a[1] ^ a[2] ^ _aes_mul(a[3], 2)

    if not decrypt:
        add_rk(0)
        for rnd in range(1, 10):
            sub(); shift(); mix(); add_rk(rnd)
        sub(); shift(); add_rk(10)
    else:
        add_rk(10)
        for rnd in range(9, 0, -1):
            sub(True); shift(True); add_rk(rnd); mix(True)
        sub(True); shift(True); add_rk(0)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def _aes_aes_cbc(data, key, decrypt=False):
    # IV 为 16 个 ASCII '0'，PKCS7 填充
    w = _aes_expand_key(key)
    iv = b'0' * 16
    out = b''
    if not decrypt:
        pad = 16 - len(data) % 16
        data = data + bytes([pad]) * pad
        prev = iv
        for i in range(0, len(data), 16):
            blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
            prev = _aes_aes_block(blk, w)
            out += prev
        return out
    prev = iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _aes_aes_block(blk, w, decrypt=True)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
    return out


def _gx_dec(seg, cid, content):
    key = hashlib.md5(('01234568' + cid).encode()).digest()
    blocks = max(sum(map(ord, cid + content)) % 32, 4)
    out = bytearray(seg)
    cur = {}
    pess = []
    for idx in range(0, len(seg) - 187, 188):
        p = seg[idx:idx + 188]
        if p[0] != 0x47:
            continue
        pid = ((p[1] & 0x1f) << 8) | p[2]
        afc = (p[3] >> 4) & 3
        if afc in (0, 2):
            continue
        off = 4 + (1 + p[4] if afc == 3 else 0)
        if off >= 188:
            continue
        if p[1] & 0x40 and p[off:off + 3] == b'\x00\x00\x01' and p[off + 3] >= 0xbc:
            if pid in cur:
                pess.append(cur[pid])
            cur[pid] = {'slots': [], 'data': bytearray()}
        if pid in cur:
            cur[pid]['slots'].append((idx + off, 188 - off))
            cur[pid]['data'] += p[off:]
    pess += list(cur.values())
    for pes in pess:
        data = pes['data']
        hdr = 9 + data[8]
        payload = bytearray(data[hdr:])
        L = len(payload)
        t = L // blocks
        if t == 0:
            continue
        o = t // 2
        r = (L - o - 1) // 16
        if r > 0:
            payload[o:o + r * 16] = _aes_dec(bytes(payload[o:o + r * 16]), key, 'ecb')
        last = bytes(payload[(blocks - 1) * t:blocks * t])
        mid = bytes(payload[t:(blocks - 1) * t])
        payload[2 * t:blocks * t] = mid
        payload[t:2 * t] = last
        full = bytes(data[:hdr]) + bytes(payload)
        pos = 0
        for st, ln in pes['slots']:
            out[st:st + ln] = full[pos:pos + ln]
            pos += ln
    return bytes(out)

def _test():
    lines = []
    try:
        lines.append('AES后端:' + _backend())
        _set(lines + ['拉广西台表...'])
        form = urllib.parse.urlencode({'pageNo': 1, 'pageSize': 1000, 'liveMethod': '0', 'deptId': '0a509685ba1a11e884e55cf3fc49331c', 'platformId': 'bd7d620a502d43c09b35469b3cd8c211'}).encode()
        t0 = time.time()
        rows = json.loads(_get(GX_LIST_API, {'Referer': 'https://tv.gxtv.cn/'}, 20, form).decode())['data']['rows'][:7]
        lines.append('台表%.1f秒 %d台' % (time.time() - t0, len(rows)))
        row = rows[0]
        _set(lines + ['拉清单...'])
        t0 = time.time()
        txt = _get(row['encodeM3u8'], {'Referer': 'https://tv.gxtv.cn/'}).decode()
        var = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith('#')][0]
        vurl = urllib.parse.urljoin(row['encodeM3u8'], var)
        txt2 = _get(vurl, {'Referer': 'https://tv.gxtv.cn/'}).decode()
        segs = [urllib.parse.urljoin(vurl, l.strip()) for l in txt2.splitlines() if l.strip() and not l.startswith('#')]
        lines.append('清单%.1f秒 %d片' % (time.time() - t0, len(segs)))
        for i, u in enumerate(segs[:3]):
            _set(lines + ['下载分片%d...' % (i + 1)])
            t0 = time.time()
            seg = _get(u, {'Referer': 'https://tv.gxtv.cn/'}, 30)
            dl = time.time() - t0
            _set(lines + ['解密分片%d...' % (i + 1)])
            t0 = time.time()
            dec = _gx_dec(seg, row['encodingId'], row['encodingKey'])
            lines.append('片%d %dKB 下载%.1f秒 解密%.2f秒' % (i + 1, len(seg) // 1024, dl, time.time() - t0))
            _set(lines)
        lines.append('测完截图')
    except Exception as e:
        lines.append('失败:' + type(e).__name__ + str(e)[:60])
    _set(lines)

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

def _cards():
    with _lock:
        lines = list(_report)
    return [{'vod_id': 'gxprobe', 'vod_name': l, 'vod_pic': '',
             'vod_remarks': '广西探针1'} for l in lines]

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_test, daemon=True).start()

    def getName(self):
        return '广西探针1'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'gxprobe', 'type_name': '广西探针1报告'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        with _lock:
            txt = ' | '.join(_report)
        return {'list': [{'vod_id': 'gxprobe', 'vod_name': '广西探针1报告',
                          'vod_pic': '', 'vod_remarks': txt,
                          'vod_content': txt,
                          'vod_play_from': '探针',
                          'vod_play_url': '报告$gxprobe'}]}

    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': {}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
