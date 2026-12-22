# -*- coding: utf-8 -*-
"""浙江模块：浙江卫视点台现签，浙江地方台官方现取。
浙江卫视每次resolve重新现签不进缓存，清单中转固定地址由调度做、
分片直连官方。嘉兴/东阳/衢江/江山等趣看台：官方允许在线播放时，
crypto加密清单在本模块内解密后经本机清单口交付调度，分片仍直连
官方；官方playCopyright不允许在线播放的台不绕、不硬改。
接口 resolve(台名)、resolve_sid(sid)、manifest_sid(sid)、channels()。"""
import base64, gzip, hashlib, http.client, http.server, json, re
import threading, time, urllib.parse, urllib.request
_cztvCHANNELS = [('cztv-101', '浙江卫视', '浙江地方', '101'), ('cztv-102', '钱江都市', '浙江地方', '102'), ('cztv-103', '浙江经济生活', '浙江地方', '103'), ('cztv-104', '浙江教科影视', '浙江地方', '104'), ('cztv-106', '浙江民生休闲', '浙江地方', '106'), ('cztv-107', '浙江新闻', '浙江地方', '107'), ('cztv-108', '浙江少儿', '浙江地方', '108'), ('cztv-110', '浙江国际', '浙江地方', '110'), ('cztv-112', '之江纪录', '浙江地方', '112')]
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

# ---- 浙江地方/省级台（54底子拆入） ----
_zj_NINGBO_PAGE = 'https://www.ncmc.nbtv.cn/gbds/folder8458/NBTV%d/index.shtml'

_zj_NINGBO_PLAYER_HOST = 'web.ncmc.nbtv.cn'

_zj_NINGBO_SIGN_URL = 'https://em.chinamcloud.com/player/encryptUrl'

_zj_NINGBO_MEDIA_HOST = 'liveplay8.nbtv.cn'

_zj_HANGZHOU_API = 'https://mapi.hoolo.tv/api/v1/channel_detail.php'

_zj_HANGZHOU_REFERER = 'https://tv.hoolo.tv/'

_zj_QKAN_PLAY_API = 'https://www.qukanvideo.com/h5/channel/view/item/AntiTheft/playUrl'

_zj_QKAN_DETAIL_API = 'https://www.qukanvideo.com/h5/w/detail'

# 官方播放器playlistEncryption的key（detail的componentSnapshotId，
# 嘉兴台detail不下发mainVideo时用同一官方key；有下发时以现取为准）
_zj_QKAN_CRYPTO_KEY = b'QukanAut@DianShi'

_zj_SHAOXING_API = 'https://app.shaoxing.com.cn/video/player/'

_zj_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

_zj_TIMEOUT = 5

_zj_CHANNELS = [
    ('nb1', '宁波新闻综合', '宁波', 1),
    ('nb2', '宁波经济生活', '宁波', 2),
    ('nb3', '宁波都市文体', '宁波', 3),
    ('nb4', '宁波影视剧', '宁波', 4),
    ('tz1', '天台和合频道', '台州', '1783497905770300'),
    ('hz1', '杭州综合', '杭州', (16, 'hztv1')),
    ('hz2', '西湖明珠', '杭州', (17, 'hztv2')),
    ('hz3', '杭州生活', '杭州', (18, 'hztv3')),
    ('hz4', '杭州影视', '杭州', (21, 'hztv4')),
    ('hz5', '杭州青少体育', '杭州', (20, 'hztv5')),
    ('jx1', '嘉兴新闻综合', '嘉兴', '1675942165226154'),
    ('jx2', '嘉兴文化影视', '嘉兴', '1675149625220101'),
    ('jx3', '嘉兴公共频道', '嘉兴', '1675149601192103'),
    ('sx1', '绍兴新闻综合', '绍兴', ('78', '新闻综合')),
    ('sx2', '绍兴公共', '绍兴', ('75', '公共频道')),
    ('sx3', '绍兴文化影视', '绍兴', ('74', '文化影视')),
    ('zj1', '东阳新闻综合', '浙江地方', ('1681113308206040', '综合频道')),
    ('zj2', '衢江综合', '浙江地方', ('1700720505174325', '衢江电视台')),
    ('zj3', '江山电视一套', '浙江地方', ('1623117710666335', '江山电视一套')),
]

