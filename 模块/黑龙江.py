# -*- coding: utf-8 -*-
"""黑龙江模块：从豆瓣93央卫浙54底子按省拆出，含本省台现签逻辑。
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

_heilongjiangCHANNELS = [
    ('hljws_own', '黑龙江卫视', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljws_own.m3u8'),
    ('dushi_hd', '黑龙江都市', '黑龙江', 'https://idclive.hljtv.com:4430/live/dushi_hd.m3u8'),
    ('hljxw_hd', '黑龙江新闻法治', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljxw_hd.m3u8'),
    ('hljwy_hd', '黑龙江文体', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljwy_hd.m3u8'),
    ('hljse_hd', '黑龙江少儿', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljse_hd.m3u8'),
    ('hljys_hd', '黑龙江影视', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljys_hd.m3u8'),
    ('hljgg_hd', '黑龙江农业科教', '黑龙江', 'https://idclive.hljtv.com:4430/live/hljgg_hd.m3u8'),
]

def _heilongjiangresolve(local_id):
    for row in _heilongjiangCHANNELS:
        if row[0] == local_id:
            return (row[3], {})
    return ('', {})


CHANNELS = [('卫视频道', '黑龙江卫视', 'heilongjiang:hljws_own'), ('黑龙江', '黑龙江都市', 'heilongjiang:dushi_hd'), ('黑龙江', '黑龙江新闻法治', 'heilongjiang:hljxw_hd'), ('黑龙江', '黑龙江文体', 'heilongjiang:hljwy_hd'), ('黑龙江', '黑龙江少儿', 'heilongjiang:hljse_hd'), ('黑龙江', '黑龙江影视', 'heilongjiang:hljys_hd'), ('黑龙江', '黑龙江农业科教', 'heilongjiang:hljgg_hd')]
_DISPATCH = {'heilongjiang': _heilongjiangresolve}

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
