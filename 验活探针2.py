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
2026-12-29用户令深检并入现有流程（不加卡）：测每条线时顺带
分片内容分析查仅音轨/无视频包/疑似静止黑屏，报告单独成段。
壳里无ffmpeg不能真抽帧：仅音轨/无视频包是分片确证，静止黑屏
只能按视频码率极低判疑似，电视实看为准。
2026-12-29修地址后缀编码bug：成品线带 $LR•IPV4 类备注后缀，
请求前剥掉并编码非ASCII，不再误报 UnicodeEncodeError。
2026-12-29用户令转圈改标准（不加卡）：先筛疑似（连续3片断片/
序列停滞），疑似才复测，持续20秒窗口分片数据为0才判转圈；
一片断不算，疑似只记报告。平均速度只记报告，100kbps取消作
判定标准。电视实看误判前例后改。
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
# 平均速度只记报告，100kbps已取消作判定标准
STALL_CONFIRM_SEC = 20  # 疑似复测窗口：整窗分片零数据才判转圈
BAD_SEC = 15    # 能播但超这个秒数算坏线
_lock = threading.Lock()
_ysp_lock = threading.Lock()          # 央视投屏/直签串行，防连点冷却
_state = {'running': False, 'scope': '', 'total': 0, 'done': 0,
          'ok': 0, 'bad': [], 'slow': [], 'deep': [], 'stall': [], 'started': 0, 'finished': 0,
          'note': '没测：点全部验活或分组卡开始', 'txt_path': '', 'ver': '',
          'all_total': 0, 'skipped': 0, 'skipped_grp': 0,
          'skipped_self': 0, 'first_bad': 0,
          'rescued': 0, 'retest_total': 0, 'retest_done': 0, 'phase': ''}


def _clean_url(url):
    """请求前清理地址：剥 $备注后缀（如 $LR•IPV4、#$LR•IPV4•8『线路2』），
    非ASCII编码。只剥含非ASCII的 $ 后缀，签名地址里的 $ 不动。"""
    url = (url or '').strip()
    url = re.sub(r'\$[^$]*[^\x00-\x7f][^$]*$', '', url).strip()
    url = re.sub(r'#.*[^\x00-\x7f].*$', '', url).rstrip('#')
    return urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%-._~")


def _get(url, timeout=8, max_bytes=262144, range_bytes=0, extra=None):
    url = _clean_url(url)
    headers = {'User-Agent': UA, 'Accept-Encoding': 'identity'}
    if extra:
        headers.update(extra)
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
    pending = {}
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith('#EXTINF'):
            m = re.search(r'group-title="([^"]*)"', line)
            group = m.group(1) if m else ''
            name = line.rsplit(',', 1)[-1].strip() if ',' in line else ''
        elif line.startswith('#EXTVLCOPT:') and '=' in line:
            k, v = line[len('#EXTVLCOPT:'):].split('=', 1)
            k = k.strip().lower()
            if k in ('http-referrer', 'http-referer'):
                pending['Referer'] = v.strip()
            elif k == 'http-user-agent':
                pending['User-Agent'] = v.strip()
        elif line and not line.startswith('#') and name:
            seen[name] = seen.get(name, 0) + 1
            out.append((group, name, line, seen[name], dict(pending)))
            name = ''
            pending = {}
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



# ---- 深检（分片内容分析，壳里无ffmpeg抽不了帧）----
DEEP_LOW_KBPS = 60      # 视频码率低于此判疑似静止/黑屏（维护页/静止图码率极低）
_VTYPES = {0x01, 0x02, 0x10, 0x1b, 0x24, 0x42, 0xea, 0xd1}
_ATYPES = {0x03, 0x04, 0x0f, 0x11, 0x06, 0x81, 0x87, 0x8a}


