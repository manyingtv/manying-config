# -*- coding: utf-8 -*-
"""湖北模块：湖北综合/经视/影视/教育/垄上5台官方现签。
官方电视直播页的 stream 地址带 auth_key 还不能直接播：CDN 清单有防盗链，
必须带官网下发的匿名 client-id Cookie 去 /ajax/get_cdn_leech 换票，
换回带 extrakey/aalook 的地址；新会话第一次拉清单固定403、重试才放行。
24版清单在本模块同一 Cookie 会话现取仍502：官网页还有一条
WebSocket 心跳（wss://remote-wa.cjyun.org.cn/liveweb，每10秒发
client_id/aa_look/client_token），client 不上线 CDN 清单固定403，
换票 extrakey 只对在线 client 有效（和广电云同类）。29版补纯标准库
WS 心跳：点台先上线再换票拉清单，心跳线程保活、空闲120秒自动关。
票约30分钟，模块票缓存90秒、清单缓存3秒，播放器轮询清单时
自动换新票，不断播。
接口 manifest_sid(sid)->(清单文本,清单地址,分片头)，
resolve_sid(sid)->(url,headers)，resolve(台名)->url，channels()->台表。
坏了只换本文件（调度只认 manifest_sid 这一口）。
"""
import base64
import http.client
import http.cookiejar
import json
import os
import socket
import ssl
import struct
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

_PAGE = 'https://news.hbtv.com.cn/app/tv/431'
_LEECH = 'https://news.hbtv.com.cn/ajax/get_cdn_leech'
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
       'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
# 分片认官网根 Referer（调度中转分片时带这组头）
HEADERS = {'User-Agent': _UA, 'Referer': _PAGE,
           'Origin': 'https://news.hbtv.com.cn'}
# 清单在本模块会话里拉：照官网页内跨域 fetch 的头，Referer 是直播页本身
_MANIFEST_HEADERS = {
    'User-Agent': _UA,
    'Referer': _PAGE,
    'Origin': 'https://news.hbtv.com.cn',
    'Accept': '*/*',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'cross-site',
}

_STREAMS = {
    'hbzh': ('湖北综合', 'new-hbzh.m3u8'),
    'hbjs': ('湖北经视', 'new-hbjs.m3u8'),
    'hbys': ('湖北影视', 'new-hbys.m3u8'),
    'hbjy': ('湖北教育', 'new-hbjy.m3u8'),
    'hbls': ('湖北垄上', 'new-hbls.m3u8'),
}
CHANNELS = [('湖北', name, 'hbtv:' + sid)
            for sid, (name, _f) in _STREAMS.items()]

_jar = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(_jar))
_cache = {'at': 0.0, 'urls': {}, 'client_id': '', 'aa_look': '',
          'client_token': ''}
_ws = {'sock': None, 'key': '', 'last_use': 0.0, 'thread': None}
_ticket_cache = {}
_manifest_cache = {}
_lock = threading.Lock()


def _get(url, headers, timeout=8):
    req = urllib.request.Request(url, headers=headers)
    try:
        with _opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(1048576)
    except http.client.IncompleteRead as e:
        # 官网页偶发截断，拿到 stream 段就能用，别整页判死
        return 200, e.partial or b''


def _fetch_page():
    _status, body = _get(_PAGE, {
        'User-Agent': _UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    })
    html = body.decode('utf-8', 'replace')
    urls = {}
    for url in re.findall(r'stream:\s*"(https://[^"]+\.m3u8[^"]*)"', html):
        parts = urllib.parse.urlsplit(url)
        if parts.hostname != 'live21-cjy.hbtv.com.cn':
            continue
        fname = parts.path.rsplit('/', 1)[-1]
        m = re.search(r'auth_key=(\d+)-', parts.query)
        if not m or int(m.group(1)) < time.time() + 300:
            continue
        urls[fname] = url
    jar = {c.name: c.value for c in _jar}
    client_id = jar.get('client-id', '')
    if not client_id or not jar.get('aa-look'):
        raise ValueError('no client-id')
    if not urls:
        raise ValueError('page missing streams')
    merged = dict(_cache['urls'])
    merged.update(urls)
    _cache['at'] = time.time()
    _cache['urls'] = merged
    urls = merged
    _cache['client_id'] = client_id
    _cache['aa_look'] = jar.get('aa-look', '')
    _cache['client_token'] = jar.get('client-token', '')
    return urls, client_id


def _page(force=False):
    if not force and _cache['urls'] and time.time() - _cache['at'] < 90:
        return _cache['urls'], _cache['client_id']
    last = None
    for _ in range(3):
        try:
            urls, client_id = _fetch_page()
            # 页截断时靠合并缓存补齐；5台齐了才停，缺台再拉一遍
            if all(f in urls for _n, f in _STREAMS.values()):
                return urls, client_id
            last = ValueError('page missing streams')
        except Exception as e:
            last = e
    if _cache['urls'] and _cache['client_id']:
        return _cache['urls'], _cache['client_id']
    raise last or ValueError('page empty')

_WS_HOST = 'remote-wa.cjyun.org.cn'


