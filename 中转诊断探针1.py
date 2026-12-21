# -*- coding: utf-8 -*-
"""中转诊断探针1：本地试不挂配置。查调度18977与relay18978端口冲突/
服务没起、CCTV清单状态与取票返回、宁波现签耗时。报告一页只截一图。
进站后台测，01 CCTV relay直达、02宁波ywzplay，失败不悄悄跳别线。
"""
from __future__ import annotations
import re, sys, threading, time, types
import urllib.error, urllib.parse, urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

PORT = 18986
BASE = 'https://manyingtv.github.io/manying-config/'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
_lock = threading.Lock()
_report = ['测中…等10秒重进详情']
_state = {'cctv_url': '', 'nb_url': 'http://127.0.0.1:18977/ywzplay?sid=zj%3Anb1'}


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={'User-Agent': UA,
                                               'Accept-Encoding': 'identity'})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(262144)
            return r.status, body, time.time() - t0, ''
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096)
        except Exception:
            body = b''
        return e.code, body, time.time() - t0, body[:80].decode('utf-8', 'ignore')
    except Exception as e:
        return 0, b'', time.time() - t0, type(e).__name__


def _load_module(name):
    url = BASE + urllib.parse.quote('模块/' + name + '.py') + '?v=%d' % int(time.time())
    status, body, dt, err = _get(url, timeout=25)
    if status != 200 or len(body) < 1000:
        raise IOError('%s下载%s %d字节 %s' % (name, status, len(body), err))
    mod = types.ModuleType('_diag_' + name)
    sys.modules['_diag_' + name] = mod
    exec(compile(body.decode('utf-8'), name + '.py', 'exec'), mod.__dict__)
    return mod, len(body)


def _run_report():
    lines = []
    # 1 调度18977：谁在服务、版本、CCTV/宁波名单地址
    status, body, dt, err = _get('http://127.0.0.1:18977/ywz.m3u', timeout=20)
    txt = body.decode('utf-8', 'ignore')
    ver = re.search(r'央视频道(\d+)', txt)
    lines.append('调度18977 状态%s %.1f秒 版本央视频道%s %s'
                 % (status, dt, ver.group(1) if ver else '无', err))
    for kw in ('CCTV1综合', '宁波新闻综合'):
        i = txt.find(kw)
        url = ''
        if i >= 0:
            m = re.search(r'https?://[^\s]+', txt[i:i + 300])
            url = m.group(0) if m else ''
        lines.append('%s名单 %s' % (kw, url or '没找到'))
        if kw.startswith('CCTV'):
            _state['cctv_url'] = url
        elif url:
            _state['nb_url'] = url
    # 2 relay端口扫描：18978-18988谁是relay、健康返回
    found = []
    for port in range(18978, 18989):
        s, b, d, e = _get('http://127.0.0.1:%d/__health' % port, timeout=2)
        if s:
            found.append('%d:%s %s' % (port, s, b[:90].decode('utf-8', 'ignore')))
    lines.append('relay扫描 ' + ('; '.join(found) if found else '18978-18988全无服务'))
    s, b, d, e = _get('http://127.0.0.1:18990/__health', timeout=2)
    lines.append('df18990 状态%s %s' % (s, b[:60].decode('utf-8', 'ignore') or e))
    # 3 现有relay CCTV清单（取票返回）
    if _state['cctv_url']:
        s, b, d, e = _get(_state['cctv_url'], timeout=25)
        lines.append('现有CCTV清单 状态%s %.1f秒 %d字节 %s'
                     % (s, d, len(b), '清单OK' if b'#EXTM3U' in b[:2048] else e))
    # 4 新拉公共中转模块起服务取票
    try:
        mod, size = _load_module('公共中转')
        ports = mod.start()
        lines.append('新公共中转 %d字节 relay/df端口%s %s' % (size, ports, mod.diag()))
        url = mod.play_url('ysp:cctv1')
        _state['cctv_url'] = url or _state['cctv_url']
        s, b, d, e = _get(url, timeout=30) if url else (0, b'', 0, 'play_url空')
        lines.append('新CCTV清单 %s 状态%s %.1f秒 %d字节 %s'
                     % (url, s, d, len(b), '清单OK' if b'#EXTM3U' in b[:2048] else e))
        lines.append('取票后 ' + mod.diag())
    except Exception as e:
        lines.append('新公共中转失败 %s %s' % (type(e).__name__, str(e)[:80]))
    # 5 宁波现签两遍耗时（第二遍走缓存）
    try:
        zj, size = _load_module('浙江')
        for n in (1, 2):
            t0 = time.time()
            url, header = zj.resolve_sid('zj:nb1')
            lines.append('宁波现签第%d遍 %.1f秒 %s'
                         % (n, time.time() - t0, '有地址' if url else '空'))
            if url and n == 1:
                s, b, d, e = _get(url, timeout=15)
                lines.append('宁波清单 状态%s %.1f秒 %d字节 %s'
                             % (s, d, len(b),
                                '清单OK' if b'#EXTM3U' in b[:2048] else e))
    except Exception as e:
        lines.append('宁波失败 %s %s' % (type(e).__name__, str(e)[:80]))
    # 6 宁波ywzplay全链路
    s, b, d, e = _get(_state['nb_url'], timeout=30)
    lines.append('宁波ywzplay 状态%s %.1f秒 %d字节 %s'
                 % (s, d, len(b), '清单OK' if b'#EXTM3U' in b[:2048] else e))
    with _lock:
        _report[:] = lines


def _report_lines():
    with _lock:
        return list(_report)


def _cards():
    txt = ' | '.join(_report_lines())
    return [{'vod_id': 'report', 'vod_name': '中转诊断报告', 'vod_pic': '',
             'vod_remarks': txt[:120]},
            {'vod_id': 'ch:cctv', 'vod_name': 'CCTV1 relay直达', 'vod_pic': '',
             'vod_remarks': '01播2分钟'},
            {'vod_id': 'ch:nb', 'vod_name': '宁波新闻综合', 'vod_pic': '',
             'vod_remarks': '01播2分钟'}]


class Spider(_BaseSpider):
    def init(self, extend=''):
        threading.Thread(target=_run_report, daemon=True).start()

    def getName(self):
        return '中转诊断探针1'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'report', 'type_name': '中转诊断'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        if vid.startswith('ch:'):
            key = vid[3:]
            return {'list': [{'vod_id': vid,
                              'vod_name': 'CCTV1' if key == 'cctv' else '宁波新闻综合',
                              'vod_pic': '', 'vod_remarks': '01直达',
                              'vod_content': '先看报告再点01播2分钟',
                              'vod_play_from': '诊断',
                              'vod_play_url': '01直达$diag:' + key}]}
        txt = ' | '.join(_report_lines())
        return {'list': [{'vod_id': 'report', 'vod_name': '中转诊断报告',
                          'vod_pic': '', 'vod_remarks': txt,
                          'vod_content': txt, 'vod_play_from': '探针',
                          'vod_play_url': '报告$report'}]}

    def playerContent(self, flag, id, vipFlags=None):
        if id == 'diag:cctv':
            url = _state.get('cctv_url') or ''
        elif id == 'diag:nb':
            url = _state.get('nb_url') or ''
        else:
            url = ''
        # 失败回空不悄悄跳别线，报告里写清状态
        return {'parse': 0, 'format': 'm3u8', 'url': url,
                'header': {'User-Agent': UA}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
