# -*- coding: utf-8 -*-
"""四川模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
接口 resolve_sid(sid)->(url,headers)，resolve(台名)->url，channels()->台表。
坏了只换本文件，豆瓣调度不动。"""
from __future__ import annotations
import base64
import hashlib
import http.client
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import urllib.request
import uuid
import base64
import calendar
import hashlib
import json
import random
import re
import threading
import time
import urllib.parse
import urllib.request
import hashlib as _b2_hashlib
import hmac as _b2_hmac
import json as _b2_json
import re as _b2_re
import time as _b2_time
import urllib.error as _b2_uerr
import urllib.parse as _b2_uparse
import urllib.request as _b2_ureq
import uuid as _b2_uuid
import base64 as _gdtv_base64
import hashlib as _gdtv_hashlib
import hmac as _gdtv_hmac
import json as _gdtv_json
import os as _gdtv_os
import socket as _gdtv_socket
import ssl as _gdtv_ssl
import time as _gdtv_time
import urllib.parse as _gdtv_parse
import urllib.request as _gdtv_request
import uuid as _gdtv_uuid
import datetime as _jiangmen_datetime
import hashlib as _jiangmen_hashlib
import json as _jiangmen_json
import time as _jiangmen_time
import urllib.request as _jiangmen_request
import json as _hnntv_json
import time as _hnntv_time
import urllib.parse as _hnntv_parse
import urllib.request as _hnntv_request
import hashlib as _xq4hashlib
import http.cookiejar as _xq4cookiejar
import json as _xq4json
import re as _xq4re
import time as _xq4time
import urllib.parse as _xq4parse
import urllib.request as _xq4request
import base64 as _iqilu_base64
import hashlib as _iqilu_hashlib
import json as _iqilu_json
import re as _iqilu_re
import time as _iqilu_time
import urllib.request as _iqilu_urlreq
import json as _shandongcounties_json
import time as _shandongcounties_time
import urllib.request as _shandongcounties_urlreq
import re as _qtv_re
import urllib.request as _qtv_urlreq

_sichuanCHANNELS = []

def _sichuanresolve(local_id):
    return ('', {})

_chengduCHANNELS = [('cdtv1', '成都新闻综合', '四川', (4845, 563, True, ('cdtv1', 'cdtv1high'))), ('cdtv2', '成都经济资讯', '四川', (4845, 562, True, ('cdtv2', 'cdtv2high'))), ('cdtv3', '成都都市生活', '四川', (4845, 561, True, ('cdtv3', 'cdtv3high'))), ('cdtv4', '成都影视文艺', '四川', (4845, 560, True, ('cdtv4', 'cdtv4high'))), ('cdtv5', '成都公共', '四川', (4845, 559, True, ('cdtv5', 'cdtv5high'))), ('cdtv6', '成都少儿', '四川', (4845, 558, True, ('cdtv6', 'cdtv6high'))), ('cdrcxf', '成都蓉城先锋', '四川', (4845, 592, True, ('dangjiao', 'dangjiaohigh'))), ('jy', '简阳新闻综合', '四川', (4844, 578, False, ('jianyang',))), ('pz', '彭州电视台', '四川', (4844, 576, False, ('pengzhou',))), ('qbj', '青白江电视台', '四川', (4844, 584, False, ('qingbaijiang',))), ('pj', '蒲江电视台', '四川', (4844, 571, False, ('pujiang',))), ('dy', '大邑综合', '四川', (4844, 572, False, ('dayi',))), ('jt', '金堂电视台', '四川', (4844, 573, False, ('jintang',))), ('ql', '邛崃综合', '四川', (4844, 575, False, ('qionglai',))), ('pd', '郫都新闻综合', '四川', (4844, 580, False, ('pidu',))), ('sl', '双流综合', '四川', (4844, 581, False, ('shuangliu',))), ('wj', '温江电视台', '四川', (4844, 582, False, ('wenjiang',))), ('xd', '新都电视台', '四川', (4844, 583, False, ('xindu',))), ('ch', '成华有线电视', '四川', (4844, 586, False, ('chenghua',))), ('wh', '武侯电视台', '四川', (4844, 587, False, ('wuhou',))), ('jn', '金牛电视台', '四川', (4844, 588, False, ('jntv',))), ('qy', '青羊电视台', '四川', (4844, 589, False, ('qingyang',))), ('jj', '锦江电视', '四川', (4844, 590, False, ('jinjiang',))), ('gx', '成都高新电视台', '四川', (4844, 591, False, ('gaoxin',)))]