def _ws_send(sock, text):
    data = text.encode('utf-8')
    mask = os.urandom(4)
    ln = len(data)
    if ln < 126:
        head = bytes([0x81, 0x80 | ln])
    elif ln < 65536:
        head = bytes([0x81, 0xFE]) + struct.pack('>H', ln)
    else:
        head = bytes([0x81, 0xFF]) + struct.pack('>Q', ln)
    sock.sendall(head + mask
                 + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def _ws_connect():
    raw = socket.create_connection((_WS_HOST, 443), timeout=8)
    sock = ssl.create_default_context().wrap_socket(
        raw, server_hostname=_WS_HOST)
    key = base64.b64encode(os.urandom(16)).decode()
    sock.sendall((
        'GET /liveweb HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\n'
        'Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n'
        'Sec-WebSocket-Version: 13\r\n'
        'Origin: https://news.hbtv.com.cn\r\nUser-Agent: %s\r\n\r\n'
        % (_WS_HOST, key, _UA)).encode())
    resp = b''
    sock.settimeout(8)
    while b'\r\n\r\n' not in resp:
        chunk = sock.recv(4096)
        if not chunk:
            raise ValueError('ws handshake empty')
        resp += chunk
    if b' 101 ' not in resp.split(b'\r\n', 1)[0]:
        raise ValueError('ws handshake bad')
    return sock


def _ws_msg():
    return json.dumps({'client_id': _cache['client_id'],
                       'aa_look': _cache['aa_look'],
                       'client_token': _cache['client_token']})


def _ws_heartbeat(sock, key):
    while _ws['sock'] is sock:
        time.sleep(10)
        if _ws['sock'] is not sock:
            return
        if time.time() - _ws['last_use'] > 120:
            break
        try:
            _ws_send(sock, _ws_msg())
        except Exception:
            break
    if _ws['sock'] is sock:
        _ws['sock'] = None
        _ws['key'] = ''
    try:
        sock.close()
    except Exception:
        pass


def _ws_online():
    # 调用方持 _lock。client 上线后 CDN 才放行清单；身份变了重连。
    _ws['last_use'] = time.time()
    key = _cache['client_id']
    if _ws['sock'] is not None and _ws['key'] == key:
        return
    old = _ws['sock']
    _ws['sock'] = None
    _ws['key'] = ''
    if old is not None:
        try:
            old.close()
        except Exception:
            pass
    sock = _ws_connect()
    _ws_send(sock, _ws_msg())
    _ws['sock'] = sock
    _ws['key'] = key
    t = threading.Thread(target=_ws_heartbeat, args=(sock, key),
                         daemon=True)
    _ws['thread'] = t
    t.start()
    time.sleep(0.5)


def _leech(raw_url, client_id):
    url = (_LEECH + '?url=' + urllib.parse.quote(raw_url, safe='')
           + '&client-id=' + urllib.parse.quote(client_id, safe=''))
    _status, body = _get(url, {
        'User-Agent': _UA,
        'Referer': _PAGE,
        'Origin': 'https://news.hbtv.com.cn',
        'X-Requested-With': 'XMLHttpRequest',
        'Accept': 'application/json',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Sec-Fetch-Dest': 'empty',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Site': 'same-origin',
    })
    data = json.loads(body.decode('utf-8', 'replace'))
    ticket = str(data.get('data') or '') if data.get('state') else ''
    parts = urllib.parse.urlsplit(ticket)
    query = urllib.parse.parse_qs(parts.query)
    if (parts.hostname != 'live21-cjy.hbtv.com.cn'
            or not query.get('extrakey') or not query.get('aalook')):
        raise ValueError('leech bad')
    return ticket


def _fetch_manifest(ticket):
    # 新会话第一次跨域拉清单固定403，第二次才放行；必须在本模块
    # 同一 Cookie 会话里拉到真清单才算数，失败抛错不交半成品。
    last = None
    for _ in range(3):
        try:
            _status, body = _get(ticket, dict(_MANIFEST_HEADERS), timeout=10)
            text = body.decode('utf-8', 'replace')
            if text.lstrip().startswith('#EXTM3U'):
                return text
            last = ValueError('manifest not hls')
        except Exception as e:
            last = e
    raise last or ValueError('manifest empty')


def _ticket(local_id, force=False):
    # 调用方持 _lock。票缓存90秒，force 时清缓存重取页重换票。
    row = _STREAMS[local_id]
    now = time.time()
    hit = _ticket_cache.get(local_id)
    if hit and not force and now - hit[0] < 90:
        return hit[1]
    last = None
    for attempt in range(2):
        try:
            urls, client_id = _page(force=force or attempt > 0)
            if row[1] not in urls:
                raise ValueError('stream missing')
            _ws_online()
            ticket = _leech(urls[row[1]], client_id)
            _ticket_cache[local_id] = (time.time(), ticket)
            return ticket
        except Exception as e:
            last = e
    if hit and not force:
        return hit[1]
    raise last or ValueError('ticket empty')


def _hbtvresolve(local_id):
    if local_id not in _STREAMS:
        return ('', {})
    with _lock:
        try:
            return (_ticket(local_id), dict(HEADERS))
        except Exception:
            return ('', {})


def manifest_sid(sid):
    # 调度24版专用：清单在本模块会话现取，调度只改写分片不重拉清单。
    pref, _, local_id = sid.partition(':')
    if pref != 'hbtv' or local_id not in _STREAMS:
        return ('', '', {})
    with _lock:
        now = time.time()
        hit = _manifest_cache.get(local_id)
        if hit and now - hit[0] < 3:
            return (hit[1], hit[2], dict(HEADERS))
        last = None
        for force in (False, True):
            try:
                ticket = _ticket(local_id, force=force)
                text = _fetch_manifest(ticket)
                _manifest_cache[local_id] = (time.time(), text, ticket)
                return (text, ticket, dict(HEADERS))
            except Exception as e:
                last = e
                _ticket_cache.pop(local_id, None)
        raise last or ValueError('manifest empty')


def channels():
    return list(CHANNELS)


def resolve_sid(sid):
    pref, _, local = sid.partition(':')
    if pref != 'hbtv':
        return ('', {})
    return _hbtvresolve(local)


def resolve(name):
    for _grp, nm, sid in CHANNELS:
        if nm == name or (name == '垄上频道' and nm == '湖北垄上'):
            return resolve_sid(sid)[0]
    return ''
