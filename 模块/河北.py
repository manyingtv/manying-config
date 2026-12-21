# -*- coding: utf-8 -*-
"""河北模块：93外层河北省级6台现签拆入。接口 resolve_sid/resolve/channels。"""
import hashlib, json, threading, time, urllib.parse, urllib.request
class _Req:
    Request=urllib.request.Request
    urlopen=staticmethod(urllib.request.urlopen)
_ywz_req=_Req(); _ywz_json=json; _ywz_threading=threading
_YWZ_HB_LIST = ('https://api.cmc.hebrts.cn/cmsback/api/com/article/'
                'getArticleList?catalogId=32557&siteId=1')

_YWZ_HB_NAMES = {'河北卫视': '河北卫视', '经济生活': '河北经济生活',
                 '河北都市': '河北都市', '文旅体育': '河北文旅体育',
                 '少儿科教': '河北少儿科教', '三农频道': '河北三农'}

_YWZ_HB_ORDER = ['河北卫视', '河北经济生活', '河北都市', '河北文旅体育',
                 '河北少儿科教', '河北三农']

_ywz_hb_cache = [0, {}]

_ywz_hb_lock = _ywz_threading.Lock()

def _ywz_hb_rows():
    now = time.time()
    if _ywz_hb_cache[1] and now - _ywz_hb_cache[0] < 14400:
        return _ywz_hb_cache[1]
    with _ywz_hb_lock:
        now = time.time()
        if _ywz_hb_cache[1] and now - _ywz_hb_cache[0] < 14400:
            return _ywz_hb_cache[1]
        req = _ywz_req.Request(_YWZ_HB_LIST, data=b'', headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/124.0.0.0 Safari/537.36',
            'Referer': 'https://www.hebrts.cn/19/19js/st/xdszb/index.shtml',
            'Origin': 'https://www.hebrts.cn',
            'Accept': 'application/json',
            'Accept-Encoding': 'identity'})
        with _ywz_req.urlopen(req, timeout=10) as resp:
            payload = _ywz_json.loads(resp.read().decode('utf-8', 'replace'))
        rows = {}
        for item in (payload.get('returnData') or {}).get('news') or []:
            name = _YWZ_HB_NAMES.get(str(item.get('title', '')).strip())
            if not name:
                continue
            movie = {}
            for key in ('appCustomParams', 'appCustomParams1'):
                movie = (item.get(key) or {}).get('movie') or {}
                if movie:
                    break
            uri = str(movie.get('liveUri', '')).strip()
            live_key = str(movie.get('liveKey', '')).strip()
            if uri and live_key:
                rows[name] = (uri, live_key)
        if rows:
            _ywz_hb_cache[0] = now
            _ywz_hb_cache[1] = rows
        return rows or _ywz_hb_cache[1]

def _ywz_hb_url(name):
    uri, live_key = _ywz_hb_rows()[name]
    t = int(time.time()) + 7200  # 票2小时
    k = hashlib.md5((uri + live_key + str(t)).encode()).hexdigest()
    return 'https://tv.pull.hebtv.com%s?t=%d&k=%s' % (uri, t, k)


CHANNELS = [['卫视频道', '河北卫视 -15', 'hb:河北卫视'], ['河北', '河北经济生活', 'hb:河北经济生活'], ['河北', '河北都市', 'hb:河北都市'], ['河北', '河北文旅体育', 'hb:河北文旅体育'], ['河北', '河北少儿科教', 'hb:河北少儿科教'], ['河北', '河北三农', 'hb:河北三农']]

def channels(): return list(CHANNELS)
def resolve_sid(sid):
    try: return (_ywz_hb_url(sid.split(':',1)[1]), {})
    except Exception: return ('', {})
def resolve(name):
    try: return _ywz_hb_url(name)
    except Exception: return ''
