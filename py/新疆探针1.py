# -*- coding: utf-8 -*-
"""新疆探针1：测官网页面/材料还原/时间戳/频道表四步状态码。"""
from __future__ import annotations
import json, re, threading, time, urllib.error, urllib.parse, urllib.request

_PAGE = 'https://www.xjtvs.com.cn/column/tv/434'
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
       '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')
_report = ['探针启动中']
_lock = threading.Lock()
_statuses = []

def _set(lines):
    with _lock:
        _report[:] = lines

_xinjiangCHANNELS = [
    ('xjtv-1', '新疆卫视', '新疆', ('1', 'XJTV-1', '/xjtv1/xjtv1stream.m3u8')),
    ('xjtv-2', '维吾尔语新闻综合', '新疆', ('3', 'XJTV-2', '/xjtv2/xjtv2stream.m3u8')),
    ('xjtv-3', '哈萨克语新闻综合', '新疆', ('4', 'XJTV-3', '/xjtv3/xjtv3stream.m3u8')),
    ('xjtv-4', '新疆汉语综艺', '新疆', ('16', 'XJTV-4', '/xjtv4/xjtv4stream.m3u8')),
    ('xjtv-5', '维吾尔语影视', '新疆', ('17', 'XJTV-5', '/xjtv5/xjtv5stream.m3u8')),
    ('xjtv-7', '新疆体育健康', '新疆', ('21', 'XJTV-7', '/xjtv10/xjtv10stream.m3u8')),
    ('xjtv-8', '新疆少儿', '新疆', ('23', 'XJTV-8', '/xjtv12/xjtv12stream.m3u8')),
]
def _xinjiang_unescape(_raw):
    _esc = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '0': '\0'}
    _out, _i = '', 0
    while _i < len(_raw):
        _ch = _raw[_i]
        if _ch != '\\':
            _out += _ch; _i += 1; continue
        _i += 1
        if _i >= len(_raw):
            return None
        _n = _raw[_i]
        if _n in ('u', 'x'):
            _w = 4 if _n == 'u' else 2
            _hex = _raw[_i + 1:_i + 1 + _w]
            try:
                _out += chr(int(_hex, 16))
            except Exception:
                return None
            _i += 1 + _w; continue
        if _n == '\n':
            _i += 1; continue
        if _n == '\r':
            _i += 2 if _i + 1 < len(_raw) and _raw[_i + 1] == '\n' else 1; continue
        _out += _esc.get(_n, _n); _i += 1
    return _out
def _xinjiang_parse_array(_text):
    import re as _re
    _item = _re.compile(r'\s*(?:"((?:\\.|[^"\\])*)"|\'((?:\\.|[^\'\\])*)\'|`((?:\\.|[^`\\])*)`'
                        r'|(-?(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?))|(true|false|null))')
    _at, _vals = 0, []
    def _skip():
        nonlocal _at
        while _at < len(_text) and _text[_at].isspace():
            _at += 1
    _skip()
    if _at >= len(_text) or _text[_at] != '[':
        return None
    _at += 1; _skip()
    if _at < len(_text) and _text[_at] == ']':
        _at += 1; _skip()
        return _vals if _at == len(_text) else None
    while True:
        _m = _item.match(_text, _at)
        if not _m or _m.start() != _at:
            return None
        _at = _m.end()
        _lit = _m.group(1) if _m.group(1) is not None else (_m.group(2) if _m.group(2) is not None else _m.group(3))
        if _lit is not None:
            if _m.group(3) is not None and '${' in _lit:
                return None
            _v = _xinjiang_unescape(_lit)
            if _v is None:
                return None
            _vals.append(_v)
        elif _m.group(4) is not None:
            _s = _m.group(4)
            _vals.append(int(_s, 16) if _s.lower().lstrip('-').startswith('0x') else float(_s))
        else:
            _vals.append({'true': True, 'false': False, 'null': None}[_m.group(5)])
        _skip()
        if _at < len(_text) and _text[_at] == ',':
            _at += 1; _skip()
            if _at < len(_text) and _text[_at] == ']':
                _at += 1; _skip()
                return _vals if _at == len(_text) else None
            continue
        if _at < len(_text) and _text[_at] == ']':
            _at += 1; _skip()
            return _vals if _at == len(_text) else None
        return None
