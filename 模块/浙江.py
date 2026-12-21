# -*- coding: utf-8 -*-
"""浙江模块94：浙江卫视92点台现签。提取自豆瓣92/93嵌入模块cztv现签
（playInfo取多节点、auth_key签名、逐节点验清单），每次resolve重新现签
不进缓存。接口 resolve(台名)->官方清单地址，channels()->台名表。
清单中转固定地址由调度探针做，分片直连官方。"""
import gzip, hashlib, json, time, urllib.parse, urllib.request
_cztvCHANNELS = [('cztv-101', '浙江卫视', '浙江地方', '101')]
_cztvUA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
HEADERS = {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/'}
def _batch8get(url, headers, timeout=6):
    import gzip
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(1048576)
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    return raw.decode('utf-8', 'replace')


def _batch8param(channels, local_id):
    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None

    for row in channels:
        if row[0] == local_id:
            return row[3]
    return None



def _direct_verify(url, header=None, timeout=6):
    # 只验 m3u8 清单：Range 拉头 2KB，200/206 且含 #EXTM3U 算活。
    # 非 m3u8（flv 等）不验，避免误杀。
    if not url or not url.startswith('http'):
        return False
    header = header or {'User-Agent': 'qqlive', 'Referer': 'https://live.cctv.cn/'}
    if not url or '.m3u8' not in url.split('?')[0].lower():
        return True
    try:
        h = dict(header or {})
        h['Range'] = 'bytes=0-2047'
        h.setdefault('Accept', 'application/vnd.apple.mpegurl,*/*')
        h['Accept-Encoding'] = 'identity'
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status not in (200, 206):
                return False
            return b'#EXTM3U' in r.read(2048)
    except Exception:
        return False



def _cztvresolve(local_id):
    import hashlib
    import json
    import time
    import urllib.parse
    param = _batch8param(_cztvCHANNELS, local_id)
    if not param:
        return ('', {})
    try:
        text = _batch8get(
            'https://zlive-das.cztv.com/zapp/live/tv/channel/playInfo?channelId=%s&platform=WEB' % param,
            {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/',
             'Accept': 'application/json'}, timeout=6)
        payload = json.loads(text)
        if payload.get('success') is not True or int(payload.get('code') or 0) != 200:
            return ('', {})
        streams = (payload.get('data') or {}).get('multiBitrateStreamList') or []
        by_code = {}
        for stream in streams:
            by_code.setdefault(str(stream.get('bitrateCode') or '').upper(), stream)
        ordered = [by_code[c] for c in ('1080P', '720P') if c in by_code]
        ordered += [s for s in streams
                    if str(s.get('bitrateCode') or '').upper() not in ('AUDIO', '1080P', '720P')]
        # 多节点逐个签+验拉清单，通的给播放器；1080P全坏降720P同法，
        # 全坏/超预算回1080P首节点不回空（坏节点排第一整台死的实证修复）
        candidates, seen = [], set()
        for stream in ordered:
            for raw in stream.get('urlList') or []:
                url = str(raw or '').strip()
                parts = urllib.parse.urlsplit(url)
                if parts.scheme not in ('http', 'https') or not parts.path.lower().endswith('.m3u8'):
                    continue
                key = parts.netloc + parts.path
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(parts)
        if not candidates:
            return ('', {})
        header = {'User-Agent': _cztvUA, 'Referer': 'https://www.cztv.com/'}
        def _sign(parts):
            ts = str(int(time.time() * 1000))
            digest = hashlib.md5(
                ('%s-%s-0-0-CHWr9VybUeBZE1VB' % (parts.path, ts)).encode()).hexdigest()
            query = urllib.parse.parse_qsl(parts.query)
            query.append(('auth_key', '%s-0-0-%s' % (ts, digest)))
            return urllib.parse.urlunsplit(
                (parts.scheme, parts.netloc, parts.path,
                 urllib.parse.urlencode(query), ''))
        deadline = time.time() + 15
        first_signed = ''
        for parts in candidates:
            signed = _sign(parts)
            if not first_signed:
                first_signed = signed
            remain = deadline - time.time()
            if remain <= 0.6:
                break
            if _direct_verify(signed, header, timeout=min(3, remain)):
                return (signed, header)
        return (first_signed, header)
    except Exception:
        pass
    return ('', {})


CHANNELS = {'浙江卫视': 'cztv-101'}
def channels(): return list(CHANNELS)
def resolve(name):
    local = CHANNELS.get(name)
    if not local:
        return ''
    url, _header = _cztvresolve(local)
    return url or ''