def _zj_get(url, headers=None):
    h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=_zj_TIMEOUT) as r:
        try:
            return r.read(1024 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')

def _zj_post(url, data, headers=None, json_body=False):
    h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity'}
    if headers:
        h.update(headers)
    if json_body:
        body = json.dumps(data).encode('utf-8')
        h['Content-Type'] = 'application/json;charset=utf-8'
    else:
        body = urllib.parse.urlencode(data).encode('utf-8')
        h['Content-Type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
    req = urllib.request.Request(url, data=body, headers=h)
    with urllib.request.urlopen(req, timeout=_zj_TIMEOUT) as r:
        try:
            return r.read(512 * 1024).decode('utf-8', 'ignore')
        except http.client.IncompleteRead as e:
            return e.partial.decode('utf-8', 'ignore')

_zj_nb_cache = {}
def _zj_ningbo(number):
    # 8版：宁波五跳现签太慢（电视2004超时）。静态材料（频道id/脚本/
    # profile/媒体地址/加密配置）缓存30分钟，签名结果缓存60秒，
    # 点台只剩签名一跳或零跳。
    now = time.time()
    hit = _zj_nb_cache.get(number)
    if hit and hit.get('url') and now - hit.get('url_at', 0) < 60:
        return hit['url']
    if hit and now - hit.get('at', 0) < 1800:
        stream, config, index, page = (hit['stream'], hit['config'],
                                       hit['index'], hit['page'])
    else:
        stream, config, index, page = _zj_ningbo_material(number)
        if not stream:
            return ''
        _zj_nb_cache[number] = {'stream': stream, 'config': config,
                                'index': index, 'page': page, 'at': now}
    text = _zj_post(_zj_NINGBO_SIGN_URL,
                 {'url': stream, 'playType': 'live', 'type': 'cdn',
                  'cdnEncrypt': config['cdnConfigEncrypt'], 'cdnIndex': index},
                 headers={'Referer': page, 'Origin': 'https://www.ncmc.nbtv.cn'},
                 json_body=True)
    payload = json.loads(text)
    if payload.get('code') != '0000' or not payload.get('url'):
        _zj_nb_cache.pop(number, None)
        return ''
    _zj_nb_cache[number].update(url=payload['url'], url_at=now)
    return payload['url']

def _zj_ningbo_material(number):
    page = _zj_NINGBO_PAGE % number
    html = _zj_get(page)
    m = re.search(r'createLivePlayer\(\s*["\']([0-9a-f]{32})["\']', html)
    s = re.search(r'https://web\.ncmc\.nbtv\.cn/vms/site/nbtv/media/playerJson/liveChannel/[0-9a-f]{32}\.js', html)
    if not m or not s:
        return '', {}, -1, page
    channel_id = m.group(1)
    script = _zj_get(s.group(0))
    p = re.search(r'player_playerParamProfile\s*:\s*["\']([^"\']+)["\']', script)
    if not p:
        return '', {}, -1, page
    profile = json.loads(_zj_get(p.group(1)))
    jsonp = _zj_get('https://%s/vms/site/nbtv/liveChannel/PC/%s.jsonp' % (_zj_NINGBO_PLAYER_HOST, channel_id))
    prefix = 'callback_%s(' % channel_id
    jsonp = jsonp.strip().rstrip(';')
    if not jsonp.startswith(prefix):
        return '', {}, -1, page
    data = json.loads(jsonp[len(prefix):-1])
    media = json.loads(data['C_Address'][len('mr://j:'):])
    stream = ''
    for item in media.get('playerUrl') or []:
        if isinstance(item.get('url'), str) and '.m3u8' in item['url']:
            stream = item['url']
            break
    if not stream or _zj_NINGBO_MEDIA_HOST not in stream:
        return '', {}, -1, page
    config = profile.get('paramsConfig') or {}
    origin = 'https://' + _zj_NINGBO_MEDIA_HOST
    index = -1
    for i, item in enumerate(config.get('cdnConfig') or []):
        if item.get('H5PublishHost') == origin:
            index = i
            break
    if index < 0 or not config.get('cdnConfigEncrypt'):
        return '', {}, -1, page
    return stream, config, index, page

def _zj_hangzhou(param):
    cid, code = param
    text = _zj_get('%s?channel_id=%d&_=%d' % (_zj_HANGZHOU_API, cid, int(time.time() * 1000)),
                headers={'Referer': _zj_HANGZHOU_REFERER, 'Accept': 'application/json'})
    payload = json.loads(text)
    row = None
    for item in payload if isinstance(payload, list) else []:
        if int(item.get('id') or 0) == cid:
            row = item
            break
    if not row or str(row.get('is_stopped')) == '1':
        return ''
    for stream in row.get('channel_stream') or []:
        if stream.get('stream_name') == 'hd' and stream.get('m3u8'):
            url = stream['m3u8']
            if '/%s/hd/live.m3u8' % code in url:
                return url.replace('http://', 'https://', 1)
    return ''

_zj_RCON = (1, 2, 4, 8, 16, 32, 64, 128, 27, 54)
_zj_SBOX = (99,124,119,123,242,107,111,197,48,1,103,43,254,215,171,118,202,130,201,125,250,89,71,240,173,212,162,175,156,164,114,192,183,253,147,38,54,63,247,204,52,165,229,241,113,216,49,21,4,199,35,195,24,150,5,154,7,18,128,226,235,39,178,117,9,131,44,26,27,110,90,160,82,59,214,179,41,227,47,132,83,209,0,237,32,252,177,91,106,203,190,57,74,76,88,207,208,239,170,251,67,77,51,133,69,249,2,127,80,60,159,168,81,163,64,143,146,157,56,245,188,182,218,33,16,255,243,210,205,12,19,236,95,151,68,23,196,167,126,61,100,93,25,115,96,129,79,220,34,42,144,136,70,238,184,20,222,94,11,219,224,50,58,10,73,6,36,92,194,211,172,98,145,149,228,121,231,200,55,109,141,213,78,169,108,86,244,234,101,122,174,8,186,120,37,46,28,166,180,198,232,221,116,31,75,189,139,138,112,62,181,102,72,3,246,14,97,53,87,185,134,193,29,158,225,248,152,17,105,217,142,148,155,30,135,233,206,85,40,223,140,161,137,13,191,230,66,104,65,153,45,15,176,84,187,22)
_zj_INV_SBOX = tuple(sorted(range(256), key=lambda i: _zj_SBOX[i]))

def _zj_gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1b if a & 0x80 else 0)) & 0xff
        b >>= 1
    return r

