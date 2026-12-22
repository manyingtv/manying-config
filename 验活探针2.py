# -*- coding: utf-8 -*-
"""验活探针2：逐台测调度央卫浙清单+分片，坏台自动保存文本一页汇总。
用法：进站先点豆瓣站让18977起来，再进本探针点「全部验活」或分组卡，
等测完重进详情看报告，只截一图。电视(安卓)坏台自动保存到
Download/验活坏台.txt，文件管理器打开 Download 即可导出拷U盘；
测中每20条自动落盘一次，中途退出文件也在。手机(iOS)只能写沙盒、
文件拿不出，报告会写清路径，请在电视上测。央视投屏/直签串行慢测
防风控，不自动全测、不悄悄跳别线，坏就是坏写清原因。
"""
from __future__ import annotations
import os, re, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
YWZ_URL = 'http://127.0.0.1:18977/ywz.m3u'
MERGED_URL = 'http://127.0.0.1:18977/merged.m3u'
_lock = threading.Lock()
_ysp_lock = threading.Lock()          # 央视投屏/直签串行，防连点冷却
_state = {'running': False, 'scope': '', 'total': 0, 'done': 0,
          'ok': 0, 'bad': [], 'slow': [], 'started': 0, 'finished': 0,
          'note': '没测：点全部验活或分组卡开始', 'txt_path': '', 'ver': '',
          'save_log': []}


def _get(url, timeout=8, max_bytes=262144, range_bytes=0):
    headers = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if range_bytes:
        headers['Range'] = 'bytes=0-%d' % (range_bytes - 1)
    req = urllib.request.Request(url, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(max_bytes)
            return r.status, body, r.geturl(), time.time() - t0, ''
    except urllib.error.HTTPError as e:
        try:
            body = e.read(2048)
        except Exception:
            body = b''
        return e.code, body, url, time.time() - t0, \
            body[:60].decode('utf-8', 'ignore').strip()
    except Exception as e:
        return 0, b'', url, time.time() - t0, type(e).__name__


def _parse_m3u(txt):
    """回 [(分组, 台名, 地址)]，双线同名各算一条。"""
    out, group, name = [], '', ''
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith('#EXTINF'):
            m = re.search(r'group-title="([^"]*)"', line)
            group = m.group(1) if m else ''
            name = line.rsplit(',', 1)[-1].strip() if ',' in line else ''
        elif line and not line.startswith('#') and name:
            out.append((group, name, line))
            name = ''
    return out


def _first_uri(txt, base):
    for line in txt.splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            return urllib.parse.urljoin(base, line)
    return ''


def _is_ysp(url):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    sid = (q.get('sid') or [''])[0]
    return sid.startswith('ysp:')


def _test_one(item):
    """测一条线：清单 -> (变体) -> 首分片。回 (好坏, 原因, 耗时)。"""
    group, name, url = item
    if not url:
        return False, '空地址', 0.0
    t0 = time.time()
    last = ''
    for attempt in (1, 2):            # 首403/502重试一次，仍坏才判坏
        status, body, final, dt, err = _get(url, timeout=10)
        txt = body.decode('utf-8', 'ignore')
        if status in (200, 206) and '#EXTM3U' in txt[:2048]:
            break
        last = '清单%s %s' % (status or '连不上', err)
        if status not in (403, 502, 0) or attempt == 2:
            return False, last, time.time() - t0
        time.sleep(1)
    # 主清单先下变体，媒体清单直接拿分片
    if '#EXT-X-STREAM-INF' in txt:
        variant = _first_uri(txt, final)
        if not variant:
            return False, '主清单无变体', time.time() - t0
        status, body, final, dt, err = _get(variant, timeout=8)
        txt = body.decode('utf-8', 'ignore')
        if status not in (200, 206) or '#EXTM3U' not in txt[:2048]:
            return False, '变体清单%s %s' % (status or '连不上', err), \
                time.time() - t0
    seg = _first_uri(txt, final)
    if not seg:
        return False, '清单无分片', time.time() - t0
    status, body, final, dt, err = _get(seg, timeout=8, max_bytes=65536,
                                        range_bytes=65536)
    if status not in (200, 206) or not body:
        return False, '分片%s %s' % (status or '连不上', err), time.time() - t0
    return True, '', time.time() - t0


def _test_guarded(item):
    if _is_ysp(item[2]):
        with _ysp_lock:
            r = _test_one(item)
            time.sleep(0.8)           # 投屏/直签间隔，防风控冷却
            return r
    return _test_one(item)


def _report_text():
    with _lock:
        s = dict(_state)
        bad = list(s['bad'])
        slow = list(s['slow'])
    lines = []
    if s['running']:
        lines.append('验活测中 %s 已测%d/%d 好%d 坏%d 用时%d秒 测完重进本页'
                     % (s['scope'], s['done'], s['total'], s['ok'],
                        len(bad), int(time.time() - s['started'])))
    elif s['total']:
        lines.append('验活完成 %s 共%d条线 好%d 坏%d 慢%d 用时%d秒 %s'
                     % (s['scope'], s['total'], s['ok'], len(bad),
                        len(slow), int(s['finished'] - s['started']),
                        s['ver']))
    else:
        lines.append(s['note'])
    if s['txt_path']:
        lines.append('坏台文件已自动保存：' + s['txt_path'])
        if 'Download' in s['txt_path']:
            lines.append('电视导出：文件管理器打开 Download 文件夹，'
                         '找「验活坏台.txt」，拷U盘或局域网发送')
        elif '/private/var' in s['txt_path'] or 'Containers' in s['txt_path']:
            lines.append('这是手机沙盒路径，文件在手机里拿不出；'
                         '电视上测会自动保存到 Download/验活坏台.txt，可导出')
        for log in s.get('save_log') or []:
            lines.append(log)
    if bad:
        lines.append('--- 坏台%d条 ---' % len(bad))
        lines += bad
    if slow:
        lines.append('--- 慢台%d条(能播超5秒) ---' % len(slow))
        lines += slow
    if s['total'] and not s['running'] and not bad:
        lines.append('全好，没有坏台')
    return '\n'.join(lines)


def _download_dirs():
    """电视安卓 Download 候选目录，按好找的顺序。父目录不存在就不试，
    防手机/电脑上乱建 /sdcard。"""
    dirs = []
    ext = os.environ.get('EXTERNAL_STORAGE', '').strip()
    if ext:
        dirs.append(os.path.join(ext, 'Download'))
    for d in ('/sdcard/Download', '/storage/emulated/0/Download',
              '/sdcard/Downloads', '/storage/emulated/0/Downloads',
              '/mnt/sdcard/Download', '/mnt/sdcard/Downloads'):
        parent = os.path.dirname(d)
        if os.path.isdir(parent) or os.path.isdir(d):
            dirs.append(d)
    home_dl = os.path.join(os.path.expanduser('~'), 'Download')
    if os.path.isdir(home_dl):
        dirs.append(home_dl)
    seen, out = set(), []
    for d in dirs:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _try_write(path, text):
    """写文件并回读验大小，成了才算保存成功。"""
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, 'w', encoding='utf-8-sig') as f:
        f.write(text + '\n')
        f.flush()
        try:
            os.fsync(f.fileno())
        except Exception:
            pass
    if os.path.getsize(path) <= 0:
        raise IOError('写完文件是空的')