def _xinjiang_eval_arith(_src):
    import ast as _ast, math as _math
    def _ev(_node):
        if isinstance(_node, _ast.Expression):
            return _ev(_node.body)
        if isinstance(_node, _ast.Constant) and isinstance(_node.value, (int, float)):
            return float(_node.value)
        if isinstance(_node, _ast.Name) and _node.id == 'NaN':
            return float('nan')
        if isinstance(_node, _ast.UnaryOp) and isinstance(_node.op, (_ast.UAdd, _ast.USub)):
            _v = _ev(_node.operand)
            return _v if isinstance(_node.op, _ast.UAdd) else -_v
        if isinstance(_node, _ast.BinOp) and isinstance(_node.op, (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div)):
            _a, _b = _ev(_node.left), _ev(_node.right)
            if isinstance(_node.op, _ast.Add):
                return _a + _b
            if isinstance(_node.op, _ast.Sub):
                return _a - _b
            if isinstance(_node.op, _ast.Mult):
                return _a * _b
            if _b == 0:
                return float('nan') if _a == 0 or _math.isnan(_a) else (_math.copysign(float('inf'), _a * (1 if _b >= 0 else -1)))
            return _a / _b
        raise ValueError('arith')
    if not _xinjiang_re_ok(_src):
        raise ValueError('arith chars')
    return _ev(_ast.parse(_src, mode='eval'))
def _xinjiang_re_ok(_src):
    import re as _re
    return bool(_re.fullmatch(r'[\s()+\-*/0-9.NaN]+', _src or ''))