def _zj_aes128_ecb_decrypt(data, key):
    # 纯标准库AES-128-ECB解密（趣看crypto清单，PKCS7填充）
    if len(key) != 16 or not data or len(data) % 16:
        raise ValueError('bad aes input')
    w = list(key)
    for i in range(4, 44):
        t = w[(i - 1) * 4:i * 4]
        if i % 4 == 0:
            t = [_zj_SBOX[t[1]] ^ _zj_RCON[i // 4 - 1],
                 _zj_SBOX[t[2]], _zj_SBOX[t[3]], _zj_SBOX[t[0]]]
        for j in range(4):
            w.append(w[(i - 4) * 4 + j] ^ t[j])
    out = bytearray()
    for off in range(0, len(data), 16):
        block = list(data[off:off + 16])
        s = [block[i] ^ w[160 + i] for i in range(16)]
        for rnd in range(9, 0, -1):
            s = [_zj_INV_SBOX[x] for x in s]
            s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
            s = [s[i] ^ w[rnd * 16 + i] for i in range(16)]
            t = [0] * 16
            for c in range(4):
                a = s[c * 4:c * 4 + 4]
                t[c * 4 + 0] = (_zj_gmul(a[0], 14) ^ _zj_gmul(a[1], 11)
                                ^ _zj_gmul(a[2], 13) ^ _zj_gmul(a[3], 9))
                t[c * 4 + 1] = (_zj_gmul(a[0], 9) ^ _zj_gmul(a[1], 14)
                                ^ _zj_gmul(a[2], 11) ^ _zj_gmul(a[3], 13))
                t[c * 4 + 2] = (_zj_gmul(a[0], 13) ^ _zj_gmul(a[1], 9)
                                ^ _zj_gmul(a[2], 14) ^ _zj_gmul(a[3], 11))
                t[c * 4 + 3] = (_zj_gmul(a[0], 11) ^ _zj_gmul(a[1], 13)
                                ^ _zj_gmul(a[2], 9) ^ _zj_gmul(a[3], 14))
            s = t
        s = [_zj_INV_SBOX[x] for x in s]
        s = [s[(i % 4) + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
        s = [s[i] ^ w[i] for i in range(16)]
        out.extend(s)
    pad = out[-1]
    if pad < 1 or pad > 16 or out[-pad:] != bytes([pad]) * pad:
        raise ValueError('bad pad')
    return bytes(out[:-pad])

def _zj_qukan_row(cid):
    for row in _zj_CHANNELS:
        if row[0] != cid:
            continue
        if row[2] == '浙江地方':
            return row[3][0], row[3][1]
        if row[2] in ('嘉兴', '台州'):
            return row[3], None
    return None, None

def _zj_qukan_info(live_id, check_name=None):
    # 照官方H5核对：playCopyright是数字且不在(-1,1)时官方自己把
    # playUrl置空、显示“当前节目不支持在线播放”，这种台不绕。
    # playState官方取址逻辑不作门槛（嘉兴公共/东阳playState=2但
    # playCopyright允许，旧代码卡playState!=0是误杀）。
    key = _zj_QKAN_CRYPTO_KEY
    if check_name:
        ok = False
        for _ in range(3):
            try:
                text = _zj_get('%s?activityId=%s'
                               % (_zj_QKAN_DETAIL_API, live_id))
                payload = json.loads(text)
                value = payload.get('value') or {}
                row = value.get('windowDetail') or {}
                if (payload.get('code') == 0
                        and str(row.get('sourceId')) == live_id
                        and row.get('name') == check_name
                        and row.get('programLive') == 1
                        and row.get('publish') == 1):
                    main = value.get('mainVideo') or {}
                    snap = str(main.get('componentSnapshotId') or '')
                    if main.get('cryptoEnabled') is True and len(snap) == 16:
                        key = snap.encode('utf-8')
                    ok = True
                    break
            except Exception:
                continue
        if not ok:
            return None
    sign = hashlib.md5((live_id + 'NoFeelings').encode('utf-8')).hexdigest()
    for _ in range(3):
        try:
            text = _zj_post(_zj_QKAN_PLAY_API,
                         {'source': 'web', 'liveId': live_id, 'sign': sign},
                         headers={'Referer': 'https://www.qukanvideo.com/cloud/h5/' + live_id,
                                  'Origin': 'https://www.qukanvideo.com'})
            payload = json.loads(text)
            value = payload.get('value') or {}
            url = str(value.get('url') or '')
            copyright_ = value.get('playCopyright')
            if payload.get('code') != 0 or not url:
                continue
            if (isinstance(copyright_, (int, float))
                    and not isinstance(copyright_, bool)
                    and copyright_ not in (-1, 1)):
                return None
            if url.startswith('http://') and '.quklive.com/' in url:
                url = 'https://' + url[len('http://'):]
            # hls别名入口换成实际媒体主机，相对分片才对得上（明文台）
            m = re.match(r'https://hls\.quklive\.com/live/(play-[a-z0-9-]+\.quklive\.com)/(\d+)\.m3u8(\?.*)?$', url)
            if m and m.group(2) == live_id:
                url = 'https://%s/live/%s.m3u8%s' % (m.group(1), live_id, m.group(3) or '')
            return {'url': url, 'key': key, 'copyright': copyright_}
        except Exception:
            continue
    return None

_zj_qk_state = {}
_zj_qk_locks = {}
_zj_qk_guard = threading.Lock()

def _zj_qk_lock(cid):
    with _zj_qk_guard:
        if cid not in _zj_qk_locks:
            _zj_qk_locks[cid] = threading.Lock()
        return _zj_qk_locks[cid]

def _zj_qk_fetch_manifest(url, key):
    # crypto清单是base64的AES-128-ECB加密体；连接中途断会拿到
    # 截断的base64，必须重试到解出#EXTM3U才算数，不交半成品。
    last = None
    for _ in range(3):
        try:
            h = {'User-Agent': _zj_UA, 'Accept-Encoding': 'identity',
                 'Referer': 'https://www.qukanvideo.com/'}
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=_zj_TIMEOUT) as r:
                try:
                    body = r.read(1024 * 1024)
                except http.client.IncompleteRead as e:
                    body = e.partial
            if body.lstrip().startswith(b'#EXTM3U'):
                text = body.decode('utf-8', 'replace')
                base = url
            else:
                raw = base64.b64decode(body.strip(), validate=True)
                text = _zj_aes128_ecb_decrypt(raw, key).decode('utf-8')
                m = re.match(r'https://hls\.quklive\.com/live/crypto/(play-[a-z0-9-]+\.quklive\.com)/\d+\.m3u8', url)
                base = ('https://%s/live/' % m.group(1)) if m else url
            if '#EXTM3U' not in text[:2048]:
                raise ValueError('manifest not hls')
            out = []
            for raw_line in text.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith('#'):
                    out.append(re.sub(
                        r'URI=(["\'])([^"\']+)\1',
                        lambda mm: 'URI="%s"' % urllib.parse.urljoin(base, mm.group(2)),
                        line))
                else:
                    out.append(urllib.parse.urljoin(base, line))
            if not any(not x.startswith('#') for x in out):
                raise ValueError('manifest no segment')
            return '\n'.join(out) + '\n'
        except Exception as e:
            last = e
    raise last or ValueError('manifest empty')

def _zj_qukan_manifest(cid, info=None):
    live_id, check_name = _zj_qukan_row(cid)
    if not live_id:
        raise ValueError('unknown qukan cid')
    with _zj_qk_lock(cid):
        st = _zj_qk_state.setdefault(cid, {})
        now = time.time()
        if st.get('manifest') and now - st.get('at', 0) < 3 and not info:
            return st['manifest']
        if info:
            st.update(url=info['url'], key=info['key'])
        last = None
        for force in (False, True):
            try:
                if force or not st.get('url'):
                    fresh = _zj_qukan_info(live_id, check_name)
                    if not fresh:
                        st.clear()
                        raise ValueError('official not playable')
                    st.update(url=fresh['url'], key=fresh['key'])
                text = _zj_qk_fetch_manifest(st['url'], st.get('key') or _zj_QKAN_CRYPTO_KEY)
                st.update(manifest=text, at=time.time())
                return text
            except Exception as e:
                last = e
                st.pop('manifest', None)
                if force:
                    break
        raise last or ValueError('manifest empty')

class _ZjQukanHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        m = re.match(r'^/zjqukan/([a-z0-9]+)\.m3u8$', urllib.parse.urlparse(self.path).path)
        cid = m.group(1) if m else ''
        live_id, _check = _zj_qukan_row(cid)
        if not live_id:
            body = b'not found'
            self.send_response(404)
        else:
            try:
                body = _zj_qukan_manifest(cid).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/vnd.apple.mpegurl')
            except Exception:
                body = b'zj qukan manifest failed'
                self.send_response(502)
                self.send_header('Content-Type', 'text/plain')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    do_HEAD = do_GET

_zj_qk_port = [0]
_zj_qk_start_lock = threading.Lock()

def _zj_qukan_start():
    # 只起浙江趣看自己的清单口，不碰公共中转/央视投屏/直签端口：
    # 18977调度、18978-18988公共中转、18990+广电云、18970-18976直签。
    with _zj_qk_start_lock:
        if _zj_qk_port[0]:
            return _zj_qk_port[0]
        for port in (18989, 18969, 18968, 18967, 18966, 0):
            try:
                srv = http.server.ThreadingHTTPServer(
                    ('127.0.0.1', port), _ZjQukanHandler)
            except OSError:
                continue
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _zj_qk_port[0] = srv.server_address[1]
            return _zj_qk_port[0]
        return 0

def _zj_qukan(live_id, check_name=None, cid=None):
    info = _zj_qukan_info(live_id, check_name)
    if not info:
        return ''
    url = info['url']
    if '/crypto/' not in url:
        return url
    if not cid:
        for row in _zj_CHANNELS:
            row_live, _row_check = _zj_qukan_row(row[0])
            if row_live == live_id:
                cid = row[0]
                break
    if not cid:
        return ''
    try:
        # 先在本模块解出真清单才交付，解不出回空不把加密清单甩给播放器
        _zj_qukan_manifest(cid, info=info)
    except Exception:
        return ''
    port = _zj_qukan_start()
    if not port:
        return ''
    return 'http://127.0.0.1:%d/zjqukan/%s.m3u8' % (port, cid)

def _zj_shaoxing(param):
    cid, raw_name = param
    rows = []
    try:
        detail = json.loads(_zj_get('%sstream?stream_id=%s&site_id=10001' % (_zj_SHAOXING_API, cid)))
        if isinstance(detail, dict) and detail.get('id') is not None:
            rows.append(detail)
    except Exception:
        pass
    try:
        payload = json.loads(_zj_get(_zj_SHAOXING_API + 'streamlist?site_id=10001&live_type=1'))
        for item in payload.get('data') or []:
            rows.append(item)
    except Exception:
        pass
    for row in rows:
        name = re.sub(r'\s+', '', str(row.get('name') or '')).replace('频道', '')
        raw = raw_name.replace('频道', '')
        if str(row.get('live_type')) != '1':
            continue
        if str(row.get('id')) != cid and name != raw:
            continue
        urls = []
        if int(row.get('play_control') or 0) != 0:
            try:
                control = json.loads(_zj_get(
                    '%sgetcontrol?stream_id=%s&site_id=10001' % (_zj_SHAOXING_API, row.get('id'))))
                if control.get('state') is True and control.get('data'):
                    urls = [control['data']]
            except Exception:
                pass
        if not urls:
            for key in ('play_url_hd', 'play_url', 'play_url_sd'):
                v = row.get(key)
                if isinstance(v, str) and v.strip() and v not in urls:
                    urls.append(v)
        for url in urls:
            try:
                text = _zj_get(url, headers={'Accept': 'application/vnd.apple.mpegurl'})
                if text.lstrip().startswith('#EXTM3U'):
                    return url
            except Exception:
                continue
    return ''

def _zj_resolve(cid):
    for row in _zj_CHANNELS:
        if row[0] != cid:
            continue
        city, param = row[2], row[3]
        try:
            if city == '宁波':
                return _zj_ningbo(param), {}
            if city == '杭州':
                return _zj_hangzhou(param), {'Referer': _zj_HANGZHOU_REFERER}
            if city == '绍兴':
                return _zj_shaoxing(param), {}
            if city == '浙江地方':
                return _zj_qukan(param[0], param[1], cid), {'Referer': 'https://www.qukanvideo.com/'}
            return _zj_qukan(param, None, cid), {'Referer': 'https://www.qukanvideo.com/'}
        except Exception:
            return '', {}
    return '', {}


def manifest_sid(sid):
    # 趣看crypto台清单在本模块解密后交付；其余台回空走原resolve。
    pref, _, local = (sid or '').partition(':')
    live_id, _check = _zj_qukan_row(local) if pref == 'zj' else (None, None)
    if not live_id:
        return ('', '', {})
    text = _zj_qukan_manifest(local)
    return (text, 'https://www.qukanvideo.com/',
            {'Referer': 'https://www.qukanvideo.com/'})

CHANNELS_ALL = [['卫视频道', '浙江卫视', 'cztv:cztv-101'], ['浙江', '宁波新闻综合', 'zj:nb1'], ['浙江', '宁波经济生活', 'zj:nb2'], ['浙江', '宁波都市文体', 'zj:nb3'], ['浙江', '宁波影视剧', 'zj:nb4'], ['浙江', '天台和合频道', 'zj:tz1'], ['浙江', '杭州综合', 'zj:hz1'], ['浙江', '西湖明珠', 'zj:hz2'], ['浙江', '杭州生活', 'zj:hz3'], ['浙江', '杭州影视', 'zj:hz4'], ['浙江', '杭州青少体育', 'zj:hz5'], ['浙江', '嘉兴新闻综合', 'zj:jx1'], ['浙江', '嘉兴文化影视', 'zj:jx2'], ['浙江', '嘉兴公共频道', 'zj:jx3'], ['浙江', '绍兴新闻综合', 'zj:sx1'], ['浙江', '绍兴公共', 'zj:sx2'], ['浙江', '绍兴文化影视', 'zj:sx3'], ['浙江', '东阳新闻综合', 'zj:zj1'], ['浙江', '衢江综合', 'zj:zj2'], ['浙江', '江山电视一套', 'zj:zj3'], ['浙江', '钱江都市', 'cztv:cztv-102'], ['浙江', '浙江经济生活', 'cztv:cztv-103'], ['浙江', '浙江教科影视', 'cztv:cztv-104'], ['浙江', '浙江民生休闲', 'cztv:cztv-106'], ['浙江', '浙江新闻', 'cztv:cztv-107'], ['浙江', '浙江少儿', 'cztv:cztv-108'], ['浙江', '浙江国际', 'cztv:cztv-110'], ['浙江', '之江纪录', 'cztv:cztv-112']]

def channels_all(): return list(CHANNELS_ALL)
def resolve_sid(sid):
    pref, _, local = sid.partition(':')
    if sid == 'cztv:cztv-101':
        return (resolve('浙江卫视'), HEADERS)
    try:
        r = _zj_resolve(local) if pref == 'zj' else _cztvresolve(local)
    except Exception:
        return ('', {})
    if isinstance(r, (list, tuple)):
        return (r[0] if r else '', r[1] if len(r) > 1 else {})
    return (r or '', {})