def _pick_txt_path():
    """开测前先定坏台文件存哪：优先电视 Download，逐个试写小文件验，
    全不行才退沙盒/临时目录，并把失败原因记进报告。回 (路径, 日志)。"""
    log = []
    for d in _download_dirs():
        p = os.path.join(d, '验活坏台.txt')
        try:
            _try_write(p, '验活探针2：坏台文件保存位置已定，测完自动更新本文件')
            return p, log
        except Exception as e:
            log.append('Download保存失败 %s：%s' % (p, type(e).__name__))
    if not log:
        log.append('没找到电视 Download 目录（手机上正常），坏台文件只能存沙盒')
    for d in (os.path.expanduser('~'), os.getcwd(), tempfile.gettempdir()):
        p = os.path.join(d, '验活坏台.txt')
        try:
            _try_write(p, '验活探针2：坏台文件保存位置已定，测完自动更新本文件')
            return p, log
        except Exception as e:
            log.append('保存失败 %s：%s' % (p, type(e).__name__))
    return '', log


def _save_report_file():
    """把当前报告写到已定的坏台文件（测中自动落盘+测完定稿都走这里）。"""
    with _lock:
        path = _state['txt_path']
    if not path:
        return
    try:
        _try_write(path, _report_text())
    except Exception as e:
        with _lock:
            _state['save_log'] = (_state.get('save_log') or []) + \
                ['坏台文件更新失败 %s：%s' % (path, type(e).__name__)]