def _deep_ts(data, dur=0):
    """TS分片分析：回 '' 正常 / 判定语。PMT看轨，包计数看视频包。"""
    if not data or len(data) < 188 * 4:
        return ''
    off = 0
    if data[0] != 0x47:
        idx = data.find(b'\x47', 0, 1024)
        if idx < 0 or idx + 188 >= len(data) or data[idx + 188] != 0x47:
            return ''
        off = idx
    pmt_pids, v_pids, a_pids = set(), set(), set()
    v_pkts = a_pkts = total = 0
    i = off
    while i + 188 <= len(data):
        pkt = data[i:i + 188]
        i += 188
        if pkt[0] != 0x47:
            continue
        total += 1
        pid = ((pkt[1] & 0x1f) << 8) | pkt[2]
        afc = (pkt[3] >> 4) & 3
        pos = 4
        if afc in (2, 3):
            pos += 1 + pkt[4]
        if afc == 2 or pos >= 188:
            continue
        payload = pkt[pos:]
        if pid == 0 and payload and payload[0] == 0:      # PAT
            sec = payload[1:]
            if len(sec) > 12:
                end = 8 + (((sec[1] & 0x0f) << 8) | sec[2]) - 4
                j = 8
                while j + 4 <= min(end, len(sec)):
                    prog = (sec[j] << 8) | sec[j + 1]
                    ppid = ((sec[j + 2] & 0x1f) << 8) | sec[j + 3]
                    if prog:
                        pmt_pids.add(ppid)
                    j += 4
        elif pid in pmt_pids and payload and payload[0] == 0:  # PMT
            sec = payload[1:]
            if len(sec) > 12:
                end = 3 + (((sec[1] & 0x0f) << 8) | sec[2])
                info_len = ((sec[10] & 0x0f) << 8) | sec[11]
                j = 12 + info_len
                while j + 5 <= min(end - 4, len(sec)):
                    st = sec[j]
                    epid = ((sec[j + 1] & 0x1f) << 8) | sec[j + 2]
                    es_len = ((sec[j + 3] & 0x0f) << 8) | sec[j + 4]
                    if st in _VTYPES:
                        v_pids.add(epid)
                    elif st in _ATYPES:
                        a_pids.add(epid)
                    j += 5 + es_len
        elif pid in v_pids:
            v_pkts += 1
        elif pid in a_pids:
            a_pkts += 1
    if total < 20:
        return ''
    if v_pids and not a_pids and v_pkts == 0:
        return '无视频包'
    if a_pids and not v_pids:
        return '仅音轨'
    if v_pids and v_pkts == 0 and a_pkts > 0:
        return '无视频包(只有音频在走)'
    if v_pids and dur and dur > 0:
        # 样本是分片前段，按样本占比估视频码率：样本满512K且分片更长时
        # 估算是下限，低于门槛才报疑似，误报方向保守
        v_kbps = v_pkts * 188 * 8 / dur / 1000.0
        if v_kbps < DEEP_LOW_KBPS:
            return '疑似静止/黑屏(视频约%dkbps)' % int(v_kbps)
    return ''


def _deep_flv(data):
    """FLV标签分析：只有音频标签判仅音轨，无视频标签判无画面。"""
    if not data or data[:3] != b'FLV' or len(data) < 64:
        return ''
    pos = 9
    if len(data) > 13:
        pos += 4
    v = a = 0
    while pos + 11 <= len(data):
        t = data[pos]
        size = (data[pos + 1] << 16) | (data[pos + 2] << 8) | data[pos + 3]
        if size > 4 * 1024 * 1024:
            break
        if t == 9:
            v += 1
        elif t == 8:
            a += 1
        pos += 11 + size + 4
    if a and not v:
        return '仅音轨'
    if not v and not a:
        return ''
    return ''


def _deep_stream(data, dur=0):
    if data[:3] == b'FLV':
        return _deep_flv(data)
    return _deep_ts(data, dur)


def _segments(txt, base):
    """回 (序列号, [(分片地址,时长)])。"""
    seq, segs, dur = None, [], 0.0
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith('#EXT-X-MEDIA-SEQUENCE:'):
            try:
                seq = int(line.split(':', 1)[1])
            except ValueError:
                seq = None
        elif line.startswith('#EXTINF:'):
            try:
                dur = float(line[len('#EXTINF:'):].split(',')[0])
            except ValueError:
                dur = 0.0
        elif line and not line.startswith('#'):
            segs.append((urllib.parse.urljoin(base, line), dur))
            dur = 0.0
    return seq, segs


def _seq_stalled(seq1, segs1, seq2, segs2, elapsed, seg_dur):
    if seq1 is None or seq2 is None or not segs1 or not segs2:
        return False
    if seq2 < seq1:
        return True
    return (seq2 == seq1 and segs2[-1][0] == segs1[-1][0]
            and seg_dur > 0 and elapsed >= seg_dur)