def _xinjiang_extract(_bundle, _date):
    import json as _j, re as _re
    _id = r'[A-Za-z_$][\w$]*'
    _pk = _re.search(r'-----BEGIN PUBLIC KEY-----\r?\n(?:[A-Za-z0-9+/=]{1,80}\r?\n)+-----END PUBLIC KEY-----', _bundle)
    if not _pk:
        raise ValueError('no public key')
    _arr_re = _re.compile(r'function\s+(%s)\(\)\{const\s+(%s)=(\[[\s\S]*?\]);return\s+\1=function\(\)\{return\s+\2\},\1\(\)\}' % (_id, _id))
    for _m in _arr_re.finditer(_bundle):
        _vals = _xinjiang_parse_array(_m.group(3))
        if not _vals or 'date' not in _vals or 'random_string' not in _vals or 'random_number' not in _vals:
            continue
        _arr_name = _m.group(1)
        _dec_re = _re.compile(
            r'function\s+(%s)\((%s)(?:,[^)]*)?\)\{(?:return\s+\2=\2-(\d+),%s\(\)\[\2\]'
            r'|const\s+(%s)=%s\(\);return\s+\1=function\((%s)(?:,[^)]*)?\)\{return\s+\5=\5-(\d+),\4\[\5\]\},\1\([^)]*\))'
            % (_id, _id, _re.escape(_arr_name), _id, _re.escape(_arr_name), _id))
        _dec = _dec_re.search(_bundle)
        if not _dec:
            continue
        _dec_name = _dec.group(1)
        _offset = int(_dec.group(3) or _dec.group(6))
        _names = {_dec_name}
        for _a in _re.finditer(r'(?:const|let|var)\s+(%s)=(%s)[,;]' % (_id, _id), _bundle):
            if _a.group(2) == _dec_name:
                _names.add(_a.group(1))
        _check_re = _re.compile(
            r'\(function\((%s),(%s)\)\{const\s+(%s)=(%s),(%s)=\1\(\);'
            r'(?:for\(;;\)|while\(!!\[\]\))\{?try\{if\(([\s\S]*?)\)break;'
            r'(%s)\.push\(\7\.shift\(\)\)\}catch\((%s)\)\{\7\.push\(\7\.shift\(\)\)\}\}\}\)'
            r'\((%s),(-?\d+(?:\.\d+)?)\)' % (_id, _id, _id, _id, _id, _id, _id, _id))
        _solved = None
        for _c in _check_re.finditer(_bundle):
            if _c.group(4) != _dec_name or (_c.group(8) != _arr_name and _c.group(9) != _arr_name):
                continue
            _expr = _re.sub(r'[=!]==?\s*[A-Za-z_$][\w$]*\s*$', '', _c.group(6))
            _target = float(_c.group(10))
            _n = len(_vals)
            for _rot in range(_n + 1):
                def _decode(_idx, _rot=_rot):
                    _pos = _idx - _offset
                    return _vals[(_pos + _rot) % _n] if 0 <= _pos < _n else None
                def _sub(_mm):
                    _v = _decode(int(_mm.group(1)))
                    _pm = _re.match(r'\s*[+-]?(\d+)', str(_v)) if _v is not None else None
                    return str(int(_pm.group(0))) if _pm else 'NaN'
                _folded = _re.sub(r'parseInt\(\s*%s\s*\(\s*(\d+)\s*\)\s*\)' % _id, _sub, _expr)
                try:
                    if _xinjiang_eval_arith(_folded) == _target:
                        _solved = _decode
                        break
                except Exception:
                    pass
            if _solved:
                break
        if not _solved:
            continue
        _start = max(0, _m.start() - 40000)
        _block = _bundle[_start:_m.end() + 40000]
        _call = '|'.join(_re.escape(x) for x in _names)
        _assign_re = _re.compile(
            r'(%s)(?:\.(%s)|\[(%s)\((\d+)\)\])=(?:"((?:\\.|[^"\\])*)"|(%s)\((\d+)\)|(-?\d+))'
            % (_id, _id, _call, _call))
        def _assign_sub(_mm):
            _key = _solved(int(_mm.group(4))) if _mm.group(3) else _mm.group(2)
            if _key not in ('date', 'random_string', 'random_number'):
                return _mm.group(0)
            if _mm.group(5) is not None:
                return '%s.%s=%s' % (_mm.group(1), _key, _j.dumps(_mm.group(5)))
            if _mm.group(6):
                _v = _solved(int(_mm.group(7)))
                return '%s.%s=%s' % (_mm.group(1), _key, _j.dumps(_v)) if isinstance(_v, str) else _mm.group(0)
            return '%s.%s=%s' % (_mm.group(1), _key, _mm.group(8))
        _block = _assign_re.sub(_assign_sub, _block)
        _entry_re = _re.compile(
            r'(%s)(?:\.(date|random_string|random_number)|\["(date|random_string|random_number)"\])'
            r'=(?:"((?:\\.|[^"\\])*)"|(\d+))' % _id)
        _records, _configs = {}, []
        def _flush(_rec):
            if not _rec:
                return
            _d, _tok, _num = _rec.get('date'), _rec.get('random_string'), _rec.get('random_number')
            if _d and _re.match(r'^\d{4}-\d{2}-\d{2}$', _d) and _tok and _re.match(r'^[A-Za-z0-9]+$', _tok) \
                    and _tok != _d and isinstance(_num, int) and _num >= 0:
                _configs.append({'date': _d, 'random_string': _tok, 'random_number': _num})
        for _e in _entry_re.finditer(_block):
            _name = _e.group(1)
            _key = _e.group(2) or _e.group(3)
            if _key == 'date':
                _flush(_records.get(_name))
                _records[_name] = {'date': _e.group(4)}
                continue
            _rec = _records.setdefault(_name, {})
            _rec[_key] = _e.group(4) if _key == 'random_string' else int(_e.group(5))
        for _rec in _records.values():
            _flush(_rec)
        for _cfg in _configs:
            if _cfg['date'] == _date and len(_cfg['random_string']) >= 32 \
                    and _cfg['random_number'] < len(_cfg['random_string']):
                _cfg['public_key'] = _pk.group(0)
                return _cfg
    raise ValueError('no signing config')