def _run(scope, group_filter=''):
    url = MERGED_URL if scope == '合并直播' else YWZ_URL
    status, body, final, dt, err = _get(url, timeout=20, max_bytes=4194304)
    txt = body.decode('utf-8', 'ignore')
    if status != 200 or '#EXTM3U' not in txt[:2048]:
        with _lock:
            _state.update(running=False, total=0,
                          note='名单拉不到 状态%s %s：先进豆瓣站或直播让18977起来再测'
                               % (status or '连不上', err))
        return
    items = _parse_m3u(txt)
    if group_filter:
        items = [x for x in items if x[0] == group_filter]
    ver = re.search(r'央视频道(\d+)', txt)
    txt_path, save_log = _pick_txt_path()
    with _lock:
        _state.update(running=True, scope=scope + (group_filter or ''),
                      total=len(items), done=0, ok=0, bad=[], slow=[],
                      started=time.time(), finished=0, txt_path=txt_path,
                      save_log=save_log,
                      ver=('央视频道' + ver.group(1)) if ver else '')
    _save_report_file()               # 开测就落盘，路径先定死
    with ThreadPoolExecutor(max_workers=6) as pool:
        for item, (ok, why, cost) in zip(items, pool.map(_test_guarded, items)):
            with _lock:
                _state['done'] += 1
                if ok:
                    _state['ok'] += 1
                    if cost > 5:
                        _state['slow'].append('%s %s %.1f秒'
                                               % (item[0], item[1], cost))
                else:
                    _state['bad'].append('%s %s %s %.1f秒'
                                          % (item[0], item[1], why, cost))
                done_now = _state['done']
            if done_now % 20 == 0:
                _save_report_file()   # 测中自动更新，中途退出文件也在
    with _lock:
        _state.update(running=False, finished=time.time())
    _save_report_file()               # 测完定稿，覆盖同一文件


def _start(scope, group_filter=''):
    with _lock:
        if _state['running']:
            return
        _state['running'] = True
        _state['note'] = '测中…'
    threading.Thread(target=_run, args=(scope, group_filter),
                     daemon=True).start()


def _groups():
    status, body, final, dt, err = _get(YWZ_URL, timeout=10,
                                        max_bytes=4194304)
    if status != 200:
        return []
    seen = []
    for g, n, u in _parse_m3u(body.decode('utf-8', 'ignore')):
        if g and g not in seen:
            seen.append(g)
    return seen


def _cards():
    with _lock:
        running, done, total = _state['running'], _state['done'], _state['total']
    cards = [{'vod_id': 'report', 'vod_name': '验活报告',
              'vod_pic': '',
              'vod_remarks': ('测中%d/%d' % (done, total)) if running
                             else '看坏台汇总'},
             {'vod_id': 'all:ywz', 'vod_name': '全部验活 央卫浙',
              'vod_pic': '', 'vod_remarks': '坏台自动存Download/验活坏台.txt'},
             {'vod_id': 'all:merged', 'vod_name': '全部验活 合并直播',
              'vod_pic': '', 'vod_remarks': '咪咕咕噜爬虫逐条'}]
    for g in _groups():
        cards.append({'vod_id': 'grp:' + g, 'vod_name': '只测 ' + g,
                      'vod_pic': '', 'vod_remarks': '分组验活'})
    return cards


class Spider(_BaseSpider):
    def init(self, extend=''):
        pass                          # 不自动全测防风控，点卡才测

    def getName(self):
        return '验活探针2'

    def homeContent(self, filter=False):
        return {'class': [{'type_id': 'ywz', 'type_name': '验活'}],
                'list': _cards()}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        lst = _cards()
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': len(lst), 'total': len(lst)}

    def detailContent(self, ids):
        vid = ids[0] if ids else 'report'
        if vid == 'all:ywz':
            _start('央卫浙')
        elif vid == 'all:merged':
            _start('合并直播')
        elif vid.startswith('grp:'):
            _start('央卫浙', vid[4:])
        txt = _report_text()
        return {'list': [{'vod_id': vid, 'vod_name': '验活报告',
                          'vod_pic': '', 'vod_remarks': txt.splitlines()[0],
                          'vod_content': txt, 'vod_play_from': '探针',
                          'vod_play_url': '报告$report'}]}

    def playerContent(self, flag, id, vipFlags=None):
        return {'parse': 0, 'format': 'm3u8', 'url': '',
                'header': {'User-Agent': UA}}

    def searchContent(self, key, quick=False, pg=1):
        return {'list': _cards()}