def _stall_confirm_zero(final, extra, window=None):
    """疑似复测：持续拉流一个窗口，只数分片数据（清单不算）。
    窗口内下到任何分片数据回 False；整窗零数据回 True。
    下到数据立刻退出，正常线不拖时长，只有真零速等满窗口。"""
    if window is None:
        window = STALL_CONFIRM_SEC
    deadline = time.time() + window
    while True:
        remain = deadline - time.time()
        if remain <= 0:
            return True
        status, body, f2, dt, err = _get(final, timeout=min(5, remain),
                                         extra=extra)
        if status in (200, 206) and body:
            txt = body.decode('utf-8', 'ignore')
            if '#EXTM3U' in txt[:2048]:
                _seq, segs = _segments(txt, f2)
                if segs:
                    remain = deadline - time.time()
                    if remain <= 0:
                        return True
                    status, body, _f, dt, err = _get(
                        segs[-1][0], timeout=min(5, remain),
                        max_bytes=262144, range_bytes=262144, extra=extra)
                    if (status in (200, 206) and body and not
                            body[:200].decode('utf-8', 'ignore')
                            .lstrip().startswith('<')):
                        return False
        remain = deadline - time.time()
        if remain <= 0:
            return True
        time.sleep(min(1.0, remain))


def _stall_check(txt, final, extra):
    """转圈检测：先筛疑似（断片/序列停滞），疑似复测
    20秒整窗零数据才判转圈。回 '' 正常/判定语。疑似带「疑似」字样，
    报告转圈段分开列，不当真坏。"""
    seq, segs = _segments(txt, final)
    if len(segs) < 2:
        return ''
    t0 = time.time()
    total_b, total_t = 0, 0.0
    suspect = ''
    for idx, (seg, _dur) in enumerate(segs[-3:]):
        status, body, _f, dt, err = _get(seg, timeout=10,
                                         max_bytes=262144,
                                         range_bytes=262144, extra=extra)
        if status not in (200, 206) or not body:
            if idx == 0:
                return ''
            suspect = '第%d片%s' % (idx + 1, status or '连不上')
            break
        if body[:200].decode('utf-8', 'ignore').lstrip().startswith('<'):
            if idx == 0:
                return ''
            suspect = '第%d片HTML错误页' % (idx + 1)
            break
        total_b += len(body)
        total_t += max(dt, 0.001)
    kbps = total_b * 8 / total_t / 1000.0 if total_t else 0
    if not suspect:
        status, body, final2, dt, err = _get(final, timeout=8, extra=extra)
        if status in (200, 206):
            seq2, segs2 = _segments(body.decode('utf-8', 'ignore'), final2)
            seg_dur = max([d for _u, d in segs[-3:]] + [0.0])
            if _seq_stalled(seq, segs, seq2, segs2, time.time() - t0, seg_dur):
                suspect = '序列停滞seq%s->%s' % (seq, seq2)
    if not suspect:
        return ''
    if _stall_confirm_zero(final, extra):
        return '转圈零速(疑似%s，复测%d秒零数据)' % (suspect, STALL_CONFIRM_SEC)
    return '转圈疑似(%s，复测有数据不判死 约%dkbps)' % (suspect, int(kbps))


