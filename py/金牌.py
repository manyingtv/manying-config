# -*- coding: utf-8 -*-
"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '金牌',
  lang: 'hipy',
})
================================================================================
金牌 — 纯 Python / 标准库, hipy 字典返回。

后端: https://m.vv3nwjk.com, 走 mw-movie 匿名接口, 6 个接口全在
/api/mw-movie/anonymous/ 下: get/filer/type、v1/get/filer/list、video/list、
video/detail、v2/video/episode/url、video/searchByWordPageable。
签名: t=当前毫秒时间戳, sign=SHA1(MD5(查询串)), 查询串是参数 + key + t
按顺序拼接, 空值不参与签名也不进查询串; 请求头带 t 与 sign。
播放档位实测(2026-12-11, 多部影片一致): 1080 蓝光与 720 高清均标
needLogin, 只有 480 标清免登录且 flag 为真, 所以播放列表按“免登录在前、
清晰度降序”重排, 第一档固定是 480 标清, 不把要登录的档放第一条。
首页分类是写死的静态表(2026-12-11 沙箱实测, 与后端现拉一致), homeContent
不走网络、秒回, 电视上后端慢/不通也不会空站; 分类列表仍现拉。
每步请求带超时, 失败即返回已有结果, 不无限等待。
================================================================================
"""

# ---------------------------------------------------------------------------
# 域名表 (改域名只改这里)
# ---------------------------------------------------------------------------
HOSTS = [
    'https://m.vv3nwjk.com',
]

import gzip
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 本地测试 / 壳注入方式不同时兜底
    class _BaseSpider(object):
        pass


SIGN_KEY = 'cb808529bae6b6be45ecfab29a4889bc'
UA = ('Mozilla/5.0 (Linux; Android 11; Pixel 5) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/90.0.4430.91 Mobile Safari/537.36')
_TIMEOUT = 5
_PAGE_SIZE = 30

# 首页静态分类表: 2026-12-11 沙箱实测, 与后端 get/filer/type 现拉一致。
# 电视壳 homeContent 不走网络, 分类固定不变, 没必要现拉。
STATIC_CLASSES = [
    ('1', '电影'), ('2', '电视剧'), ('3', '综艺'),
    ('4', '动漫'), ('88', '短剧'), ('7', '体育直播'),
]

SORT_VALUES = [
    {'n': '时间', 'v': '2'},
    {'n': '人气', 'v': '3'},
    {'n': '评分', 'v': '4'},
]
_FILTER_DEFS = [
    ('typeList', 'type', '类型'),
    ('plotList', 'class', '分类'),
    ('districtList', 'area', '地区'),
    ('languageList', 'lang', '语言'),
    ('yearList', 'year', '年份'),
]


def _s(v):
    return '' if v is None else str(v).strip()


def _strip_html(v):
    import re
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', _s(v))).strip()


def _qs(params):
    return '&'.join('%s=%s' % (k, v) for k, v in params.items()
                    if v is not None and v != '')


def _quality_score(label):
    lab = _s(label).lower()
    if '原画' in lab or '原盤' in lab or '原盘' in lab:
        return 10000
    if '8k' in lab or '4320' in lab:
        return 4320
    if '4k' in lab or '2160' in lab:
        return 2160
    import re
    m = re.search(r'(\d{3,4})\s*p?', lab)
    if m:
        return int(m.group(1))
    if '蓝光' in lab or '藍光' in lab or '超清' in lab:
        return 1080
    if '高清' in lab:
        return 720
    if '标清' in lab or '標清' in lab:
        return 480
    if '流畅' in lab or '流暢' in lab:
        return 360
    return 0


def _label_for(item):
    parts = [_s(item.get('name')), _s(item.get('title')), _s(item.get('resolution'))]
    parts = [p for p in parts if p]
    import re
    for p in parts:
        if re.search(r'[a-z\u4e00-\u9fa5]', p, re.I):
            return p
    for p in parts:
        if re.match(r'^\d{3,4}\s*p?$', p, re.I):
            n = int(re.match(r'(\d+)', p).group(1))
            return ('8K' if n >= 4320 else '4K' if n >= 2160 else '蓝光'
                    if n >= 1080 else '高清' if n >= 720 else '标清'
                    if n >= 480 else '流畅')
    return '标清'


class Spider(_BaseSpider):

    def __init__(self):
        self._host = HOSTS[0]
        self._classes_cache = None
        self._classes_ts = 0

    def getName(self):
        return '金牌'

    def init(self, extend=''):
        return None

    # ------------------------------------------------------------------
    # 请求
    # ------------------------------------------------------------------
    def _api(self, path, params, timeout=_TIMEOUT):
        last = None
        for _ in range(2):
            try:
                t = str(int(time.time() * 1000))
                merged = dict(params)
                merged['key'] = SIGN_KEY
                merged['t'] = t
                sign_qs = _qs(merged)
                sign = hashlib.sha1(
                    hashlib.md5(sign_qs.encode('utf-8')).hexdigest().encode('utf-8')
                ).hexdigest()
                url_qs = '&'.join(
                    '%s=%s' % (k, urllib.parse.quote(str(v), safe=''))
                    for k, v in params.items() if v is not None and v != '')
                url = self._host + path + ('?' + url_qs if url_qs else '')
                req = urllib.request.Request(url, headers={
                    'User-Agent': UA,
                    'Referer': self._host + '/',
                    't': t,
                    'sign': sign,
                    'Accept-Encoding': 'gzip, deflate',
                })
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read()
                    if resp.headers.get('Content-Encoding') == 'gzip':
                        raw = gzip.decompress(raw)
                    data = json.loads(raw.decode('utf-8', 'ignore'))
                if int(data.get('code') or 0) not in (0, 200):
                    raise RuntimeError(data.get('msg') or 'API code=%s' % data.get('code'))
                return data
            except Exception as e:  # noqa: BLE001 - 重试后才放弃
                last = e
                time.sleep(0.3)
        raise last

    def _to_vod(self, item):
        year = _s(item.get('vodPubdate') or '').split('-')[0]
        remarks = '_'.join([x for x in [_s(item.get('vodRemarks')),
                                        _s(item.get('vodDoubanScore'))] if x])
        return {
            'vod_id': _s(item.get('vodId')),
            'vod_name': _s(item.get('vodName')),
            'vod_pic': _s(item.get('vodPic')),
            'vod_remarks': remarks,
            'vod_year': year,
            'type_id': _s(item.get('typeId')),
            'type_name': _s(item.get('typeName')),
        }

    @staticmethod
    def _static_home():
        # 静态分类 + 仅排序筛选: homeContent 秒回, 绝不走网络。
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in STATIC_CLASSES]
        filters = {tid: [{'key': 'by', 'name': '排序', 'init': '2',
                          'value': SORT_VALUES}] for tid, _ in STATIC_CLASSES}
        return {'class': classes, 'filters': filters}

    def _classes(self):
        if self._classes_cache and time.time() - self._classes_ts < 300:
            return self._classes_cache
        try:
            types = self._api('/api/mw-movie/anonymous/get/filer/type', {})
        except Exception:
            # 后端不通也别空站: 用静态分类兜底。
            classes, filters = (self._static_home()['class'],
                                self._static_home()['filters'])
            self._classes_cache = (classes, filters)
            self._classes_ts = time.time()
            return self._classes_cache
        classes = []
        for item in types.get('data') or []:
            tid, name = _s(item.get('typeId')), _s(item.get('typeName'))
            if tid and name:
                classes.append({'type_id': tid, 'type_name': name})
        if not classes:
            return self._static_home()['class'], self._static_home()['filters']
        filters = {}
        try:
            list_data = self._api('/api/mw-movie/anonymous/v1/get/filer/list', {}).get('data') or {}
            for cls in classes:
                arr = []
                for src_key, key, name in _FILTER_DEFS:
                    values = [{'n': '全部', 'v': ''}]
                    for it in (list_data.get(cls['type_id']) or {}).get(src_key) or []:
                        label = _s(it.get('itemText'))
                        if label:
                            values.append({'n': label,
                                           'v': _s(it.get('itemValue')) if src_key == 'typeList' else label})
                    if len(values) > 1:
                        arr.append({'key': key, 'name': name, 'value': values})
                arr.append({'key': 'by', 'name': '排序', 'init': '2', 'value': SORT_VALUES})
                filters[cls['type_id']] = arr
        except Exception:
            pass
        self._classes_cache = (classes, filters)
        self._classes_ts = time.time()
        return self._classes_cache

    # ------------------------------------------------------------------
    # 首页 / 分类
    # ------------------------------------------------------------------
    def homeContent(self, filter):
        # 静态秒回, 不走网络: 电视壳等不到现拉分类就会丢弃本站。
        # 分类表固定, 与后端现拉一致, 无需每次现取。
        return self._static_home()

    def homeVideoContent(self):
        try:
            data = self._api('/api/mw-movie/anonymous/video/list', {
                'pageNum': '1', 'pageSize': str(_PAGE_SIZE),
                'sort': '2', 'sortBy': '1', 'type1': '1'})
            lst = [self._to_vod(x) for x in (data.get('data') or {}).get('list') or []]
            lst = [v for v in lst if v['vod_id'] and v['vod_name']]
        except Exception:
            lst = []
        return {'list': lst}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        ext = {}
        if isinstance(extend, dict):
            ext.update(extend)
        if isinstance(filter, dict):
            ext.update(filter)
        try:
            data = self._api('/api/mw-movie/anonymous/video/list', {
                'area': ext.get('area') or '', 'lang': ext.get('lang') or '',
                'pageNum': str(pg), 'pageSize': str(_PAGE_SIZE),
                'sort': ext.get('by') or '2', 'sortBy': '1',
                'type': ext.get('type') or '', 'type1': _s(tid) or '1',
                'v_class': ext.get('class') or '', 'year': ext.get('year') or ''})
            lst = [self._to_vod(x) for x in (data.get('data') or {}).get('list') or []]
            lst = [v for v in lst if v['vod_id'] and v['vod_name']]
        except Exception:
            lst = []
        return {
            'list': lst,
            'page': pg,
            'pagecount': pg + 1 if len(lst) >= _PAGE_SIZE else pg,
            'limit': _PAGE_SIZE,
            'total': (pg - 1) * _PAGE_SIZE + len(lst) + (1 if len(lst) >= _PAGE_SIZE else 0),
        }

    # ------------------------------------------------------------------
    # 详情
    # ------------------------------------------------------------------
    @staticmethod
    def _ep_no(*vals):
        import re
        for v in vals:
            if isinstance(v, (int, float)) and v > 0:
                return int(v)
            txt = _s(v)
            if not txt:
                continue
            try:
                if float(txt) > 0:
                    return int(float(txt))
            except Exception:
                pass
            m = re.match(r'^(?:第\s*)?(\d+)\s*(?:集|话|期)?(?:[\s.、:_-].*)?$', txt)
            if m:
                return int(m.group(1))
        return None

    @staticmethod
    def _ep_name(name, num):
        import re
        txt = _s(name)
        m = re.match(r'^(?:第\s*(\d+)\s*(?:集|话|期)\s*|(\d+)\s*[.、:_-]\s*)(.*)$', txt)
        seq = num if num else (int(m.group(1) or m.group(2)) if m else None)
        rest = _s(m.group(3)) if m else txt
        if seq:
            return ('第%d集 %s' % (seq, rest)) if rest else ('第%d集' % seq)
        return rest or '正片'

    def detailContent(self, ids):
        out = []
        for raw in ids:
            vid = _s(raw)
            if not vid:
                continue
            try:
                data = self._api('/api/mw-movie/anonymous/video/detail', {'id': vid}).get('data') or {}
            except Exception:
                continue
            if not data:
                continue
            vod_id = _s(data.get('vodId') or vid)
            source = _s(data.get('sourceName') or '金牌线路')
            eps = []
            for i, ep in enumerate(data.get('episodeList') or []):
                nid = _s(ep.get('nid') or ep.get('episodeId') or ep.get('id'))
                if not nid:
                    continue
                num = self._ep_no(ep.get('episodeNumber'), ep.get('name'), i + 1)
                name = self._ep_name(ep.get('name') or '第%d集' % (num or i + 1), num)
                play_id = json.dumps({'vodId': vod_id, 'nid': nid, 'episodeName': name,
                                      'sourceName': source, 'title': data.get('vodName')},
                                     ensure_ascii=False, separators=(',', ':'))
                eps.append('%s$%s' % (name, play_id))
            out.append({
                'vod_id': vod_id,
                'vod_name': _s(data.get('vodName')),
                'vod_pic': _s(data.get('vodPic')),
                'type_name': _s(data.get('vodClass') or data.get('typeName')),
                'vod_remarks': _s(data.get('vodRemarks')),
                'vod_year': _s(data.get('vodYear') or _s(data.get('vodPubdate'))[:4]),
                'vod_area': _s(data.get('vodArea')),
                'vod_lang': _s(data.get('vodLang')),
                'vod_director': _s(data.get('vodDirector')),
                'vod_actor': _s(data.get('vodActor')),
                'vod_content': _strip_html(data.get('vodContent') or data.get('content') or ''),
                'vod_play_from': source if eps else '',
                'vod_play_url': '#'.join(eps),
            })
        return {'list': out}

    # ------------------------------------------------------------------
    # 播放
    # ------------------------------------------------------------------
    def playerContent(self, flag, id, vipFlags):
        try:
            info = json.loads(id)
            vod_id, nid = _s(info.get('vodId')), _s(info.get('nid'))
        except Exception:
            m = _s(id).split('@')
            vod_id, nid = (m[0], m[1]) if len(m) == 2 else ('', '')
        if not vod_id or not nid:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {'User-Agent': UA}}
        try:
            data = self._api('/api/mw-movie/anonymous/v2/video/episode/url',
                             {'clientType': '3', 'id': vod_id, 'nid': nid}).get('data') or {}
        except Exception:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {'User-Agent': UA}}
        items = []
        for item in data.get('list') or []:
            url = _s(item.get('url') or item.get('playUrl') or item.get('m3u8'))
            if not url:
                continue
            name = _label_for(item)
            items.append({'name': name,
                          'qualityLabel': ' '.join([x for x in [_s(item.get('name')), _s(item.get('resolution')), _s(item.get('title'))] if x]),
                          'url': url, 'needLogin': item.get('needLogin') is True,
                          'resolution': int(item.get('resolution') or 0),
                          'priority': _quality_score(name)})
        if not items and data.get('url'):
            one = {'name': _label_for(data), 'qualityLabel': '', 'url': _s(data.get('url')),
                   'needLogin': data.get('needLogin') is True,
                   'resolution': int(data.get('resolution') or 0),
                   'priority': _quality_score(_label_for(data))}
            if one['url']:
                items.append(one)
        # 免登录在前, 其次清晰度降序
        items.sort(key=lambda x: (1 if x['needLogin'] else 0, -x['priority']))
        if not items:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {'User-Agent': UA}}
        return {'parse': 0, 'playUrl': '', 'url': items[0]['url'],
                'data': items[0]['url'], 'urls': items, 'header': {'User-Agent': UA}}

    # ------------------------------------------------------------------
    # 搜索
    # ------------------------------------------------------------------
    def searchContent(self, key, quick, pg='1'):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        wd = _s(key)
        if not wd:
            return {'list': [], 'page': pg, 'pagecount': pg, 'limit': _PAGE_SIZE, 'total': 0}
        try:
            data = self._api('/api/mw-movie/anonymous/video/searchByWordPageable',
                             {'keyword': wd, 'pageNum': str(pg), 'pageSize': str(_PAGE_SIZE)})
            lst = [self._to_vod(x) for x in (data.get('data') or {}).get('list') or []]
            lst = [v for v in lst if v['vod_id'] and v['vod_name']]
        except Exception:
            lst = []
        return {
            'list': lst,
            'page': pg,
            'pagecount': pg + 1 if len(lst) >= _PAGE_SIZE else pg,
            'limit': _PAGE_SIZE,
            'total': (pg - 1) * _PAGE_SIZE + len(lst) + (1 if len(lst) >= _PAGE_SIZE else 0),
        }

    def searchContentPage(self, key, quick, pg='1'):
        return self.searchContent(key, quick, pg)