def _xinjiang_rsa_encrypt_b64(_pem, _msg):
    import base64 as _b64, os as _os
    _der = _b64.b64decode(''.join(x.strip() for x in _pem.splitlines() if x and '-----' not in x))
    def _read_len(_b, _i):
        _n = _b[_i]; _i += 1
        if _n < 128:
            return _n, _i
        _k = _n & 127
        return int.from_bytes(_b[_i:_i + _k], 'big'), _i + _k
    def _read_tlv(_b, _i):
        _tag = _b[_i]; _i += 1
        _ln, _i = _read_len(_b, _i)
        return _tag, _b[_i:_i + _ln], _i + _ln
    _tag, _spki, _ = _read_tlv(_der, 0)
    _tag, _alg, _i = _read_tlv(_spki, 0)
    _tag, _bits, _i = _read_tlv(_spki, _i)
    _tag, _rsaseq, _ = _read_tlv(_bits[1:], 0)
    _tag, _mod_b, _i = _read_tlv(_rsaseq, 0)
    _tag, _exp_b, _i = _read_tlv(_rsaseq, _i)
    _mod = int.from_bytes(_mod_b, 'big')
    _exp = int.from_bytes(_exp_b, 'big')
    _k = (_mod.bit_length() + 7) // 8
    _ps_len = _k - len(_msg) - 3
    if _ps_len < 8:
        raise ValueError('rsa msg')
    _ps = b''
    while len(_ps) < _ps_len:
        _ps += bytes(x for x in _os.urandom(_ps_len * 2) if x)
    _em = b'\x00\x02' + _ps[:_ps_len] + b'\x00' + _msg
    _ct = pow(int.from_bytes(_em, 'big'), _exp, _mod).to_bytes(_k, 'big')
    return _b64.b64encode(_ct).decode()
