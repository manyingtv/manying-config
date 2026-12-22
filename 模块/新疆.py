# -*- coding: utf-8 -*-
"""新疆模块：62宽容版材料提取现签。接口 resolve(台名)->地址，channels()->台名表。本地试。"""
import hashlib, json, random, re, threading, time, urllib.parse, urllib.request
PAGE='https://www.xjtvs.com.cn/column/tv/434'
UA=('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36')
CHANNELS=[
 ('xjtv-1','新疆卫视','1','XJTV-1','/xjtv1/xjtv1stream.m3u8'),
 ('xjtv-2','维吾尔语新闻综合','3','XJTV-2','/xjtv2/xjtv2stream.m3u8'),
 ('xjtv-3','哈萨克语新闻综合','4','XJTV-3','/xjtv3/xjtv3stream.m3u8'),
 ('xjtv-4','新疆汉语综艺','16','XJTV-4','/xjtv4/xjtv4stream.m3u8'),
 ('xjtv-5','维吾尔语影视','17','XJTV-5','/xjtv5/xjtv5stream.m3u8'),
 ('xjtv-7','新疆体育健康','21','XJTV-7','/xjtv10/xjtv10stream.m3u8'),
 ('xjtv-8','新疆少儿','23','XJTV-8','/xjtv12/xjtv12stream.m3u8')]
NAMES=dict((c[0],c[1]) for c in CHANNELS)
_lock=threading.Lock()
_cache={'mat':None,'date':'','urls':{},'forbidden':set(),'exp':0,'err':''}
def _fetch(url, headers=None, timeout=15, limit=4194304):
    h = {'User-Agent': UA}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(limit)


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
def _xinjiang_extract(bundle, date):
    import json as _j, re as _re
    _id = r'[A-Za-z_$][\w$]*'
    _b = bundle.replace('\\n', '\n').replace('\\r', '\r')
    _pk = _re.search(
        r'-----BEGIN (?:RSA )?PUBLIC KEY-----\s*(?:[A-Za-z0-9+/=]{1,80}\s*)+'
        r'-----END (?:RSA )?PUBLIC KEY-----', _b)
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
    if not _all:
        raise ValueError('no signing config')
    _exact = [c for c in _all if c['date'] == date]
    if _exact:
        _pick = _exact[0]
    else:
        _past = [c for c in _all if c['date'] < date]
        _pick = (max(_past, key=lambda c: c['date']) if _past
                 else min(_all, key=lambda c: c['date']))
    _pick = dict(_pick)
    _pick['public_key'] = _pk_text
    return _pick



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

# ---------------- 上游现行签法 ----------------
def _today():
    return time.strftime('%Y-%m-%d', time.gmtime(time.time() + 28800))


def _material(force=False):
    date = _today()
    with _lock:
        if not force and _cache['mat'] and _cache['date'] == date:
            return _cache['mat']
    code, body = _fetch(PAGE)
    html = body.decode('utf-8', 'replace')
    scripts = []
    for src in re.findall(r'(?:src|href)=["\']([^"\']+)["\']', html, re.I):
        absu = urllib.parse.urljoin(PAGE, src)
        sp = urllib.parse.urlparse(absu)
        if sp.scheme == 'https' and sp.hostname == 'www.xjtvs.com.cn' \
                and '/_nuxt/' in sp.path and sp.path.endswith('.js') \
                and absu not in scripts:
            scripts.append(absu)
    bundles = [html]
    for u in scripts[:48]:
        try:
            c, b = _fetch(u)
            bundles.append(b.decode('utf-8', 'replace'))
        except Exception:
            continue
    cands = [b for b in bundles if 'TVChannelList' in b
             or 'PUBLIC KEY' in b or 'random_string' in b]
    last = 'no signing config'
    for bundle in cands + ['\n'.join(bundles)]:
        try:
            mat = _xinjiang_extract(bundle, date)
        except Exception as e:
            last = str(e)[:80]
            continue
        with _lock:
            _cache['mat'] = mat
            _cache['date'] = date
        return mat
    raise ValueError(last)


def _b36(n):
    digs = '0123456789abcdefghijklmnopqrstuvwxyz'
    s = ''
    while n:
        s = digs[n % 36] + s
        n //= 36
    return s or '0'


