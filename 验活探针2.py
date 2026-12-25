# -*- coding: utf-8 -*-
"""验活探针2：逐台测调度央卫浙清单+分片，坏台自动生成文本一页汇总。
用法：进站先点豆瓣站让18977起来，再进本探针点「全部验活」或分组卡，
等测完重进详情看报告，只截一图。央视投屏/直签串行慢测防风控，
不自动全测。2026-12-23用户定口径：合并直播只测爬虫线（含YY采集），
咪咕/play/咕噜/gplay/轮播自签/hplay/跳过不测不进报告；全部验活
跳过港澳台国际（单独点分组卡照常测）；央卫浙入口保持原测法。
2026-12-25用户令加单独卡「只测 台湾香港国际」：只测合并直播
台湾/港澳/国际三组爬虫线，电视开VPN时点，其它测法不变。
清单200认FLV/TS直流，国内线只复测502/403（并发2），
坏台报告带主机名。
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
SLOW_SEC = 5    # 能播但超这个秒数进慢台
BAD_SEC = 15    # 能播但超这个秒数算坏线
_lock = threading.Lock()
_ysp_lock = threading.Lock()          # 央视投屏/直签串行，防连点冷却
_state = {'running': False, 'scope': '', 'total': 0, 'done': 0,
          'ok': 0, 'bad': [], 'slow': [], 'started': 0, 'finished': 0,
          'note': '没测：点全部验活或分组卡开始', 'txt_path': '', 'ver': '',
          'all_total': 0, 'skipped': 0, 'skipped_grp': 0,
          'skipped_self': 0, 'first_bad': 0,
          'rescued': 0, 'retest_total': 0, 'retest_done': 0, 'phase': ''}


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
            _clean_err(body[:512].decode('utf-8', 'ignore'))
    except Exception as e:
        return 0, b'', url, time.time() - t0, type(e).__name__


def _parse_m3u(txt):
    """回 [(分组, 台名, 地址, 源几)]，同名第几条就是源几。"""
    out, group, name = [], '', ''
    seen = {}
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith('#EXTINF'):
            m = re.search(r'group-title="([^"]*)"', line)
            group = m.group(1) if m else ''
            name = line.rsplit(',', 1)[-1].strip() if ',' in line else ''
        elif line and not line.startswith('#') and name:
            seen[name] = seen.get(name, 0) + 1
            out.append((group, name, line, seen[name]))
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


def _clean_err(s):
    """回包片段压一行：去标签、并空白、截断40字。"""
    s = re.sub(r'<[^>]*>', ' ', s or '')
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:40]


def _looks_stream(data):
    """FLV/TS直流形态（同nianhuo判法）：轮播直流回200不是清单。"""
    if not data:
        return False
    if data[:3] == b'FLV':
        return True
    if data[0] == 0x47:
        checks = [i for i in (188, 376, 564) if i < len(data)]
        return all(data[i] == 0x47 for i in checks) if checks else True
    for i in range(min(len(data) - 188, 1024)):
        if data[i] == 0x47 and data[i + 188] == 0x47:
            return True
    return False


def _body_kind(body):
    head = (body or b'')[:512].decode('utf-8', 'ignore').strip().lower()
    if not head:
        return '空'
    if head.startswith('<'):
        return 'HTML'
    if head[0] in '{[':
        return 'JSON'
    return '其它形态'


def _is_mg(url):
    """合并名单自签线：咪咕/play/咕噜/gplay/轮播自签/hplay/跳过不测。
    只认本机18977服务的地址，外站爬虫线路径恰好/play/开头的不误跳。"""
    u = urllib.parse.urlparse(url)
    if (u.hostname or '') not in ('127.0.0.1', 'localhost'):
        return ''
    path = u.path or ''
    if path.startswith('/play/'):
        return '咪咕'
    if path.startswith('/gplay/'):
        return '咕噜'
    if path.startswith('/hplay/'):
        return '轮播自签'
    return ''


def _host_label(url):
    mg = _is_mg(url)
    if mg:
        return mg
    return urllib.parse.urlparse(url).hostname or '-'


def _skip_group(group):
    return any(k in (group or '') for k in ('台湾', '港澳', '国际'))


def _test_one(item):
    """测一条线：清单 -> (变体) -> 首分片。回 (好坏, 原因, 耗时)。"""
    group, name, url = item[0], item[1], item[2]
    if not url:
        return False, '空地址', 0.0
    t0 = time.time()
    last = ''
    for attempt in (1, 2):            # 首403/502重试一次，仍坏才判坏
        status, body, final, dt, err = _get(url, timeout=10)
        txt = body.decode('utf-8', 'ignore')
        if status in (200, 206) and '#EXTM3U' in txt[:2048]:
            break
        if status in (200, 206):
            if _looks_stream(body):   # FLV/TS直流算活（轮播）
                return True, '', time.time() - t0
            return False, '清单%d %s' % (status, _body_kind(body)), \
                time.time() - t0
        last = '清单%s %s' % (status or '连不上', _clean_err(err))
        if status not in (403, 502, 0) or attempt == 2:
            return False, last.rstrip(), time.time() - t0
        time.sleep(1)
    # 主清单先下变体，媒体清单直接拿分片
    if '#EXT-X-STREAM-INF' in txt:
        variant = _first_uri(txt, final)
        if not variant:
            return False, '主清单无变体', time.time() - t0
        status, body, final, dt, err = _get(variant, timeout=8)
        txt = body.decode('utf-8', 'ignore')
        if status in (200, 206) and _looks_stream(body):
            return True, '', time.time() - t0
        if status not in (200, 206) or '#EXTM3U' not in txt[:2048]:
            why = ('变体清单%d %s' % (status, _body_kind(body))) \
                if status in (200, 206) else \
                ('变体清单%s %s' % (status or '连不上', _clean_err(err)))
            return False, why.rstrip(), time.time() - t0
    seg = _first_uri(txt, final)
    if not seg:
        return False, '清单无分片', time.time() - t0
    status, body, final, dt, err = _get(seg, timeout=8, max_bytes=65536,
                                        range_bytes=65536)
    if status not in (200, 206) or not body:
        return False, ('分片%s %s' % (status or '连不上',
                                      _clean_err(err))).rstrip(), \
            time.time() - t0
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
    if s['running'] and s.get('phase') == '复测':
        lines.append('验活复测中 %s 复测%d/%d 首测坏%d 已救回%d '
                     '用时%d秒 测完重进本页'
                     % (s['scope'], s['retest_done'], s['retest_total'],
                        s['first_bad'], s['rescued'],
                        int(time.time() - s['started'])))
    elif s['running']:
        lines.append('验活测中 %s 已测%d/%d 好%d 坏%d '
                     '跳过%d(港澳台国际%d 自签线%d) '
                     '用时%d秒 测完重进本页'
                     % (s['scope'], s['done'], s['total'], s['ok'],
                        len(bad), s['skipped'], s['skipped_grp'],
                        s['skipped_self'],
                        int(time.time() - s['started'])))
    elif s['total'] or s.get('all_total'):
        t = s.get('totals') or [0, 0, 0, 0]
        lines.append('线路构成 咪咕%d 咕噜%d 轮播自签%d 爬虫%d'
                     % (t[0], t[1], t[2], t[3]))
        lines.append('验活完成 %s 共%d条线 实测%d '
                     '跳过%d(港澳台国际%d 自签线%d) 好%d '
                     '真坏%d(首测坏%d 复测救回%d) 慢%d 用时%d秒 %s'
                     % (s['scope'], s['all_total'] or s['total'],
                        s['total'], s['skipped'], s['skipped_grp'],
                        s['skipped_self'], s['ok'], len(bad),
                        s['first_bad'], s['rescued'],
                        len(slow), int(s['finished'] - s['started']),
                        s['ver']))
    else:
        lines.append(s['note'])
    if s['txt_path']:
        lines.append('坏台文本已生成 ' + s['txt_path'])
    if bad:
        lines.append('--- 坏台%d条 ---' % len(bad))
        lines += bad
    if slow:
        lines.append('--- 慢台%d条(能播%d-%d秒，超%d秒算坏线) ---' % (len(slow), SLOW_SEC, BAD_SEC, BAD_SEC))
        lines += slow
    if s['total'] and not s['running'] and not bad:
        lines.append('全好，没有坏台')
    return '\n'.join(lines)


def _write_txt(text, dirs=None):
    # 带时间文件名，每次生成新文件不覆盖旧的；几个路径都写，
    # 写完读回核对第一行，报告里报路径和字节数，分清新旧。
    name = '验活坏台-%s.txt' % time.strftime('%Y%m%d-%H%M%S')
    if dirs is None:
        dirs = ('/sdcard/Download', '/storage/emulated/0/Download',
                '/storage/emulated/0/Documents',
                os.path.expanduser('~'), os.getcwd(),
                tempfile.gettempdir())
    first = text.splitlines()[0] if text.splitlines() else ''
    done, seen = [], set()
    for d in dirs:
        try:
            p = os.path.join(d, name)
            rp = os.path.realpath(p)
            if rp in seen:
                continue
            with open(p, 'w', encoding='utf-8') as f:
                f.write(text + '\n')
                f.flush()
                os.fsync(f.fileno())
            with open(p, 'r', encoding='utf-8') as f:
                if f.readline().rstrip('\n') != first:
                    continue
            seen.add(rp)
            done.append('%s（%d字节）' % (p, os.path.getsize(p)))
        except Exception:
            continue
    return '；'.join(done)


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
    all_items = _parse_m3u(txt)
    if group_filter == '港台国际':    # 单独卡：只测台湾/港澳/国际三组
        cand = [x for x in all_items if _skip_group(x[0])]
        skipped_grp = 0
    elif group_filter:                # 单独点分组卡：明确点名不跳分组
        cand = [x for x in all_items if x[0] == group_filter]
        skipped_grp = 0
    else:                             # 全部验活跳过港澳台国际
        cand = [x for x in all_items if not _skip_group(x[0])]
        skipped_grp = len(all_items) - len(cand)
    # 合并直播只测爬虫线（含YY采集/yy/）：自签三类跳过；
    # 央卫浙入口测调度模块线，保持原测法不跳自签
    if scope == '合并直播':
        items = [x for x in cand if not _is_mg(x[2])]
    else:
        items = cand
    # 每台线路组成：共几条 咪咕/咕噜/轮播自签/爬虫各几条，报告里逐条带上
    comp = {}
    for x in all_items:
        c = comp.setdefault((x[0], x[1]), [0, 0, 0, 0])
        kind = _is_mg(x[2])
        c[{'咪咕': 0, '咕噜': 1, '轮播自签': 2}.get(kind, 3)] += 1
    totals = [sum(c[i] for c in comp.values()) for i in range(4)]
    skipped_self = len(cand) - len(items)
    skipped = skipped_grp + skipped_self
    ver = re.search(r'央视频道(\d+)', txt)
    with _lock:
        _state.update(running=True, scope=scope + (group_filter or ''),
                      total=len(items), all_total=len(items) + skipped,
                      skipped=skipped, skipped_grp=skipped_grp,
                      skipped_self=skipped_self, done=0, ok=0, bad=[],
                      slow=[], first_bad=0, rescued=0,
                      retest_total=0, retest_done=0, phase='首测',
                      started=time.time(), finished=0, txt_path='',
                      ver=('央视频道' + ver.group(1)) if ver else '',
                      comp=comp, totals=totals)

    def _comp_str(item):
        c = comp.get((item[0], item[1]), [0, 0, 0, 0])
        return '[共%d条 咪咕%d 咕噜%d 爬虫%d]' % (sum(c), c[0], c[1], c[3])

    def _fmt(item, why, cost):
        return '%s %s %s 源%d %s %.1f秒 %s' % (
            item[0], item[1], _comp_str(item), item[3], why, cost,
            _host_label(item[2]))

    def _record_ok(item, cost):
        with _lock:
            _state['ok'] += 1
            if cost > SLOW_SEC:
                _state['slow'].append('%s %s %s 源%d %.1f秒'
                                       % (item[0], item[1], _comp_str(item),
                                          item[3], cost))

    bad_entries = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for item, (ok, why, cost) in zip(items, pool.map(_test_guarded, items)):
            with _lock:
                _state['done'] += 1
            if ok and cost > BAD_SEC:
                # 用户2026-12-24定：能播但超15秒算坏线，5-15秒列慢台
                bad_entries.append((item, '超%d秒慢线' % BAD_SEC, cost))
                with _lock:
                    _state['bad'].append(_fmt(item, '超%d秒慢线' % BAD_SEC, cost))
            elif ok:
                _record_ok(item, cost)
            else:
                bad_entries.append((item, why, cost))
                with _lock:
                    _state['bad'].append(_fmt(item, why, cost))
    with _lock:
        _state['first_bad'] = len(bad_entries)
    # 第二轮只复测502/403：并发2、条间间隔，央视投屏/直签守卫照旧
    retry_pairs = [(i, e) for i, e in enumerate(bad_entries)
                   if re.search(r'(清单|变体清单|分片)(502|403)\b', e[1])]
    retry = [e for i, e in retry_pairs]
    if retry:
        with _lock:
            _state.update(phase='复测', retest_total=len(retry),
                          retest_done=0)
        rescued_idx = set()

        def _retest(pair):
            time.sleep(0.5)           # 条间间隔，别连打同一中转
            return pair, _test_guarded(pair[1][0])

        from concurrent.futures import as_completed
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(_retest, p) for p in retry_pairs]
            for fut in as_completed(futs):
                (idx, entry), (ok, why, cost) = fut.result()
                with _lock:
                    _state['retest_done'] += 1
                    if ok:
                        _state['rescued'] += 1
                if ok:
                    rescued_idx.add(idx)
                    _record_ok(entry[0], cost)
        with _lock:
            _state['bad'] = [_fmt(item, why, cost)
                             for i, (item, why, cost)
                             in enumerate(bad_entries)
                             if i not in rescued_idx]
    with _lock:
        _state.update(running=False, phase='', finished=time.time())
    path = _write_txt(_report_text())
    with _lock:
        _state['txt_path'] = path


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
    for g, n, u, s in _parse_m3u(body.decode('utf-8', 'ignore')):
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
              'vod_pic': '', 'vod_remarks': '逐台清单+分片 约几分钟'},
             {'vod_id': 'all:merged', 'vod_name': '全部验活 合并直播',
              'vod_pic': '', 'vod_remarks': '只测爬虫线逐条'},
             {'vod_id': 'grpmerged:港台国际',
              'vod_name': '只测 台湾香港国际',
              'vod_pic': '', 'vod_remarks': '开VPN测港澳台国际线'}]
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
        elif vid == 'grpmerged:港台国际':
            _start('合并直播', '港台国际')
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
