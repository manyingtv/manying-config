# -*- coding: utf-8 -*-
"""新疆探针3：材料多记录+签名变体全打，报状态码msg条数。"""
from __future__ import annotations
import json, re, threading, time, urllib.error, urllib.parse, urllib.request

_PAGE = 'https://www.xjtvs.com.cn/column/tv/434'
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
       '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')
_report = ['探针启动中']
_lock = threading.Lock()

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

def _xj_extract62(bundle, date, diag=None):
    import json as _j, re as _re
    _id = r'[A-Za-z_$][\w$]*'
    _b = bundle.replace('\\n', '\n').replace('\\r', '\r')
    _pk = _re.search(
        r'-----BEGIN (?:RSA )?PUBLIC KEY-----\s*(?:[A-Za-z0-9+/=]{1,80}\s*)+'
        r'-----END (?:RSA )?PUBLIC KEY-----', _b)
    if diag is not None:
        diag.append('公钥:%s' % ('有' if _pk else '无'))
    if not _pk:
        raise ValueError('no public key')
    _pk_text = _pk.group(0)
    if 'RSA PUBLIC KEY' in _pk_text:
        _body = ''.join(_pk_text.splitlines()[1:-1])
        _pk_text = ('-----BEGIN PUBLIC KEY-----\n' + _body +
                    '\n-----END PUBLIC KEY-----')

    def _scan_array(_start):
        _depth, _q, _esc, _i = 0, '', False, _start
        while _i < len(bundle):
            _ch = bundle[_i]
            if _q:
                if _esc:
                    _esc = False
                elif _ch == '\\':
                    _esc = True
                elif _ch == _q:
                    _q = ''
            elif _ch in ('"', "'", '`'):
                _q = _ch
            elif _ch == '[':
                _depth += 1
            elif _ch == ']':
                _depth -= 1
                if _depth == 0:
                    return bundle[_start:_i + 1]
            _i += 1
        return None

    _arrays = []
    for _m in _re.finditer(
            r'function\s+(%s)\s*\(\s*\)\s*\{\s*(?:const|let|var)\s+(%s)\s*=\s*\['
            % (_id, _id), bundle):
        _txt = _scan_array(_m.end() - 1)
        if _txt:
            _arrays.append((_m.group(1), _txt))
    for _m in _re.finditer(
            r'(?:const|let|var)\s+(%s)\s*=\s*\[' % _id, bundle):
        _txt = _scan_array(_m.end() - 1)
        if _txt and len(_txt) > 200:
            _arrays.append((_m.group(1), _txt))

    _str = r'''(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')'''
    _entries = []
    _assign_re = _re.compile(
        r'(%s)(?:\.(%s)|\[\s*(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\))\s*\])'
        r'\s*=\s*(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\)|(-?(?:0[xX][0-9a-fA-F]+|\d+)))'
        % (_id, _id, _str, _id, _str, _id))
    for _m in _assign_re.finditer(bundle):
        _g = _m.groups()
        _key = _g[1] or _g[2] or _g[3]
        _entries.append((_m.start(), _g[0], _key,
                         int(_g[4], 0) if _g[4] else None,
                         _g[5] if _g[5] is not None else _g[6],
                         int(_g[7], 0) if _g[7] else None,
                         int(_g[8], 0) if _g[8] else None))
    _pair_re = _re.compile(
        r'[{,]\s*(?:(date|random_string|random_number)'
        r'|["\'](date|random_string|random_number)["\']'
        r'|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\))\s*:\s*'
        r'(?:%s|%s\s*\(\s*(0[xX][0-9a-fA-F]+|\d+)\s*\)|(-?(?:0[xX][0-9a-fA-F]+|\d+)))'
        % (_id, _str, _id))
    for _m in _pair_re.finditer(bundle):
        _g = _m.groups()
        _entries.append((_m.start(), '', _g[0] or _g[1],
                         int(_g[2], 0) if _g[2] else None,
                         _g[3] if _g[3] is not None else _g[4],
                         int(_g[5], 0) if _g[5] else None,
                         int(_g[6], 0) if _g[6] else None))
    _entries.sort(key=lambda x: x[0])
    if diag is not None:
        diag.append('字符串表%d个 记录项%d个' % (len(_arrays), len(_entries)))

    def _configs_for(_vals, _rot):
        _n = len(_vals)
        def _dec(_idx):
            return _vals[(_idx + _rot) % _n]
        _out, _cur, _cur_obj, _cur_pos = [], {}, None, -10 ** 9
        def _flush():
            if len(_cur) == 3:
                _d = _cur.get('date')
                _tok = _cur.get('random_string')
                _num = _cur.get('random_number')
                if isinstance(_d, str) and _re.match(r'^\d{4}-\d{2}-\d{2}$', _d) \
                        and isinstance(_tok, str) and len(_tok) >= 16 \
                        and _re.match(r'^[A-Za-z0-9]+$', _tok) \
                        and isinstance(_num, int) and 0 <= _num < len(_tok):
                    _out.append({'date': _d, 'random_string': _tok,
                                 'random_number': _num})
        for _pos, _obj, _key, _kidx, _lit, _vidx, _num in _entries:
            _k = _dec(_kidx) if _kidx is not None else _key
            if _k not in ('date', 'random_string', 'random_number'):
                continue
            if _vidx is not None:
                _v = _dec(_vidx)
            elif _lit is not None:
                _v = _xinjiang_unescape(_lit)
            else:
                _v = _num
            if _k == 'random_number' and isinstance(_v, str) \
                    and _re.match(r'^-?\d+$', _v):
                _v = int(_v)
            if _obj != _cur_obj or _pos - _cur_pos > 2000 or _k in _cur:
                _flush()
                _cur, _cur_obj = {}, _obj
            _cur[_k] = _v
            _cur_pos = _pos
        _flush()
        return _out

    _all = []
    _seen = set()
    for _name, _txt in _arrays:
        _vals = _xinjiang_parse_array(_txt)
        if not _vals or len(_vals) < 4:
            continue
        if not ({'date', 'random_string', 'random_number'} & set(
                x for x in _vals if isinstance(x, str))):
            continue
        for _rot in range(len(_vals)):
            for _cfg in _configs_for(_vals, _rot):
                _sig = (_cfg['date'], _cfg['random_string'],
                        _cfg['random_number'])
                if _sig not in _seen:
                    _seen.add(_sig)
                    _all.append(_cfg)
    if not _all:
        # 无字符串表时试纯明文记录
        for _cfg in _configs_for(['date', 'random_string',
                                  'random_number', 'x'], 0):
            _all.append(_cfg)
    if diag is not None:
        diag.append('还原记录%d条 日期:%s' % (len(_all), ','.join(sorted(set(c['date'] for c in _all))[:6]) or '无'))
    if not _all:
        raise ValueError('no signing config')
    return [dict(c, public_key=_pk_text) for c in _all]