def _sign_once(mat):
    code, body = _fetch(
        'https://slstapi.xjtvs.com.cn/api/Func/Timestamp?json=true')
    stamp = str(json.loads(body).get('data') or '')
    if not re.match(r'^\d{10,16}$', stamp):
        raise ValueError('时间戳无效')
    now_ms = int(time.time() * 1000)
    guid = _b36(now_ms) + '-' + ''.join(
        random.choice('0123456789abcdefghijklmnopqrstuvwxyz')
        for _ in range(7))
    sign_guid = guid[:8] + 'y' + guid[9:]
    rs, rn = mat['random_string'], mat['random_number']
    token = rs[:rn] + rs[rn + 1:]
    endpoint = '/api/TVLiveV100/TVChannelList'
    msg = token + (sign_guid if rn >= 15 else '') + stamp + endpoint[1:]
    sign = (hashlib.md5(msg.encode('ascii')).hexdigest()
            + _xinjiang_rsa_encrypt_b64(mat['public_key'],
                                        token.encode('ascii')))
    pow_ts = int(time.time() * 1000)
    x = 0
    while True:
        hh = hashlib.sha256(('%d%d' % (pow_ts, x)).encode()).hexdigest()
        if hh.startswith('000'):
            break
        x += 1
    q = urllib.parse.urlencode(
        {'type': 1, 'stamp': stamp, 'guid': guid, 'sign': sign,
         'x': x, 'ts': pow_ts, 'hash': hh, 'json': 'true'})
    code, body = _fetch(
        'https://slstapi.xjtvs.com.cn' + endpoint + '?' + q,
        {'Origin': 'https://www.xjtvs.com.cn', 'Referer': PAGE},
        limit=524288)
    d = json.loads(body)
    if d.get('success') is not True or not isinstance(d.get('data'), list):
        raise ValueError('台表异常 %s' % str(d.get('msg') or '')[:30])
    urls, forbidden = {}, set()
    for key, name, cid, call, path in CHANNELS:
        hits = [v for v in d['data'] if str(v.get('Id')) == cid
                and str(v.get('SimpleName') or '').strip() == call]
        if len(hits) == 1 and hits[0].get('IsForbidden') is True:
            forbidden.add(key)
            continue
        if len(hits) != 1:
            continue
        raw = str(hits[0].get('PlayStreamUrl') or '')
        p = urllib.parse.urlparse(raw)
        # 照93宽容校验：官方换子域名/路径不误杀（Id+台名已精确对）
        if p.scheme == 'https' \
                and (p.hostname or '').endswith('.xjtvs.com.cn') \
                and p.path.endswith('.m3u8'):
            urls[key] = raw
    if not urls and not forbidden:
        raise ValueError('台表无可播台')
    return urls, forbidden


_urls_lock = threading.Lock()


def _urls(force=False):
    # 单飞：6台并发只现签一次，不并发锤官网材料/台表
    with _urls_lock:
        with _lock:
            if not force and _cache['exp'] > time.time() and _cache['urls']:
                return _cache['urls'], _cache['forbidden']
        try:
            urls, forbidden = _sign_once(_material(force))
        except Exception:
            urls, forbidden = _sign_once(_material(True))
        with _lock:
            _cache['urls'] = urls
            _cache['forbidden'] = forbidden
            _cache['exp'] = time.time() + 300
        return urls, forbidden


def _resolve(key):
    try:
        urls, forbidden = _urls()
    except Exception as e:
        return '', {}, type(e).__name__ + str(e)[:40]
    if key in forbidden:
        return '', {}, '官网禁播这档'
    url = urls.get(key, '')
    if not url:
        return '', {}, '台表没给'
    return url, {'User-Agent': UA,
                 'Origin': 'https://www.xjtvs.com.cn',
                 'Referer': PAGE}, ''



def channels(): return [c[1] for c in CHANNELS]
def resolve(name):
    key=next((c[0] for c in CHANNELS if c[1]==name),None)
    if not key: return ''
    try:
        r=_resolve(key)
        return r[0] if isinstance(r,tuple) else (r or '')
    except Exception:
        return ''

CHANNELS_ALL = [['卫视频道', '新疆卫视 -15', 'xinjiang:xjtv-1'], ['新疆', '维吾尔语新闻综合', 'xinjiang:xjtv-2'], ['新疆', '哈萨克语新闻综合', 'xinjiang:xjtv-3'], ['新疆', '新疆汉语综艺', 'xinjiang:xjtv-4'], ['新疆', '维吾尔语影视', 'xinjiang:xjtv-5'], ['新疆', '新疆体育健康', 'xinjiang:xjtv-7'], ['新疆', '新疆少儿', 'xinjiang:xjtv-8']]

def channels_all(): return list(CHANNELS_ALL)
def resolve_sid(sid):
    for grp, nm, s in CHANNELS_ALL:
        if s == sid:
            # 带官方头交付（照93）：丢头清单会被官网拒，报502
            key = s.split(':', 1)[1]
            try:
                url, header, _err = _resolve(key)
            except Exception:
                return ('', {})
            return (url, header)
    return ('', {})