def _test_one(item):
    """测一条线：清单 -> (变体) -> 首分片。回 (好坏, 原因, 耗时)。"""
    group, name, url = item[0], item[1], item[2]
    extra = item[4] if len(item) > 4 else {}
    if not url:
        return False, '空地址', 0.0, '', ''
    t0 = time.time()
    last = ''
    for attempt in (1, 2):            # 首403/502重试一次，仍坏才判坏
        status, body, final, dt, err = _get(url, timeout=10, extra=extra)
        txt = body.decode('utf-8', 'ignore')
        if status in (200, 206) and '#EXTM3U' in txt[:2048]:
            break
        if status in (200, 206):
            if _looks_stream(body):   # FLV/TS直流算活（轮播）
                return True, '', time.time() - t0, _deep_stream(body), ''
            return False, '清单%d %s' % (status, _body_kind(body)), \
                time.time() - t0, '', ''
        last = '清单%s %s' % (status or '连不上', _clean_err(err))
        if status not in (403, 502, 0) or attempt == 2:
            return False, last.rstrip(), time.time() - t0, '', ''
        time.sleep(1)
    # 主清单先下变体，媒体清单直接拿分片
    if '#EXT-X-STREAM-INF' in txt:
        variant = _first_uri(txt, final)
        if not variant:
            return False, '主清单无变体', time.time() - t0, '', ''
        status, body, final, dt, err = _get(variant, timeout=8, extra=extra)
        txt = body.decode('utf-8', 'ignore')
        if status in (200, 206) and _looks_stream(body):
            return True, '', time.time() - t0, _deep_stream(body), ''
        if status not in (200, 206) or '#EXTM3U' not in txt[:2048]:
            why = ('变体清单%d %s' % (status, _body_kind(body))) \
                if status in (200, 206) else \
                ('变体清单%s %s' % (status or '连不上', _clean_err(err)))
            return False, why.rstrip(), time.time() - t0, '', ''
    seg = _first_uri(txt, final)
    dur_m = re.search(r'#EXTINF:([0-9.]+)', txt)
    seg_dur = float(dur_m.group(1)) if dur_m else 0
    if not seg:
        return False, '清单无分片', time.time() - t0, '', ''
    status, body, final_seg, dt, err = _get(seg, timeout=8, max_bytes=524288,
                                        range_bytes=524288, extra=extra)
    if status not in (200, 206) or not body:
        return False, ('分片%s %s' % (status or '连不上',
                                      _clean_err(err))).rstrip(), \
            time.time() - t0, '', ''
    return True, '', time.time() - t0, _deep_ts(body, seg_dur), \
        _stall_check(txt, final, extra)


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
        stall = list(s.get('stall') or [])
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
                     '真坏%d(首测坏%d 复测救回%d) 深检%d 转圈%d 慢%d 用时%d秒 %s'
                     % (s['scope'], s['all_total'] or s['total'],
                        s['total'], s['skipped'], s['skipped_grp'],
                        s['skipped_self'], s['ok'], len(bad),
                        s['first_bad'], s['rescued'],
                        len(s.get('deep') or []),
                        len(s.get('stall') or []),
                        len(slow), int(s['finished'] - s['started']),
                        s['ver']))
    else:
        lines.append(s['note'])
    if s['txt_path']:
        lines.append('坏台文本已生成 ' + s['txt_path'])
    if bad:
        lines.append('--- 坏台%d条 ---' % len(bad))
        lines += bad
    deep = list(s.get('deep') or [])
    if deep:
        lines.append('--- 深检%d条(静止/黑屏/无画面/仅音轨) ---' % len(deep))
        lines += deep
    if stall:
        lines.append('--- 转圈%d条(复测%d秒零数据才判，疑似不判死) ---'
                     % (len(stall), STALL_CONFIRM_SEC))
        lines += stall
    if slow:
        lines.append('--- 慢台%d条(能播%d-%d秒，超%d秒算坏线) ---' % (len(slow), SLOW_SEC, BAD_SEC, BAD_SEC))
        lines += slow
    if s['total'] and not s['running'] and not bad and not (s.get('deep')) and not stall:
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
                      slow=[], deep=[], stall=[], first_bad=0, rescued=0,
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
        for item, (ok, why, cost, deep, stall) in zip(items, pool.map(_test_guarded, items)):
            if ok and deep:
                with _lock:
                    _state['deep'].append('%s %s %s 源%d %s %s' % (
                        item[0], item[1], _comp_str(item), item[3], deep,
                        _host_label(item[2])))
            if ok and stall:
                with _lock:
                    _state['stall'].append('%s %s %s 源%d %s %s' % (
                        item[0], item[1], _comp_str(item), item[3], stall,
                        _host_label(item[2])))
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
                (idx, entry), (ok, why, cost, deep, stall) = fut.result()
                with _lock:
                    _state['retest_done'] += 1
                    if ok:
                        _state['rescued'] += 1
                if ok:
                    rescued_idx.add(idx)
                    _record_ok(entry[0], cost)
                    if deep:
                        with _lock:
                            _state['deep'].append('%s %s %s 源%d %s %s' % (
                                entry[0][0], entry[0][1],
                                _comp_str(entry[0]), entry[0][3], deep,
                                _host_label(entry[0][2])))
                    if stall:
                        with _lock:
                            _state['stall'].append('%s %s %s 源%d %s %s' % (
                                entry[0][0], entry[0][1],
                                _comp_str(entry[0]), entry[0][3], stall,
                                _host_label(entry[0][2])))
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
    for g, n, u, s, _h in _parse_m3u(body.decode('utf-8', 'ignore')):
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
