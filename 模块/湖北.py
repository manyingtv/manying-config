# -*- coding: utf-8 -*-
"""湖北模块：湖北综合/经视/影视/教育/垄上5台官方现签。
官方电视直播页的 stream 地址带 auth_key 还不能直接播：CDN 清单有防盗链，
必须带官网下发的匿名 client-id Cookie 去 /ajax/get_cdn_leech 换票，
换回带 extrakey/aalook 的地址；新会话第一次拉清单固定403、重试才放行，
分片要求官网根 Referer。21版漏了换票，手机播不了（-1008），23版补上：
点台现取页 -> 换票 -> 预热清单吃掉首个403 -> 交调度通用缓存中转分片。
票约30分钟，模块缓存90秒，调度票龄一半后台续签，不断播。
接口 resolve_sid(sid)->(url,headers)，resolve(台名)->url，channels()->台表。
坏了只换本文件。
"""
import http.cookiejar
import json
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
# 分片/清单认官网根 Referer，不是直播页地址（21版写直播页也是错的）
HEADERS = {'User-Agent': _UA, 'Referer': 'https://news.hbtv.com.cn/'}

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
_cache = {'at': 0.0, 'urls': {}, 'client_id': ''}
_ticket_cache = {}
_lock = threading.Lock()


def _get(url, headers, timeout=8):
    req = urllib.request.Request(url, headers=headers)
    with _opener.open(req, timeout=timeout) as resp:
        return resp.status, resp.read(1048576)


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
    client_id = ''
    for cookie in _jar:
        if cookie.name == 'client-id':
            client_id = cookie.value
    if not client_id:
        raise ValueError('no client-id')
    if not all(f in urls for _n, f in _STREAMS.values()):
        raise ValueError('page missing streams')
    _cache['at'] = time.time()
    _cache['urls'] = urls
    _cache['client_id'] = client_id
    return urls, client_id


def _page(force=False):
    if not force and _cache['urls'] and time.time() - _cache['at'] < 90:
        return _cache['urls'], _cache['client_id']
    last = None
    for _ in range(2):
        try:
            return _fetch_page()
        except Exception as e:
            last = e
    if _cache['urls'] and _cache['client_id']:
        return _cache['urls'], _cache['client_id']
    raise last or ValueError('page empty')


def _leech(raw_url, client_id):
    url = (_LEECH + '?url=' + urllib.parse.quote(raw_url, safe='')
           + '&client-id=' + urllib.parse.quote(client_id, safe=''))
    _status, body = _get(url, {
        'User-Agent': _UA,
        'Referer': _PAGE,
        'X-Requested-With': 'XMLHttpRequest',
        'Accept': 'application/json',
    })
    data = json.loads(body.decode('utf-8', 'replace'))
    ticket = str(data.get('data') or '') if data.get('state') else ''
    parts = urllib.parse.urlsplit(ticket)
    query = urllib.parse.parse_qs(parts.query)
    if (parts.hostname != 'live21-cjy.hbtv.com.cn'
            or not query.get('extrakey') or not query.get('aalook')):
        raise ValueError('leech bad')
    return ticket


def _warmup(url):
    # 新会话第一次跨域拉清单固定403，第二次放行；预热吃掉403，
    # 调度随后拉清单不再撞。超时不重试，免得起播拖死。
    for _ in range(3):
        try:
            _status, body = _get(url, dict(HEADERS))
            if body.lstrip().startswith(b'#EXTM3U'):
                return True
        except urllib.error.HTTPError:
            continue
        except Exception:
            return False
    return False


def _hbtvresolve(local_id):
    row = _STREAMS.get(local_id)
    if not row:
        return ('', {})
    with _lock:
        now = time.time()
        hit = _ticket_cache.get(local_id)
        if hit and now - hit[0] < 90:
            return (hit[1], dict(HEADERS))
        last = None
        for attempt in range(2):
            try:
                urls, client_id = _page(force=attempt > 0)
                ticket = _leech(urls[row[1]], client_id)
                _warmup(ticket)
                _ticket_cache[local_id] = (time.time(), ticket)
                return (ticket, dict(HEADERS))
            except Exception as e:
                last = e
        if hit:
            return (hit[1], dict(HEADERS))
        return ('', {})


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