def _xinjiangresolve_once(local_id, _dl=None):
    import hashlib as _h, json as _j, random as _rnd, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urljoin as _uj, urlencode as _ue
    _row = next((r for r in _xinjiangCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _cid, _call, _path = _row[3]
    _page = 'https://www.xjtvs.com.cn/column/tv/434'
    _ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
    if _dl is None:
        _dl = _t.monotonic() + 20
    def _get(_url, _headers=None, _cap=4194304):
        _to = _dl - _t.monotonic()
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': _ua}
        _hd.update(_headers or {})
        with _u.urlopen(_u.Request(_url, headers=_hd), timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= _cap:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(262144)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    try:
        _date = _t.strftime('%Y-%m-%d', _t.gmtime(_t.time() + 28800))
        _cache = getattr(_xinjiangresolve_once, '_cache', None)
        if not _cache or _cache.get('date') != _date or _cache.get('exp', 0) < _t.time():
            _html = _get(_page)
            _scripts = []
            for _src in _re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', _html, _re.I):
                _abs = _uj(_page, _src)
                _sp = _up(_abs)
                if _sp.scheme == 'https' and _sp.hostname == 'www.xjtvs.com.cn' \
                        and _re.match(r'^/_nuxt/[A-Za-z0-9_-]+\.js$', _sp.path) and _abs not in _scripts:
                    _scripts.append(_abs)
            _material = None
            for _surl in _scripts[:32]:
                try:
                    _bundle = _get(_surl)
                    if 'TVChannelList' not in _bundle or 'BEGIN PUBLIC KEY' not in _bundle:
                        continue
                    _material = _xinjiang_extract(_bundle, _date)
                except Exception:
                    continue
                if _material:
                    break
            if not _material:
                return ('', {})
            _cache = {'date': _date, 'material': _material, 'exp': _t.time() + 21600}
            _xinjiangresolve_once._cache = _cache
        _mat = _cache['material']
        _stamp_d = _j.loads(_get('https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true'))
        _stamp = str(_stamp_d.get('data') or '')
        if not _re.match(r'^\d{10,16}$', _stamp):
            return ('', {})
        _now_ms = int(_t.time() * 1000)
        def _b36(_n):
            _digs = '0123456789abcdefghijklmnopqrstuvwxyz'
            _s = ''
            while _n:
                _s = _digs[_n % 36] + _s; _n //= 36
            return _s or '0'
        _guid = _b36(_now_ms) + '-' + ''.join(_rnd.choice('0123456789abcdefghijklmnopqrstuvwxyz') for _ in range(7))
        _sign_guid = _guid[:8] + 'y' + _guid[9:]
        _rs, _rn = _mat['random_string'], _mat['random_number']
        _token = _rs[:_rn] + _rs[_rn + 1:]
        _endpoint = '/api/TVLiveV100/TVChannelList'
        _msg = _token + (_sign_guid if _rn >= 15 else '') + _stamp + _endpoint[1:]
        _sign = _h.md5(_msg.encode('ascii')).hexdigest() + _xinjiang_rsa_encrypt_b64(_mat['public_key'], _token.encode('ascii'))
        _pow_ts = int(_t.time() * 1000)
        _x = 0
        while True:
            _hash = _h.sha256(('%d%d' % (_pow_ts, _x)).encode()).hexdigest()
            if _hash.startswith('000'):
                break
            _x += 1
        _q = _ue({'type': 1, 'stamp': _stamp, 'guid': _guid, 'sign': _sign,
                  'x': _x, 'ts': _pow_ts, 'hash': _hash, 'json': 'true'})
        _d = _j.loads(_get('https://slstapi.xjtvs.com.cn' + _endpoint + '?' + _q,
                           {'Origin': 'https://www.xjtvs.com.cn', 'Referer': _page}, 524288))
        if _d.get('success') is not True or not isinstance(_d.get('data'), list):
            return ('', {})
        _hits = [x for x in _d['data'] if str(x.get('Id')) == _cid
                 and str(x.get('SimpleName') or '').strip() == _call]
        if len(_hits) != 1 or _hits[0].get('IsForbidden') is True:
            return ('', {})
        _raw = str(_hits[0].get('PlayStreamUrl') or '')
        _p = _up(_raw)
        _qq = dict(x.split('=', 1) for x in _p.query.split('&') if '=' in x)
        if _p.scheme != 'https' or _p.hostname != 'slstplay.xjtvs.com.cn' or _p.path != _path \
                or not _re.match(r'^\d{10}-\d+-\d+-[a-f0-9]{32}$', _qq.get('auth_key') or '', _re.I) \
                or not _re.match(r'^[a-f0-9-]{36}$', _qq.get('aliyun_uuid') or '', _re.I):
            return ('', {})
        return (_raw, {'User-Agent': _ua, 'Origin': 'https://www.xjtvs.com.cn', 'Referer': _page})
    except Exception:
        return ('', {})

def _fetch(url, headers=None, timeout=15):
    h = {'User-Agent': _UA}
    h.update(headers or {})
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h),
                                    timeout=timeout) as r:
            body = r.read()
            return r.status, body, time.time() - t0, ''
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = b''
        return e.code, body, time.time() - t0, ''
    except Exception as e:
        return 0, b'', time.time() - t0, type(e).__name__

def _test():
    lines = []
    try:
        # 第1步 官网页面
        _set(['1页面拉取中...'])
        code, body, dt, err = _fetch(_PAGE)
        html = body.decode('utf-8', 'replace')
        scripts = []
        for src in re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', html, re.I):
            absu = urllib.parse.urljoin(_PAGE, src)
            sp = urllib.parse.urlparse(absu)
            if sp.scheme == 'https' and sp.hostname == 'www.xjtvs.com.cn' \
                    and re.match(r'^/_nuxt/[A-Za-z0-9_-]+\.js$', sp.path) \
                    and absu not in scripts:
                scripts.append(absu)
        lines.append('1页面:%s %.1f秒 %dKB 脚本%d%s' % (
            code or err, dt, len(body) // 1024, len(scripts),
            '' if code == 200 else ' 失败'))
        _set(lines + ['2材料还原中...'])
        # 第2步 材料还原
        date = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 28800))
        material = None
        bundle_code = '-'
        for surl in scripts[:32]:
            c, b, dt2, e2 = _fetch(surl)
            bundle_code = c or e2
            text = b.decode('utf-8', 'replace')
            if 'TVChannelList' not in text or 'BEGIN PUBLIC KEY' not in text:
                continue
            try:
                material = _xinjiang_extract(text, date)
            except Exception as ex:
                lines.append('2材料:还原失败 %s' % type(ex).__name__)
                material = None
            if material:
                break
        if material:
            lines.append('2材料:成功 脚本%s 日期对 随机串%d位' % (
                bundle_code, len(material.get('random_string') or '')))
        elif not any(l.startswith('2材料') for l in lines):
            lines.append('2材料:失败 脚本%s 无签名材料' % bundle_code)
        _set(lines + ['3时间戳拉取中...'])
        # 第3步 时间戳
        code, body, dt, err = _fetch(
            'https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true')
        stamp_ok = False
        try:
            stamp_ok = bool(re.match(r'^\d{10,16}$',
                                     str(json.loads(body).get('data') or '')))
        except Exception:
            pass
        lines.append('3时间戳:%s %.1f秒 %s' % (
            code or err, dt, '数据对' if stamp_ok else '数据不对'))
        _set(lines + ['4频道表拉取中...'])
        # 第4步 频道表（完整现签一遍，记录每跳状态码）
        del _statuses[:]
        orig_open = urllib.request.urlopen
        def recording_open(req, timeout=None):
            url = req.full_url if hasattr(req, 'full_url') else str(req)
            try:
                r = orig_open(req, timeout=timeout) if timeout else orig_open(req)
                _statuses.append('%s:%s' % (
                    urllib.parse.urlparse(url).hostname, r.status))
                return r
            except urllib.error.HTTPError as e:
                _statuses.append('%s:%s' % (
                    urllib.parse.urlparse(url).hostname, e.code))
                raise
            except Exception as e:
                _statuses.append('%s:%s' % (
                    urllib.parse.urlparse(url).hostname, type(e).__name__))
                raise
        urllib.request.urlopen = recording_open
        t0 = time.time()
        try:
            url, header = _xinjiangresolve_once('xjtv-2')
        finally:
            urllib.request.urlopen = orig_open
        lines.append('4频道表:%.1f秒 %s' % (
            time.time() - t0, '拿到地址' if url else '签空'))
        lines.append('各跳:' + ' '.join(_statuses[-6:]))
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
    return [{'vod_id': 'xjprobe', 'vod_name': l, 'vod_pic': '',
             'vod_remarks': '新疆探针1'} for l in lines]

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_test, daemon=True).start()

    def getName(self):
        return '新疆探针1'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'xjprobe', 'type_name': '新疆探针1报告'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        with _lock:
            txt = ' | '.join(_report)
        return {'list': [{'vod_id': 'xjprobe', 'vod_name': '新疆探针1报告',
                          'vod_pic': '', 'vod_remarks': txt,
                          'vod_content': txt,
                          'vod_play_from': '探针',
                          'vod_play_url': '报告$xjprobe'}]}

    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': {}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