def _chengduresolve(local_id):
    import json as _j, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up
    _row = next((r for r in _chengduCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _cat, _code, _main, _keys = _row[3]
    try:
        _req = _u.Request('https://rmtapi.cditv.cn/show/%s-%s.html' % (_cat, _code),
                          headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'})
        with _u.urlopen(_req, timeout=6) as _r:
            _d = _j.loads(_r.read(524288).decode('utf-8', 'replace'))
        if _d.get('state') is not True or _d.get('result') != 1 or _d.get('code') != 0 or not _d.get('data'):
            return ('', {})
        _data = _d['data']
        _cands = []
        for _v in ((_data.get('ios_HDlive_url') if _main else None),
                   (_data.get('android_HDlive_url') if _main else None),
                   _data.get('android_url'), _data.get('ios_url')):
            if _v and _v not in _cands:
                _cands.append(_v)
        for _raw in _cands:
            _p = _up(_raw)
            _segs = [s.split('.')[0].lower() for s in _p.path.split('/')[1:-1]]
            _segs = [s for s in _segs if s and s != 'live']
            if (_p.scheme in ('http', 'https') and (_p.hostname or '').endswith('cditv.cn')
                    and _p.path.endswith('.m3u8') and 'wsSecret=' in _p.query and 'wsTime=' in _p.query
                    and _segs and all(s in _keys for s in _segs)):
                if _main and _p.scheme == 'http':
                    _raw = 'https://' + _raw.split('://', 1)[1]
                return (_raw, {})
        return ('', {})
    except Exception:
        return ('', {})

_sichuancitiesCHANNELS = [('mytv1', '绵阳新闻综合', '四川', {'kind': 'html', 'city': '绵阳', 'page': 'http://www.myntv.cn/html/zb/mytv1.asp', 'media': 'http://fjgcl.myxwcm.cn/live/9ff5a9b001971000b986a10c00000000/playlist.m3u8'}), ('lztv1', '泸州新闻综合', '四川', {'kind': 'html', 'city': '泸州', 'page': 'https://www.luzhoubs.com/lztv1/index.html', 'media': 'https://m3u8channel.luzhoubs.com/nmip-media/channellive/channel106011/playlist.m3u8'}), ('lztv3', '泸州科教生活', '四川', {'kind': 'html', 'city': '泸州', 'page': 'https://www.luzhoubs.com/lztv3/index.html', 'media': 'https://m3u8channel.luzhoubs.com/nmip-media/channellive/channel103074/playlist.m3u8'}), ('sntv1', '遂宁综合', '四川', {'kind': 'html', 'city': '遂宁', 'page': 'https://www.snxw.com/', 'media': 'https://szyplaytv.snxw.com/live/xwzh/playlist.m3u8'}), ('njtv1', '内江综合', '四川', {'kind': 'neijiang', 'city': '内江', 'page': 'https://xmt.njrbs.cn/bencandy.php?fid=43&id=972', 'media': 'https://stream.njrbs.cn/hls_njtv_direct/1.m3u8'}), ('dztv1', '达州新闻综合', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13560916', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel104234/playlist.m3u8', 'contentId': '13560916'}), ('dztv2', '达州文化生活', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13560089', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel104727/playlist.m3u8', 'contentId': '13560089'}), ('tctv', '达州通川', '四川', {'kind': 'nmip', 'city': '达州', 'page': 'https://www.dzrm.cn/cms/tv/13559838', 'media': 'https://m3u8channel.dzrm.cn/nmip-media/channellive/channel105011/playlist.m3u8', 'contentId': '13559838'}), ('bztv1', '巴中综合', '四川', {'kind': 'bazhong', 'city': '巴中', 'page': 'https://www.bzgd.com/1902/index', 'media': 'https://livetv.bzitv.cn/live/260315BZTVlive1001/hls.m3u8', 'contentId': '6725'}), ('bztv2', '巴中文旅生活', '四川', {'kind': 'bazhong', 'city': '巴中', 'page': 'https://www.bzgd.com/1902/index', 'media': 'https://livetv.bzitv.cn/live/260613BZTVlive1002/hls.m3u8', 'contentId': '6726'}), ('gztv1', '甘孜综合', '四川', {'kind': 'nmip', 'city': '甘孜', 'page': 'https://www.ganzitv.com/cms/tv/1027139', 'media': 'https://m3u8channel.ganzitv.com/nmip-media/channellive/channel1/playlist.m3u8', 'contentId': '1027139'}), ('abtv1', '阿坝新闻综合', '四川', {'kind': 'aba', 'city': '阿坝', 'page': 'https://www.aba-news.com.cn/', 'media': 'https://apppull.aba-news.com.cn/live/be5325350190100009f6751d00000000/playlist.m3u8', 'contentId': '1523946498072231937'}), ('abtv2', '阿坝藏语综合', '四川', {'kind': 'aba', 'city': '阿坝', 'page': 'https://www.aba-news.com.cn/', 'media': 'https://apppull.aba-news.com.cn/live/be57fb5401901000b611a82100000000/playlist.m3u8', 'contentId': '1504727504570355714'}), ('gytv1', '广元新闻综合', '四川', {'kind': 'dfsx', 'city': '广元', 'page': 'https://m.dzsm.com/cms/a/1006352/content', 'media': 'https://m3u8.channel.dzsm.com/nmip-media/channellive/channel100999/playlist.m3u8', 'contentId': '1006352', 'liveId': 100999, 'apiBase': 'https://api.dzsm.com/cms/public', 'sourceField': 'component'}), ('ybtv1', '宜宾新闻综合', '四川', {'kind': 'dfsx', 'city': '宜宾', 'page': 'https://m.yibinrm.cn/cms/a/43174882/content', 'media': 'https://aliplay.yibinrm.cn/yryb/tv1.m3u8', 'contentId': '43174882', 'liveId': 100134, 'apiBase': 'https://m.yibinrm.cn/v2/cms/public', 'sourceField': 'link'}), ('ybtv2', '宜宾科教文旅', '四川', {'kind': 'dfsx', 'city': '宜宾', 'page': 'https://m.yibinrm.cn/cms/a/43174964/content', 'media': 'https://aliplay.yibinrm.cn/yryb/tv2.m3u8', 'contentId': '43174964', 'liveId': 100989, 'apiBase': 'https://m.yibinrm.cn/v2/cms/public', 'sourceField': 'link'}), ('lstv1', '凉山新闻综合', '四川', {'kind': 'dfsx', 'city': '凉山', 'page': 'https://m.i0834.cn/cms/a/1052185/content', 'media': 'https://tvlive.i0834.cn/nmip-media/channellive/channel114103/playlist.m3u8', 'contentId': '1052185', 'liveId': 114103, 'apiBase': 'https://m.i0834.cn/v2/cms/public', 'sourceField': 'component'}), ('lstv2', '凉山彝语综合', '四川', {'kind': 'dfsx', 'city': '凉山', 'page': 'https://m.i0834.cn/cms/a/1056318/content', 'media': 'https://tvlive.i0834.cn/nmip-media/channellive/channel115044/playlist.m3u8', 'contentId': '1056318', 'liveId': 115044, 'apiBase': 'https://m.i0834.cn/v2/cms/public', 'sourceField': 'component'}), ('yatv1', '雅安新闻综合', '四川', {'kind': 'dfsx', 'city': '雅安', 'page': 'https://m.yunxya.com/cms/a/1030244/content', 'media': 'http://m3u8channel.yunxya.com/nmip-media/channellive/channel100966/playlist.m3u8', 'contentId': '1030244', 'liveId': 100028, 'apiBase': 'https://m.yunxya.com/v2/cms/public', 'sourceField': 'link'}), ('lshantv1', '乐山新闻综合', '四川', {'kind': 'cloud', 'city': '乐山', 'page': 'https://rmt.leshan.cn/', 'media': 'https://pwpull.leshan.cn/live/21609091019110008654ed1a00000000/playlist.m3u8', 'contentId': '1742401486903521281', 'nodeId': '1817400274017325058', 'tenant': 'YTExMDA=', 'signed': True, 'dispatch': True}), ('mstv1', '眉山综合', '四川', {'kind': 'cloud', 'city': '眉山', 'page': 'https://mszy.mseke.cn/', 'media': 'http://mspull.mseke.cn/live/4027d88f01a2100006369e9900000000/playlist.m3u8', 'contentId': '1867078614933381121', 'nodeId': '1867459318922403842', 'tenant': 'bTE0MDA=', 'signed': True, 'dispatch': True}), ('zytv1', '资阳新闻综合', '四川', {'kind': 'ziyang', 'city': '资阳', 'page': 'https://www.zyrb.com.cn/tvradio_dvw/tv_detail_dvw.html?domain=https://appmgr.zyrb.com.cn&tv_id=1', 'media': 'https://zytvpull.zyrb.com.cn/live/sobeystream_1752554871.m3u8', 'contentId': '1'}), ('dytv1', '德阳新闻综合', '四川', {'kind': 'deyang', 'city': '德阳', 'page': 'https://download.deyangnews.cn/', 'media': 'https://zb.dywang.cn/live/xwpd.m3u8', 'contentId': '1'}), ('pzhtv1', '攀枝花新闻综合', '四川', {'kind': 'panzhihua', 'city': '攀枝花', 'page': 'https://www.pzhxinwen.cn/html/rft/live.html?channelId=d1f8066886ea4ed1a4f55acea5ef42bc&type=1&siteId=4399a78804af48b285f25614750a77fe', 'media': 'https://pzhlive.pzhxinwen.cn/pzhxw/pzh_xw.m3u8', 'contentId': 'd1f8066886ea4ed1a4f55acea5ef42bc', 'siteId': '4399a78804af48b285f25614750a77fe'}), ('nctv1', '南充综合', '四川', {'kind': 'cloud', 'city': '南充', 'page': 'https://rmt.cnncw.cn/', 'media': 'https://ncpull.cnncw.cn/live/2be69226019c10009bf1323e00000000/playlist.m3u8', 'contentId': '1962907990741680130', 'nodeId': '1835203958696394753', 'tenant': 'TjEzMDA=', 'signed': True, 'dispatch': True})]

def _sichuancitiesresolve(local_id):
    import hashlib as _h, json as _j, re as _re, time as _t, urllib.request as _u
    from urllib.parse import urlparse as _up, urljoin as _uj, urlencode as _ue
    _row = next((r for r in _sichuancitiesCHANNELS if r[0] == local_id), None)
    if not _row:
        return ('', {})
    _c = _row[3]
    _dl = _t.monotonic() + 20
    _page = _c['page']
    _origin = '%s://%s' % (_up(_page).scheme, _up(_page).netloc)
    _mh = {'User-Agent': 'Mozilla/5.0', 'Referer': _page, 'Origin': _origin}
    def _get(_url, _headers=None, _data=None):
        _to = _dl - _t.monotonic()
        if _to <= 0.1:
            raise TimeoutError
        _hd = {'User-Agent': 'Mozilla/5.0', 'Accept': '*/*'}
        _hd.update(_headers or {})
        _req = _u.Request(_url, data=_data, headers=_hd)
        with _u.urlopen(_req, timeout=_to) as _r:
            _buf = b''
            while len(_buf) <= 1048576:
                if _t.monotonic() > _dl:
                    raise TimeoutError
                _chunk = _r.read(65536)
                if not _chunk:
                    break
                _buf += _chunk
            return _buf.decode('utf-8', 'replace')
    def _json(_url, _headers=None, _data=None):
        _err = None
        for _i in range(3):
            try:
                return _j.loads(_get(_url, _headers, _data))
            except Exception as _e:
                _err = _e
                if _dl - _t.monotonic() < 3:
                    break
        raise _err
    _exp = _up(_c['media'])
    def _media(_raw):
        _p = _up(str(_raw or ''))
        if (_p.scheme not in ('http', 'https') or _p.hostname != _exp.hostname
                or _p.path != _exp.path or _p.port or _p.username or _p.fragment
                or (_exp.scheme == 'https' and _p.scheme != 'https')):
            raise ValueError('media mismatch')
        if _row[0] == 'mytv1' and ('wsSecret=' not in _p.query or 'wsTime=' not in _p.query):
            raise ValueError('no sign')
        return _raw
    def _sign(_raw, _cfg):
        _p = _up(_media(_raw) if _up(_raw).path == _exp.path else _raw)
        _data = (_cfg or {}).get('data') or {}
        _host = str(_data.get('antiTheftChainAddressHD') or _data.get('antiTheftChainAddress') or '').strip()
        if _up(_host).hostname != _p.hostname:
            raise ValueError('sign host')
        import base64 as _b64
        _key = _b64.b64decode(_data.get('antiTheftChainKey') or '').decode('utf-8')
        if not _key or len(_key) > 256:
            raise ValueError('sign key')
        _tm = str(int(_t.time()) + 60)
        _sec = _h.md5((_key + _p.path + _tm).encode()).hexdigest()
        _sep = '&' if _p.query else '?'
        _q = _re.sub(r'(^|&)ws(Secret|Time)=[^&]*', '', _p.query).strip('&')
        _base = '%s://%s%s' % (_p.scheme, _p.netloc, _p.path)
        return _base + '?' + ((_q + '&') if _q else '') + 'wsSecret=%s&wsTime=%s' % (_sec, _tm)
    try:
        _kind = _c['kind']
        _cloudcfg = None
        if _kind == 'html':
            _txt = _re.sub(r'<!--[\s\S]*?-->', '', _get(_page)).replace('&amp;', '&').replace('\\/', '/')
            _url = None
            for _m in _re.findall(r'(?:https?:)?//[^\s"\'<>]+\.m3u8[^\s"\'<>]*', _txt):
                try:
                    _url = _media(_uj(_page, _m)); break
                except Exception:
                    pass
            if not _url:
                return ('', {})
        elif _kind == 'nmip':
            _d = _json(_origin + '/cms/home/content?id=' + str(_c['contentId']))
            if str(_d.get('id')) != str(_c['contentId']):
                return ('', {})
            _live = next((x for x in ((_d.get('exdata') or {}).get('lives') or [])
                          if x.get('type') == 1 and x.get('m3u8_url')), None)
            if not _live:
                return ('', {})
            _url = _media(_live['m3u8_url'])
        elif _kind == 'bazhong':
            _d = _json('https://www.bzgd.com/sctv/tv/index/tv.json')
            _r2 = next((x for x in ((_d.get('data') or {}).get('channel') or [])
                        if str(x.get('channelId')) == str(_c['contentId'])), None) if _d.get('rs') == 200 else None
            if not _r2 or not _r2.get('liveUrl'):
                return ('', {})
            _url = _media(_r2['liveUrl'])
        elif _kind == 'dfsx':
            _d = _json('%s/v2/contents/%s' % (_c['apiBase'], _c['contentId']))
            _f = _d.get('fields') or {}
            if str(_d.get('id')) != str(_c['contentId']) or _d.get('type') != 'live' or int(_f.get('live_id') or 0) != int(_c['liveId']):
                return ('', {})
            if _c.get('sourceField') == 'link':
                _url = _media(_f.get('link_url'))
            else:
                _d2 = _json(_c['apiBase'] + '/components', {'Content-Type': 'application/json'},
                            _j.dumps({'lives': [_c['liveId']]}).encode())
                _live = next((x for x in (_d2.get('lives') or [])
                              if int(x.get('id') or 0) == int(_c['liveId']) and x.get('type') == 1), None)
                if not _live or not _live.get('m3u8_url'):
                    return ('', {})
                _url = _media(_live['m3u8_url'])
        elif _kind == 'deyang':
            _d = _json('https://api.deyangnews.cn/cms-api/broadcast/list?mark=tv')
            _r2 = next((x for x in (_d.get('data') or []) if str(x.get('id')) == str(_c['contentId'])), None) \
                if _d.get('code') == 1 and _d.get('status') == 200 else None
            if not _r2 or _r2.get('mark') != 'tv' or _r2.get('videoStatus') != 1:
                return ('', {})
            _url = _media(_r2.get('streamH5'))
        elif _kind == 'panzhihua':
            _cfg = _json('https://www.pzhxinwen.cn/json/config/site.sitejson')
            if _cfg.get('id') != _c['siteId'] or _cfg.get('domain') != 'https://www.pzhxinwen.cn' \
                    or not _re.match(r'^[a-zA-Z0-9]{16,128}$', str(_cfg.get('apiSign') or '')):
                return ('', {})
            _params = {'type': '1', 'siteId': _c['siteId'], 'appId': '', 'userId': '',
                       'currentTimeMillis': str(int(_t.time() / 30) * 30000)}
            _params['signature'] = _h.md5(''.join(sorted(list(_params.values()) + [_cfg['apiSign']])).encode()).hexdigest()
            _d = _json('https://www.pzhxinwen.cn/rftapi/api/rft/getLiveList',
                       {'Content-Type': 'application/x-www-form-urlencoded', 'X-Requested-With': 'XMLHttpRequest'},
                       _ue(_params).encode())
            _r2 = next((x for x in (_d.get('list') or []) if x.get('id') == _c['contentId']), None) \
                if str(_d.get('status')) == '200' else None
            if not _r2 or _r2.get('siteId') != _c['siteId'] or _r2.get('type') != 1 \
                    or _r2.get('status') != 1 or _r2.get('checkedStatus') != 1:
                return ('', {})
            _url = _media(_r2.get('url'))
        elif _kind == 'ziyang':
            _d = _json('https://appmgr.zyrb.com.cn/tvradio/Tvfront/getTvInfo?tv_id=' + str(_c['contentId']))
            _r2 = _d.get('data') if _d.get('code') == 200 else None
            if not _r2 or str(_r2.get('tv_id')) != str(_c['contentId']) or _r2.get('status') != 2:
                return ('', {})
            _url = _media(_r2.get('url'))
        elif _kind == 'neijiang':
            _html = _get(_page)
            _m1 = _re.search(r'<input\b[^>]*id="live_id"[^>]*value="([^"]+)"', _html, _re.I)
            _m2 = _re.search(r'<input\b[^>]*id="live_type"[^>]*value="(\d+)"', _html, _re.I)
            if not _m1 or not _m2 or _m2.group(1) != '107':
                return ('', {})
            _live = _media(_m1.group(1))
            _d = _json(_origin + '/web/video_ajax.php?' + _ue(
                {'live_id': _live, 'live_type': '107', 'aid': '972'}))
            if int(_d.get('ret') or 0) != 1 or int(_d.get('flag') or 0) != 1:
                return ('', {})
            _url = _media(_d.get('content'))
        elif _kind in ('cloud', 'aba'):
            _tenant = _c.get('tenant') if _kind == 'cloud' else 'YzMyMDA='
            _node = _c.get('nodeId') if _kind == 'cloud' else '1504641996442759169'
            _hd = {'tenant': _tenant, 'Content-Type': 'application/json'}
            _api = 'https://cms.sctvcloud.com:37443/api/'
            _d = _json(_api + 'layout/client/nodeClient/node', _hd,
                       _j.dumps({'nodeId': _node}).encode())
            _url = None
            if _d.get('code') == 0:
                for _comp in (_d.get('data') or []):
                    if _comp.get('componentCode') != 'component_tv_radio_live':
                        continue
                    for _grp in ((_comp.get('propValue') or {}).get('children') or []):
                        for _r2 in (_grp.get('dataList') or []):
                            if str(_r2.get('jumpId')) == str(_c['contentId']) and _r2.get('jumpContentType') == 36 and _r2.get('liveStream'):
                                _url = _media(_r2['liveStream'])
            if not _url:
                return ('', {})
            if _kind == 'aba' or _c.get('signed'):
                _cloudcfg = _json(_api + 'content/client/unifiedConfiguration/getUnifiedConfiguration', _hd)
                _url = _sign(_url, _cloudcfg)
        else:
            return ('', {})
        # 主清单调度到节点子清单的台：现取主清单换子清单，签名台给子清单补签
        if _row[0] == 'mytv1' or _kind == 'aba' or _c.get('dispatch'):
            _txt = _get(_url, _mh)
            if not _txt.lstrip().startswith('#EXTM3U'):
                return ('', {})
            _lines = [x.strip() for x in _txt.splitlines()]
            _idx = next((i for i, x in enumerate(_lines) if x.startswith('#EXT-X-STREAM-INF:')), -1)
            _nxt = next((x for x in _lines[_idx + 1:] if x and not x.startswith('#')), '') if _idx >= 0 else ''
            if _nxt:
                _var = _uj(_url, _nxt)
                _vp = _up(_var)
                _dir = _exp.path[:_exp.path.rfind('/') + 1]
                _ok = (_vp.hostname == _exp.hostname and _vp.path.startswith(_dir)) or (
                    (_re.match(r'^[a-z0-9-]+\.100ycdn\.com$', _vp.hostname or '')
                     or _re.match(r'^\d+\.\d+\.\d+\.\d+$', _vp.hostname or ''))
                    and _vp.path.startswith('/' + _exp.hostname + _dir))
                if not _ok:
                    return ('', {})
                _url = _var
                if _cloudcfg and _vp.hostname == _exp.hostname and _vp.path.endswith('.m3u8'):
                    _url = _sign(_url, _cloudcfg)
        return (_url, dict(_mh))
    except Exception:
        return ('', {})


CHANNELS = [('四川', '成都新闻综合', 'chengdu:cdtv1'), ('四川', '成都经济资讯', 'chengdu:cdtv2'), ('四川', '成都都市生活', 'chengdu:cdtv3'), ('四川', '成都影视文艺', 'chengdu:cdtv4'), ('四川', '成都公共', 'chengdu:cdtv5'), ('四川', '成都少儿', 'chengdu:cdtv6'), ('四川', '成都蓉城先锋', 'chengdu:cdrcxf'), ('四川', '简阳新闻综合', 'chengdu:jy'), ('四川', '彭州电视台', 'chengdu:pz'), ('四川', '青白江电视台', 'chengdu:qbj'), ('四川', '蒲江电视台', 'chengdu:pj'), ('四川', '大邑综合', 'chengdu:dy'), ('四川', '金堂电视台', 'chengdu:jt'), ('四川', '邛崃综合', 'chengdu:ql'), ('四川', '郫都新闻综合', 'chengdu:pd'), ('四川', '双流综合', 'chengdu:sl'), ('四川', '温江电视台', 'chengdu:wj'), ('四川', '新都电视台', 'chengdu:xd'), ('四川', '成华有线电视', 'chengdu:ch'), ('四川', '武侯电视台', 'chengdu:wh'), ('四川', '金牛电视台', 'chengdu:jn'), ('四川', '青羊电视台', 'chengdu:qy'), ('四川', '锦江电视', 'chengdu:jj'), ('四川', '成都高新电视台', 'chengdu:gx'), ('四川', '绵阳新闻综合', 'sichuancities:mytv1'), ('四川', '泸州新闻综合', 'sichuancities:lztv1'), ('四川', '泸州科教生活', 'sichuancities:lztv3'), ('四川', '遂宁综合', 'sichuancities:sntv1'), ('四川', '内江综合', 'sichuancities:njtv1'), ('四川', '达州新闻综合', 'sichuancities:dztv1'), ('四川', '达州文化生活', 'sichuancities:dztv2'), ('四川', '达州通川', 'sichuancities:tctv'), ('四川', '巴中综合', 'sichuancities:bztv1'), ('四川', '巴中文旅生活', 'sichuancities:bztv2'), ('四川', '甘孜综合', 'sichuancities:gztv1'), ('四川', '阿坝新闻综合', 'sichuancities:abtv1'), ('四川', '阿坝藏语综合', 'sichuancities:abtv2'), ('四川', '广元新闻综合', 'sichuancities:gytv1'), ('四川', '宜宾新闻综合', 'sichuancities:ybtv1'), ('四川', '宜宾科教文旅', 'sichuancities:ybtv2'), ('四川', '凉山新闻综合', 'sichuancities:lstv1'), ('四川', '凉山彝语综合', 'sichuancities:lstv2'), ('四川', '雅安新闻综合', 'sichuancities:yatv1'), ('四川', '乐山新闻综合', 'sichuancities:lshantv1'), ('四川', '眉山综合', 'sichuancities:mstv1'), ('四川', '资阳新闻综合', 'sichuancities:zytv1'), ('四川', '德阳新闻综合', 'sichuancities:dytv1'), ('四川', '攀枝花新闻综合', 'sichuancities:pzhtv1'), ('四川', '南充综合', 'sichuancities:nctv1')]
_DISPATCH = {'sichuan': _sichuanresolve, 'chengdu': _chengduresolve, 'sichuancities': _sichuancitiesresolve}

def channels(): return list(CHANNELS)
def resolve_sid(sid):
    pref, _, local = sid.partition(':')
    fn = _DISPATCH.get(pref)
    if not fn: return ('', {})
    try:
        r = fn(local)
    except Exception:
        return ('', {})
    if isinstance(r, (list, tuple)):
        return (r[0] if r else '', r[1] if len(r) > 1 else {})
    return (r or '', {})
def resolve(name):
    for grp, nm, sid in CHANNELS:
        if nm == name or nm.replace(' -15','') == name:
            return resolve_sid(sid)[0]
    return ''
