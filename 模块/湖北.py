# -*- coding: utf-8 -*-
"""湖北模块：湖北综合/经视/影视/教育/垄上5台官方现签。
官方电视直播页每次生成带 auth_key 的清单地址，票约30分钟；
点台现取、缓存90秒，调度通用缓存票龄一半后台续签，清单拉失败强制重取，
不写死签名地址。坏了只换本文件。
接口 resolve_sid(sid)->(url,headers)，resolve(台名)->url，channels()->台表。
"""
import re
import threading
import time
import urllib.parse
import urllib.request

_PAGE = 'https://news.hbtv.com.cn/app/tv/431'
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
       'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36')
HEADERS = {'User-Agent': _UA, 'Referer': _PAGE}

# sid本地名 -> (显示名, 官方流文件名)
_STREAMS = {
    'hbzh': ('湖北综合', 'new-hbzh.m3u8'),
    'hbjs': ('湖北经视', 'new-hbjs.m3u8'),
    'hbys': ('湖北影视', 'new-hbys.m3u8'),
    'hbjy': ('湖北教育', 'new-hbjy.m3u8'),
    'hbls': ('湖北垄上', 'new-hbls.m3u8'),
}
CHANNELS = [('湖北', name, 'hbtv:' + sid)
            for sid, (name, _f) in _STREAMS.items()]

_cache = {'at': 0.0, 'urls': {}}
_lock = threading.Lock()


def _fetch_page_urls():
    req = urllib.request.Request(_PAGE, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=8) as resp:
        html = resp.read(1048576).decode('utf-8', 'replace')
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
    return urls


def _urls():
    now = time.time()
    if _cache['urls'] and now - _cache['at'] < 90:
        return _cache['urls']
    with _lock:
        now = time.time()
        if _cache['urls'] and now - _cache['at'] < 90:
            return _cache['urls']
        last = None
        for _ in range(2):
            try:
                urls = _fetch_page_urls()
                if all(f in urls for _n, f in _STREAMS.values()):
                    _cache['at'] = time.time()
                    _cache['urls'] = urls
                    return urls
                last = ValueError('page missing streams')
            except Exception as e:
                last = e
        # 官方页一时拉不到：旧票还没过期就先用旧的，续签下轮再试，不断播
        if _cache['urls']:
            return _cache['urls']
        raise last or ValueError('page empty')


def _hbtvresolve(local_id):
    row = _STREAMS.get(local_id)
    if not row:
        return ('', {})
    try:
        url = _urls().get(row[1], '')
    except Exception:
        return ('', {})
    return (url, dict(HEADERS)) if url else ('', {})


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