def _fetch(url, headers=None, timeout=10):
    h = {'User-Agent': _UA}
    h.update(headers or {})
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h),
                                    timeout=timeout) as r:
            body = r.read(6291456)
            return r.status, body, time.time() - t0, ''
    except urllib.error.HTTPError as e:
        try:
            body = e.read(1048576)
        except Exception:
            body = b''
        return e.code, body, time.time() - t0, ''
    except Exception as e:
        return 0, b'', time.time() - t0, type(e).__name__

def _chunks(items, n):
    return [items[i:i+n] for i in range(0, len(items), n)]


def _b36(n):
    digs = '0123456789abcdefghijklmnopqrstuvwxyz'
    s = ''
    while n:
        s = digs[n % 36] + s; n //= 36
    return s or '0'

def _test():
    import hashlib, random, uuid
    lines = []
    try:
        date = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 28800))
        lines.append('今天:%s' % date)
        _set(lines + ['1页面拉取中...'])
        code, body, dt, err = _fetch(_PAGE)
        html = body.decode('utf-8', 'replace')
        lines.append('1页面:%s %.1f秒' % (code or err, dt))
        scripts = []
        for src in re.findall(r'(?:src|href)=["\']([^"\']+)["\']', html, re.I):
            absu = urllib.parse.urljoin(_PAGE, src)
            sp = urllib.parse.urlparse(absu)
            if sp.scheme == 'https' and sp.hostname == 'www.xjtvs.com.cn' \
                    and '/_nuxt/' in sp.path and sp.path.endswith('.js') \
                    and absu not in scripts:
                scripts.append(absu)
        bundles = [('页面', html)]
        for u in scripts[:48]:
            c, b, d2, e2 = _fetch(u, timeout=10)
            t = b.decode('utf-8', 'replace')
            if c == 200 and t:
                bundles.append((urllib.parse.urlparse(u).path.rsplit('/',1)[-1], t))
        cands = [(n,t) for n,t in bundles
                 if 'TVChannelList' in t or 'PUBLIC KEY' in t or 'random_string' in t]
        lines.append('候选包:%s' % (','.join(n for n,_ in cands)[:40] or '无'))
        for n, t in cands[:2]:
            low = t.lower()
            lines.append('词频 %s:md5=%d sha256=%d' % (n, low.count('md5'), low.count('sha256')))
            lines.append('词频:sign=%d guid=%d stamp=%d' % (
                low.count('sign'), low.count('guid'), low.count('stamp')))
            lines.append('词频:rsa=%d encrypt=%d pow=%d' % (
                low.count('rsa'), low.count('encrypt'), low.count('000')))
        _set(lines + ['2材料还原中...'])
        materials, seen = [], set()
        for n, t in cands + [('合并包', '\n'.join(x for _, x in bundles))]:
            try:
                for m in _xj_extract62(t, date):
                    k = (m['date'], m['random_string'], m['random_number'])
                    if k not in seen:
                        seen.add(k); materials.append(m)
            except Exception as ex:
                lines.append('还原 %s:失败%s' % (n, str(ex)[:20]))
        today = [m for m in materials if m['date'] == date] or materials
        lines.append('材料:共%d条 今日%d条' % (len(materials), len(today)))
        for i, m in enumerate(today[:6]):
            lines.append('材料%d:日期%s 串%d位 号%d' % (
                i, m['date'], len(m['random_string']), m['random_number']))
        if not today:
            lines.append('无材料,停'); _set(lines); return
        mat = today[0]
        code, body, dt, err = _fetch(
            'https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true')
        stamp = ''
        try:
            stamp = str(json.loads(body).get('data') or '')
        except Exception:
            pass
        lines.append('时间戳:%s %d位 %s' % (code or err, len(stamp), stamp[-6:]))
        if not stamp:
            lines.append('无时间戳,停'); _set(lines); return

        endpoint = '/api/TVLiveV100/TVChannelList'
        base_guid = _b36(int(time.time()*1000)) + '-' + ''.join(
            random.choice('0123456789abcdefghijklmnopqrstuvwxyz') for _ in range(7))

        def build(m, token_mode='del', guid_msg='auto', stamp_mode='srv',
                  ep_mode='noslash', order='base', hash_alg='md5',
                  hash_case='lower', rsa_mode='token', sign_order='hash_rsa',
                  sep='', extra='', guid_form='base', pow_mode='000',
                  type_v='1', json_v='true', headers_mode='base'):
            rs, rn = m['random_string'], m['random_number']
            token = {'del': rs[:rn] + rs[rn+1:], 'full': rs,
                     'del1': rs[:rn+1] + rs[rn+2:], 'delm1': rs[:max(rn-1,0)] + rs[rn:],
                     'head': rs[:rn], 'tail': rs[rn+1:],
                     'char': rs[rn:rn+1]}[token_mode]
            guid = {'base': base_guid, 'uuid': str(uuid.uuid4()),
                    'nodash': base_guid.replace('-', ''),
                    'b36': _b36(int(time.time()*1000))}[guid_form]
            sign_guid = guid[:8] + 'y' + guid[9:]
            if guid_msg == 'auto':
                gmsg = sign_guid if rn >= 15 else ''
            elif guid_msg == 'always':
                gmsg = sign_guid
            elif guid_msg == 'orig':
                gmsg = guid
            elif guid_msg == 'nodash':
                gmsg = sign_guid.replace('-', '')
            else:
                gmsg = ''
            if stamp_mode == 'srv':
                st = stamp
            elif stamp_mode == 'sec':
                st = stamp[:-3] if len(stamp) >= 13 else stamp
            elif stamp_mode == 'ms':
                st = stamp + '000' if len(stamp) <= 10 else stamp
            elif stamp_mode == 'localms':
                st = str(int(time.time()*1000))
            else:
                st = str(int(time.time()))
            ep = {'noslash': endpoint[1:], 'slash': endpoint, 'none': '',
                  'name': 'TVChannelList', 'lower': endpoint[1:].lower(),
                  'full': 'https://slstapi.xjtvs.com.cn' + endpoint}[ep_mode]
            parts = {'base': [token, gmsg, st, ep],
                     'st_first': [st, token, gmsg, ep],
                     'ep_first': [ep, token, gmsg, st],
                     'ep_mid': [token, ep, gmsg, st],
                     'guid_first': [gmsg, token, st, ep]}[order]
            msg = sep.join(p for p in parts if p != '') + extra
            h = hashlib.new(hash_alg, msg.encode()).hexdigest()
            if hash_alg == 'sha256_32':
                h = hashlib.sha256(msg.encode()).hexdigest()[:32]
            if hash_case == 'upper':
                h = h.upper()
            if rsa_mode == 'none':
                sign = h
            else:
                rmsg = {'token': token, 'full': rs, 'hash': h,
                        'token_stamp': token + st, 'msg': msg}[rsa_mode]
                rsa = _xinjiang_rsa_encrypt_b64(m['public_key'], rmsg.encode())
                sign = rsa + h if sign_order == 'rsa_hash' else h + rsa
            q = {'type': type_v, 'stamp': st, 'guid': guid, 'sign': sign}
            if pow_mode != 'none':
                pow_ts = int(time.time()*1000)
                if pow_mode == 'tssec':
                    pow_ts //= 1000
                need = '0000' if pow_mode == '0000' else '000'
                x = 0
                while True:
                    hh = hashlib.sha256(('%d%d' % (pow_ts, x)).encode()).hexdigest()
                    if hh.startswith(need):
                        break
                    x += 1
                q.update({'x': x, 'ts': pow_ts, 'hash': hh})
            if json_v is not None:
                q['json'] = json_v
            headers = {'Origin': 'https://www.xjtvs.com.cn', 'Referer': _PAGE}
            if headers_mode == 'no_origin':
                headers.pop('Origin')
            elif headers_mode == 'no_ref':
                headers.pop('Referer')
            elif headers_mode == 'bare':
                headers = {}
            elif headers_mode == 'accept':
                headers['Accept'] = 'application/json'
            elif headers_mode == 'mobile':
                headers['User-Agent'] = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 '
                    'like Mac OS X) AppleWebKit/605.1.15 Safari/604.1')
            return q, headers

        def call(name, m=None, **kw):
            try:
                q, headers = build(m or mat, **kw)
                c, b, d2, e2 = _fetch(
                    'https://slstapi.xjtvs.com.cn' + endpoint + '?' +
                    urllib.parse.urlencode(q), headers, timeout=15)
                txt = b.decode('utf-8', 'replace')
                try:
                    d = json.loads(txt)
                    data = d.get('data')
                    n = len(data) if isinstance(data, list) else -1
                    msg = str(d.get('msg') or d.get('message') or '')[:16]
                    lines.append('%s:%s %s条 %s' % (name, c or e2, n, msg))
                    return c, n
                except Exception:
                    lines.append('%s:%s %s' % (name, c or e2, txt[:24].replace('\n', ' ')))
                    return c, -1
            except Exception as ex:
                lines.append('%s:失败%s' % (name, type(ex).__name__))
                return 0, -1

        variants = [
            ('V00基准62', {}),
            ('V01串全长', {'token_mode': 'full'}),
            ('V02删号后1', {'token_mode': 'del1'}),
            ('V03删号前1', {'token_mode': 'delm1'}),
            ('V04只取号前', {'token_mode': 'head'}),
            ('V05只取号后', {'token_mode': 'tail'}),
            ('V06guid必入', {'guid_msg': 'always'}),
            ('V07guid不入', {'guid_msg': 'never'}),
            ('V08guid原样入', {'guid_msg': 'orig'}),
            ('V09guid去横入', {'guid_msg': 'nodash'}),
            ('V10戳秒', {'stamp_mode': 'sec'}),
            ('V11戳毫秒', {'stamp_mode': 'ms'}),
            ('V12本地毫秒戳', {'stamp_mode': 'localms'}),
            ('V13本地秒戳', {'stamp_mode': 'localsec'}),
            ('V14路径带斜杠', {'ep_mode': 'slash'}),
            ('V15无路径', {'ep_mode': 'none'}),
            ('V16只台表名', {'ep_mode': 'name'}),
            ('V17路径小写', {'ep_mode': 'lower'}),
            ('V18路径全址', {'ep_mode': 'full'}),
            ('V19戳在前', {'order': 'st_first'}),
            ('V20路径在前', {'order': 'ep_first'}),
            ('V21路径居中', {'order': 'ep_mid'}),
            ('V22guid在前', {'order': 'guid_first'}),
            ('V23MD5大写', {'hash_case': 'upper'}),
            ('V24SHA1', {'hash_alg': 'sha1'}),
            ('V25SHA256', {'hash_alg': 'sha256'}),
            ('V26RSA串全长', {'rsa_mode': 'full'}),
            ('V27RSA哈希', {'rsa_mode': 'hash'}),
            ('V28无RSA', {'rsa_mode': 'none'}),
            ('V29RSA在前', {'sign_order': 'rsa_hash'}),
            ('V30RSA串加戳', {'rsa_mode': 'token_stamp'}),
            ('V31分隔&', {'sep': '&'}),
            ('V32分隔|', {'sep': '|'}),
            ('V33无工作量', {'pow_mode': 'none'}),
            ('V34工作量0000', {'pow_mode': '0000'}),
            ('V35工作量秒', {'pow_mode': 'tssec'}),
            ('V36type0', {'type_v': '0'}),
            ('V37type2', {'type_v': '2'}),
            ('V38无json', {'json_v': None}),
            ('V39无Origin', {'headers_mode': 'no_origin'}),
            ('V40无Referer', {'headers_mode': 'no_ref'}),
            ('V41裸头', {'headers_mode': 'bare'}),
            ('V42手机UA', {'headers_mode': 'mobile'}),
            ('V43uuid', {'guid_form': 'uuid'}),
            ('V44guid去横', {'guid_form': 'nodash'}),
            ('V45尾加type1', {'extra': '1'}),
            ('V46尾加日期', {'extra': date}),
            ('V47只取号字符', {'token_mode': 'char'}),
            ('V48Accept头', {'headers_mode': 'accept'}),
        ]
        _set(lines + ['3签名变体测中...'])
        for i, m in enumerate(today[1:5], 1):
            call('材料%d基准' % i, m=m)
            _set(lines + ['3签名变体测中...'])
        for name, kw in variants:
            call(name, **kw)
            _set(lines + ['3签名变体测中...'])
        lines.append('测完截图')
    except Exception as e:
        lines.append('失败:' + type(e).__name__ + str(e)[:50])
    _set(lines)

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

def _cards():
    with _lock:
        lines = list(_report)
    return [{'vod_id': 'xjprobe3', 'vod_name': l, 'vod_pic': '',
             'vod_remarks': '新疆探针3'} for l in lines]

class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_test, daemon=True).start()

    def getName(self):
        return '新疆探针3'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'xjprobe3', 'type_name': '新疆探针3报告'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        with _lock:
            txt = ' | '.join(_report)
        return {'list': [{'vod_id': 'xjprobe3', 'vod_name': '新疆探针3报告',
                          'vod_pic': '', 'vod_remarks': txt,
                          'vod_content': txt,
                          'vod_play_from': '探针',
                          'vod_play_url': '报告$xjprobe3'}]}

    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'format': 'm3u8', 'url': '', 'header': {}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
