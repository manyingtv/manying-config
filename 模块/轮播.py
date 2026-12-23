# -*- coding: utf-8 -*-
"""轮播模块：明星轮播虎牙多节点现签源一，2026-12-23 从豆瓣调度主页拆出。
中转线地址形如 https://live.metshop.top/huya/<房间号>、
https://lunbo.ottiptv.cc/huya/<房间号> 或
https://cfss.cc/cdn/huya/<房间号>.flv，认房号生成源一现签，
原采集线留作源二起。FLV 多节点逐个试连、无画换节点、拼接续流
（统一水位只升不降）、预缓冲、断流重连、失败回退中转。
接口（调度主页只认这六口）：
  relay_room(url)->房号或''，resolve(rid,host)->能否现签，
  fallback(rid)->回退中转地址，flv_proxy(handler,rid) 出 FLV 流，
  seg_serve(rid,name)->HLS分片字节，hls_playlist(rid,host)->清单文本。
坏了只换本文件（仓库 模块/轮播.py），调度主页不动。
"""
import json
import re
import socket
import threading as _mg_threading
import time
import urllib.parse
import urllib.request


# 虎牙轮播现签：中转线地址形如 https://live.metshop.top/huya/<房间号>、
# https://lunbo.ottiptv.cc/huya/<房间号> 或
# https://cfss.cc/cdn/huya/<房间号>.flv，三种都认房号生成源一现签，
# 原采集线留作源二起。
_HY_RELAY_RE = re.compile(
    r"(?<![a-z0-9.-])(?:live\.metshop\.top|(?:[a-z0-9-]+\.)?ottiptv\.cc"
    r"|(?:[a-z0-9-]+\.)?cfss\.cc/cdn)"
    r"/huya/(\d+)",
    re.I)
_HY_API = "https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid="
_HY_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


_HY_CACHE = {}
_HY_CACHE_TTL = 25


def _hy_api_stream(rid, force=False):
    """调虎牙接口取 stream，25 秒缓存防频繁调用被限。"""
    now = time.time()
    hit = _HY_CACHE.get(rid)
    if hit and not force and now - hit[0] < _HY_CACHE_TTL:
        return hit[1]
    stream = {}
    for _attempt in range(2):
        try:
            req = urllib.request.Request(
                _HY_API + rid,
                headers={"User-Agent": _HY_UA,
                         "Accept": "application/json, text/plain, */*",
                         "Accept-Language": "zh-CN,zh;q=0.9",
                         "Referer": "https://www.huya.com/" + rid})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw).get("data", {}) or {}
            stream = data.get("stream", {}) or {}
            if stream:
                break
        except Exception:
            stream = {}
    if stream:
        _HY_CACHE[rid] = (now, stream)
    return stream


def _hy_lines(stream, kind):
    lines = (stream.get(kind, {}) or {}).get("multiLine", []) or []
    out = []
    for line in lines:
        u = (line.get("url", "") or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("http://"):
            u = "https://" + u[7:]
        if u.startswith("https://"):
            out.append(u)
    return out


def _hy_fetch(url, timeout=3, limit=262144):
    req = urllib.request.Request(
        url, headers={"User-Agent": _HY_UA,
                      "Referer": "https://www.huya.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read(limit)


def _hy_hls_candidates(stream):
    return _hy_lines(stream, "hls")


def _hy_flv_candidates(stream):
    """AL 节点 https FLV 原画优先，其次接口原节点。"""
    out = []
    for u in _hy_lines(stream, "flv"):
        parts = urllib.parse.urlparse(u)
        if not parts.path.endswith(".flv"):
            continue
        al = "https://al.flv.huya.com" + parts.path
        if parts.query:
            al += "?" + parts.query
        if al not in out:
            out.append(al)
        if u not in out:
            out.append(u)
    return out


_HY_NODE_CACHE = {}


def _hy_seg_ok(playlist_url, text):
    """验最后一个分片真能拉：播放列表 200 不等于分片活。

    实测 hs 节点列表 200、分片立即 404，旧逻辑只验列表就放行，
    播放器拉不到分片转圈后自动换台。只认分片拉得到的那条线。
    """
    segs = [l.strip() for l in text.splitlines()
            if l.strip() and not l.strip().startswith("#")]
    if not segs:
        return False
    try:
        status, body = _hy_fetch(
            urllib.parse.urljoin(playlist_url, segs[-1]),
            timeout=3, limit=4096)
        return status == 200 and len(body) > 0
    except Exception:
        return False


def _hy_pick_hls(rid, stream):
    """挑分片真活的 HLS 线，好节点优先，记住好节点，返回 (url, text)。

    列表只有 1-3 个分片，轮询慢就断供；并行验触发风控全灭，只能串行、好节点排第一。
    """
    cands = _hy_hls_candidates(stream)[:2]
    hit = _HY_NODE_CACHE.get(rid)
    if hit and time.time() - hit[0] < 120:
        cands.sort(key=lambda u: 0 if urllib.parse.urlparse(u).netloc
                   == hit[1] else 1)
    for u in cands:
        try:
            status, body = _hy_fetch(u, timeout=4)
            text = body.decode("utf-8", "ignore")
            if status == 200 and "#EXTM3U" in text and ".ts" in text \
                    and _hy_seg_ok(u, text):
                _HY_NODE_CACHE[rid] = (
                    time.time(), urllib.parse.urlparse(u).netloc)
                return u, text
        except Exception:
            continue
    return "", ""


_HY_FLV_GOOD = {}       # rid -> (time, netloc) FLV 好节点，记 120 秒


def _hy_flv_ordered(rid, stream):
    """多节点候选：好节点（120 秒内）排第一，其余 AL 优先、原节点次之。

    旧走法钉死 AL，AL 没货的房间源一就死（女神2 家里实测 AL 全
    403、原节点 hs 能连）；探针实测多节点预缓冲比 AL 单节点快。
    """
    cands = _hy_flv_candidates(stream)
    hit = _HY_FLV_GOOD.get(rid)
    if hit and time.time() - hit[0] < 120:
        cands.sort(key=lambda u: 0 if urllib.parse.urlparse(u).netloc
                   == hit[1] else 1)
    return cands


def _hy_open_flv(url, timeout=8):
    """打开候选节点并读首包；不是 FLV 头就当这个节点没货，换下一。"""
    req = urllib.request.Request(
        url, headers={"User-Agent": _HY_UA,
                      "Referer": "https://www.huya.com/"})
    resp = urllib.request.urlopen(req, timeout=timeout)
    try:
        first = resp.read(65536)
    except Exception:
        resp.close()
        raise
    if not first or first[:3] != b"FLV":
        resp.close()
        raise ValueError("not flv head")
    return resp, first


def _hy_flv_first_codec(first):
    """看首包里第一个视频 tag 的编码，认不出回空。

    39 版无画换节点用：同房 AL 节点可能给 HEVC、原节点给
    AVC（女神系列就是这样，AL 连得上却出不了画、女神2 的
    AL 直接 403 反而落到 AVC 能播）。首包 64KB 里一般已有
    序列头，够认编码，不必等关键帧。
    """
    if not first or first[:3] != b"FLV" or len(first) < 13:
        return ""
    pos = 13
    while pos + 11 <= len(first):
        t = first[pos]
        size = int.from_bytes(first[pos + 1:pos + 4], "big")
        if t not in (8, 9, 18) or size > 10485760:
            return ""
        if pos + 11 + size > len(first):
            return ""
        if t == 9 and size > 0:
            return _hy_video_kind(first[pos + 11:pos + 11 + size])[0]
        pos += 11 + size + 4
    return ""


def _hy_resolve(rid, host):
    """点台现签：回多节点候选第一条（好节点优先，其余 AL 优先）。

    只作有没有 FLV 线的判断，真正逐节点试连在 _hy_flv_producer：
    某节点 403/404/拉不到 FLV 头立刻换接口原节点，全灭强制重签
    再试一轮。取址失败回空，handler 自动跳 metshop 中转。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        return ""
    cands = _hy_flv_ordered(rid, _hy_api_stream(rid))
    return cands[0] if cands else ""


_HY_SEG_URL = {}
_HY_SEG_DATA = {}


def _hy_seg_prefetch(key, url):
    try:
        status, body = _hy_fetch(url, timeout=6, limit=8388608)
        if status == 200 and body:
            _HY_SEG_DATA[key] = (time.time(), body)
    except Exception:
        pass


def _hy_seg_serve(rid, name):
    """分片本地缓存：列表一出就预取，播放器来拿时已在本地。

    分片窗口只有几秒，播放器直拉上游常 404；本地预取抢在过期前。
    """
    key = (rid, name)
    for _ in range(30):
        hit = _HY_SEG_DATA.get(key)
        if hit:
            return hit[1]
        url = _HY_SEG_URL.get(key)
        if not url:
            return b""
        time.sleep(0.2)
    url = _HY_SEG_URL.get(key)
    if url:
        _hy_seg_prefetch(key, url)
        hit = _HY_SEG_DATA.get(key)
        if hit:
            return hit[1]
    return b""


def _hy_hls_playlist(rid, host="127.0.0.1:18977"):
    """本地代理 HLS 播放列表：现取签名列表，分片改本地缓存地址并预取。

    签名过期（403）时强制刷新接口再取一次，避免播一半断流。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        return ""
    for force in (False, True):
        stream = _hy_api_stream(rid, force=force)
        u, text = _hy_pick_hls(rid, stream)
        if u:
            out = []
            for line in text.splitlines():
                s = line.strip()
                if s and not s.startswith("#"):
                    full = urllib.parse.urljoin(u, s)
                    name = urllib.parse.urlparse(full).path.rsplit("/", 1)[-1]
                    key = (rid, name)
                    if _HY_SEG_URL.get(key) != full:
                        _HY_SEG_URL[key] = full
                        _mg_threading.Thread(
                            target=_hy_seg_prefetch, args=(key, full),
                            daemon=True).start()
                    out.append("http://%s/hseg/%s/%s" % (host, rid, name))
                elif 'URI="' in s:
                    pre, _, rest = s.partition('URI="')
                    uri, _, post = rest.partition('"')
                    out.append(pre + 'URI="'
                               + urllib.parse.urljoin(u, uri) + '"' + post)
                else:
                    out.append(line)
            # 清理旧分片缓存，只留最近的
            now = time.time()
            for k in [k for k, v in _HY_SEG_DATA.items()
                      if now - v[0] > 120]:
                _HY_SEG_DATA.pop(k, None)
                _HY_SEG_URL.pop(k, None)
            return "\n".join(out) + "\n"
    return ""


import queue as _hy_queue
import struct as _hy_struct


def _hy_amf_num(data, key):
    pos = data.find(key.encode())
    if pos < 0:
        return None
    q = pos + len(key)
    if q + 9 <= len(data) and data[q] == 0:
        try:
            return _hy_struct.unpack('>d', data[q + 1:q + 9])[0]
        except Exception:
            return None
    return None


def _hy_video_kind(body):
    """返回(编码名, 是否序列头, 是否关键帧, 序列头标识)。"""
    if not body:
        return ('未知', False, False, None)
    b0 = body[0]
    if b0 & 0x80:  # 增强型 RTMP：fourcc 在 body[1:5]
        frame = (b0 >> 4) & 0x07
        packet = b0 & 0x0F
        fourcc = body[1:5].decode('ascii', 'ignore') \
            if len(body) >= 5 else ''
        codec = {'avc1': 'AVC/H264', 'hvc1': 'HEVC/H265',
                 'hev1': 'HEVC/H265', 'av01': 'AV1'}.get(
                     fourcc, fourcc or '增强编码')
        return (codec, packet == 0, frame == 1 and packet != 0,
                (fourcc, bytes(body)))
    frame = b0 >> 4
    cid = b0 & 0x0F
    codec = {7: 'AVC/H264', 12: 'HEVC/H265', 13: 'AV1'}.get(
        cid, '编码%d' % cid)
    is_seq = cid in (7, 12, 13) and len(body) > 1 and body[1] == 0
    return (codec, is_seq, frame == 1 and not is_seq, (cid, bytes(body)))


def _hy_is_audio_seq(body):
    return len(body) > 1 and body[0] == 0xAF and body[1] == 0


class _HyFlvSplicer(object):
    """FLV tag 级拼接：统一水位治回退 + 时间轴断裂重置。

    虎牙每条连接先突发几秒再被 CDN 断开，重连起点倒退约 4.8 秒；
    统一水位只放行大于上一段最大水位的 tag，宁可跳小段不回退。
    同房不同节点可能给不同编码/分辨率、时间轴差几分钟（女神
    AL 给 HEVC、hs 给 AVC，差约 4 分钟），旧拼接把它们当同一条
    流，水位被远未来时间戳污染、关键帧全被跳。73 版：新段首
    媒体 tag 与水位差超过 15 秒、或编码/分辨率/序列头变化，
    判定断裂重置——清 last_in、重发序列头、丢到下一关键帧
    再出、输出时间戳接上一段末尾 +40ms。异常时间戳 tag
    丢弃且不更新水位。
    74 版修花屏：66/72 版统一水位没花屏，水位是上一段的
    最大值、整段冻结；73 版改成每发一个 tag 就推进水位，
    音视频同时间戳或音频抢先时，后面的视频帧被当已播丢
    掉，参考帧缺失解出来花屏。74 恢复段冻结水位（本段
    最后见到的时间戳只在下一段才当水位），并去掉重置时
    往流中间重发 FLV 头（播放器会当坏 tag 重同步丢帧）。
    首段等关键帧再出，段切换不另等——66 版重叠跳过后
    参考链连续，不需要每段等关键帧冻画面。
    75 版合并拼接探针 06 走法：新段起点跳过上一段末尾
    形成时间空洞时，P 帧丢到下一关键帧再出（空洞后参考
    帧缺失、P 帧照放会花屏）；PreviousTagSize 校验降级，
    不过只丢坏 tag / 逐字节重同步，不整段作废制造空洞。
    38 版按回退探针统一水位修法补单调：水位只升不降，
    重连短突发没追上水位就断时不把水位拉低，免得下一
    段误判空洞重排时间轴、已播内容重复放行回退。
    47 版治重置回退：探针实测段落后水位约 4 秒、整段
    零放行，连着 3 段零放行旧逻辑就强制重置——清掉
    水位后从落后几秒的关键帧重新出画，画面重复回退。
    改：零放行、签名过期、钉住节点连死、换节点都不再
    强制重置，水位继续挡已播内容，重连起点随时间推进
    自然追上水位；只有编码/序列头变化、时间轴差超
    15 秒这种真断裂才重置。分辨率变化单独不重置
    （真变分辨率序列头必变，靠序列头判定）。
    """

    BREAK_MS = 15000
    _HEAD = b'FLV\x01\x05\x00\x00\x00\x09\x00\x00\x00\x00'

    def __init__(self):
        self.buf = bytearray()
        self.header_done = False
        self.flv_head = self._HEAD
        self.sent_any = False
        self.offset = None          # out_ts = in_ts + offset
        self.last_in = {}           # 上一段各类型最后 in_ts（段冻结水位）
        self.seg_last_in = {}       # 本段各类型最后见到的 in_ts
        self.last_out = {}          # 各类型最后 out_ts
        self.seg_media_seen = False
        self.seg_prev_ts = None
        self.seg_in_media = 0       # 本段见到的媒体 tag 数
        self.seg_max_in = None      # 本段最大 in_ts（判落后水位）
        self.anomaly_run = 0
        self.pending_seq = {}
        self.emitted_seq = {}
        self.need_key = False
        self.wait_key = True        # 只首段等关键帧再出
        self.reset_base = 0
        self.force_next = False
        self.out_tags = 0
        self.media_out = 0
        self.key_out = 0
        self.resets = 0
        self.gaps = 0
        self.pts_bad = 0
        self.res = ''

    def new_segment(self):
        # 66/72 口径：上一段最后见到的时间戳成为本段冻结
        # 水位，整段不推进，音视频同时间戳/交错都不误丢。
        # 38 版补单调：水位只升不降。重连段起点倒退约
        # 4.8 秒，短突发没追上水位就断时，整段 tag 全被
        # 跳过、seg_last_in 低于已播水位；旧写法直接覆盖
        # last_in 把水位拉低，下一段起点高于被拉低的水位
        # 就被误判时间空洞、重排 offset，已播内容换新
        # 时间戳重复放行，就是回退。合并取每类最大值，
        # 短段追不上只等下一段起点自然推进，不回退。
        # 断裂重置时 last_in 已清空，合并结果仍是新时间轴
        # 的水位，不受影响。
        for t, v in self.seg_last_in.items():
            if v > self.last_in.get(t, -1):
                self.last_in[t] = v
        self.seg_last_in = {}
        self.buf = bytearray()
        self.header_done = False
        self.seg_media_seen = False
        self.seg_prev_ts = None
        self.seg_in_media = 0
        self.seg_max_in = None
        self.anomaly_run = 0
        self.pending_seq = {}

    def force_reset(self):
        """换节点时调用：下一段首媒体 tag 触发断裂重置。"""
        self.force_next = True

    def _emit(self, out, tag):
        out.append(bytes(tag))
        self.out_tags += 1

    def _begin_reset(self):
        self.resets += 1
        self.reset_base = max(self.last_out.values()) + 40 \
            if self.last_out else 0
        self.last_in = {}
        self.seg_last_in = {}
        self.last_out = {}
        self.need_key = True
        self.wait_key = False
        self.emitted_seq = {}

    def _emit_pending_seq(self, out, out_ts):
        for t in sorted(self.pending_seq):
            key, tag = self.pending_seq[t]
            tag = bytearray(tag)
            self._rewrite(tag, out_ts)
            self._emit(out, tag)
            self.emitted_seq[t] = key
        self.pending_seq = {}

    def feed(self, data):
        """喂入上游字节，返回可输出的完整 tag 字节列表。"""
        self.buf += data
        out = []
        if not self.header_done:
            if len(self.buf) < 13:
                return out
            if self.buf[:3] != b'FLV':
                raise ValueError('not flv')
            self.flv_head = bytes(self.buf[:13])
            del self.buf[:13]
            self.header_done = True
            if not self.sent_any and not self.need_key:
                self._emit(out, self.flv_head)
        while len(self.buf) >= 11:
            t = self.buf[0]
            size = int.from_bytes(self.buf[1:4], 'big')
            if t not in (8, 9, 18) or size > 10485760:
                # 校验降级：逐字节找下一个 tag 头重同步，
                # 不整段作废（整段作废人为制造空洞花屏）
                del self.buf[0]
                self.pts_bad += 1
                continue
            total = 11 + size + 4
            if len(self.buf) < total:
                break
            tag = bytearray(self.buf[:total])
            del self.buf[:total]
            if int.from_bytes(tag[-4:], 'big') != 11 + size:
                # 校验降级：只丢这个坏 tag，后续 tag 继续拼
                self.pts_bad += 1
                continue
            ts = int.from_bytes(tag[4:7], 'big') | (tag[7] << 24)
            body = bytes(tag[11:11 + size])
            if t == 18:
                w = _hy_amf_num(body, 'width')
                h = _hy_amf_num(body, 'height')
                if w and h:
                    # 47 版：分辨率变化单独不重置。真变分辨率
                    # 序列头（SPS）必变，靠序列头判定断裂；
                    # 只看 metadata 宽高就重置，会清掉水位
                    # 从落后关键帧出画、画面重复回退
                    self.res = '%dx%d' % (int(w), int(h))
                if not self.sent_any:
                    self._rewrite(tag, 0)
                    self._emit(out, tag)
                continue
            _codec, vseq, is_key, seq_key = _hy_video_kind(body) \
                if t == 9 else ('', False, False, None)
            is_seq = vseq or (t == 8 and _hy_is_audio_seq(body))
            if is_seq:
                key = seq_key if t == 9 else ('aac', body)
                changed = self.emitted_seq.get(t) not in (None, key)
                self.pending_seq[t] = (key, bytes(tag))
                if changed and self.sent_any and not self.need_key:
                    self._begin_reset()
                continue
            # 段内异常跳变先丢，不更新水位和段内基准；连续 30 个
            # 才当新时间轴重置，单个异常大时间戳污染不了水位
            if self.seg_prev_ts is not None and \
                    abs(ts - self.seg_prev_ts) > self.BREAK_MS:
                self.anomaly_run += 1
                if self.anomaly_run >= 30 and self.sent_any \
                        and not self.need_key:
                    self._begin_reset()
                    self.anomaly_run = 0
                    self.seg_prev_ts = ts
                else:
                    continue
            else:
                self.anomaly_run = 0
                self.seg_prev_ts = ts
            self.seg_in_media += 1
            if self.seg_max_in is None or ts > self.seg_max_in:
                self.seg_max_in = ts
            if not self.seg_media_seen:
                self.seg_media_seen = True
                prev_max = max(self.last_in.values()) \
                    if self.last_in else None
                seq_changed = any(
                    self.emitted_seq.get(st) not in (None, key)
                    for st, (key, _tag) in self.pending_seq.items())
                if self.sent_any and not self.need_key and (
                        self.force_next or seq_changed or
                        (prev_max is not None and
                         abs(ts - prev_max) > self.BREAK_MS)):
                    self._begin_reset()
                elif not self.sent_any:
                    self.offset = -ts
                elif prev_max is not None and ts > prev_max \
                        and not self.need_key:
                    # 时间空洞：新段起点跳过上一段末尾，中间
                    # 参考帧缺失。空洞后 P 帧丢到下一关键帧
                    # 再出、关键帧时间戳接上一段末尾；首 tag
                    # 就是关键帧则偏移合上空洞直接接
                    self.gaps += 1
                    if not (t == 9 and is_key):
                        self.reset_base = \
                            max(self.last_out.values()) + 40 \
                            if self.last_out else 0
                        self.need_key = True
                    else:
                        self.offset = \
                            max(self.last_out.values()) + 40 - ts
                self.force_next = False
            if self.need_key:
                if not (t == 9 and is_key):
                    continue            # 重置后丢到下一关键帧再出
                # 不往流中间重发 FLV 头：播放器会当坏 tag
                # 重同步丢帧花屏，只重发序列头 + 关键帧
                self._emit_pending_seq(out, self.reset_base)
                self.offset = self.reset_base - ts
                self.need_key = False
            if self.wait_key:
                # 只首段：关键帧之前的 P 帧和音频丢弃，
                # 出画从关键帧起，不带花屏帧
                if not (t == 9 and is_key):
                    continue
                self.wait_key = False
                self.offset = -ts
            if self.pending_seq:
                if not self.sent_any or any(
                        self.emitted_seq.get(st) != key
                        for st, (key, _tag)
                        in self.pending_seq.items()):
                    self._emit_pending_seq(
                        out, max(0, ts + (self.offset or 0)))
                else:
                    self.pending_seq = {}
            # 统一水位（66/72 口径）：只放行大于上一段最大
            # 水位的 tag，水位整段冻结不随放行推进——73 版
            # 随发随推进会把同时间戳/交错的视频帧误丢花屏。
            # 本段最后见到的时间戳记 seg_last_in，下一段才
            # 成为水位；段内时间戳偶有倒退也只记最大值，
            # 不让水位被单个倒退 tag 拉低（38 版单调水位）
            if ts > self.seg_last_in.get(t, -1):
                self.seg_last_in[t] = ts
            prev_max = max(self.last_in.values()) if self.last_in else -1
            if ts <= prev_max:
                continue                # 已发过的内容，跳过
            out_ts = ts + self.offset
            if out_ts <= self.last_out.get(t, -1):
                continue                # 单调护栏
            self.last_out[t] = out_ts
            self.sent_any = True
            self.media_out += 1
            if is_key:
                self.key_out += 1
            self._rewrite(tag, out_ts)
            self._emit(out, tag)
        return out

    @staticmethod
    def _rewrite(tag, out_ts):
        out_ts = max(0, int(out_ts)) & 0xFFFFFFFF
        tag[4:7] = (out_ts & 0xFFFFFF).to_bytes(3, 'big')
        tag[7] = (out_ts >> 24) & 0xFF


def _hy_abort_resp(resp):
    """看门狗掐段：shutdown 唤醒阻塞中的 read，再 close。"""
    try:
        sock = resp.fp.raw._sock
        sock.shutdown(socket.SHUT_RDWR)
    except Exception:
        pass
    try:
        resp.close()
    except Exception:
        pass


def _hy_flv_producer(rid, q, stop, queued):
    """后台拉上游 FLV 拼接续流，tag 进队列；断流自动重连。

    多节点选线：候选好节点优先、其余 AL 优先原节点次之；同
    会话钉住首个连上的候选节点重连，不在不同编码/时间轴的
    节点间来回切；钉住节点连死 3 次才许换，换时拼接器强制
    重置。一轮全灭强制重签再试一轮。每请求一个生产者。
    75 版重连快速路：已钉住就同 URL 直连重连，不取接口、
    不读 64KB 验首包，缩短段间空档；403/404（签名过期）
    才解钉走多节点重签。
    42 版看门狗：播放中一段 6 秒没放行媒体 tag（水位落后
    整段被跳、空洞等关键帧、上游假活不出数据）就掐段重连，
    不等 8 个空段；连续 3 个零产出段解钉换节点重置；已出
    画后不再 5 轮失败就关流，持续重签换节点退避重试（起播
    前仍 5 轮放弃跳中转）；段中途异常保留已产出增量，不把
    出过数据的段误判空段。旧逻辑连接没断却长时间不出数据，
    电视缓冲耗尽自动换台，代码还没来得及自救。
    39 版无画换节点：旧逻辑只在连不上时换节点，首选节点
    连得上但出不了画（女神系列 AL 给 HEVC、关键帧迟迟
    不来）就被钉死，预缓冲不足又跳回同一条流的中转，
    源一放不出来。改：出画前逐个候选试，HEVC/AV1 先
    让给 AVC 候选（全是 HEVC 才用它），一段没放行关键
    帧就记坏节点换下一候选，不钉、不记好节点；出画后
    仍钉住重连，段间重叠跳过不误判换节点。
    47 版：零放行/签名过期/节点连死/换节点不再强制
    重置拼接器。探针实测重连段落后水位约 4 秒整段零
    放行，连 3 段旧逻辑就重置清掉水位、从旧关键帧
    出画重复回退。落后水位的段保留钉住重连，起点随
    时间推进自然追上；真断裂（编码变、时间轴差超
    15 秒）拼接器自己会重置，不用生产者抢先清水位。
    """
    splicer = _HyFlvSplicer()
    fails = 0
    empty_segs = 0
    pinned_host = None
    pinned_url = None
    pinned_fails = 0
    bad_hosts = set()   # 本会话出画前试过没关键帧的节点

    def put(item):
        q.put(item)
        queued[0] += len(item) if item else 0
        while queued[0] > 16777216 and not stop.is_set():
            time.sleep(0.2)             # 背压：队列超 16MB 暂停拉取

    def run_segment(resp, first):
        media_before = splicer.media_out
        key_before = splicer.key_out
        splicer.new_segment()
        # 本段冻结水位：段末最大 in_ts 还没追上它，就是
        # 落后水位零放行，不是节点没货
        wm = max(splicer.last_in.values()) if splicer.last_in else None
        progress = [time.time(), splicer.media_out]
        done = _mg_threading.Event()

        def watchdog():
            # 6 秒没放行媒体 tag 就掐段：水位整段被跳、空洞
            # 等关键帧、上游假活时连接不断也不出数据，旧逻辑
            # 要等 8 个空段，电视先缓冲耗尽自动换台
            while not done.wait(0.5):
                if stop.is_set():
                    return
                if time.time() - progress[0] > 6:
                    _hy_abort_resp(resp)
                    return

        _mg_threading.Thread(target=watchdog, daemon=True).start()
        try:
            if first:
                for tag in splicer.feed(first):
                    put(tag)
            while not stop.is_set():
                data = resp.read(65536)
                if not data:
                    break
                for tag in splicer.feed(data):
                    put(tag)
                    if stop.is_set():
                        break
                if splicer.media_out != progress[1]:
                    progress[0] = time.time()
                    progress[1] = splicer.media_out
        except Exception:
            pass    # 中途异常保留已产出增量，不误判空段
        finally:
            done.set()
        lag = None
        if wm is not None and splicer.seg_max_in is not None:
            lag = wm - splicer.seg_max_in
        return (splicer.media_out - media_before,
                splicer.key_out - key_before,
                splicer.seg_in_media, lag)

    def note_empty(produced, seg_in=0, lag=None):
        # 47 版：零放行不再强制重置。段里有媒体但全被
        # 水位挡下（落后水位，探针实测约 4 秒），保留
        # 钉住重连——重连起点随时间推进，几秒就追上
        # 水位；旧逻辑连 3 段零放行就重置清水位，从
        # 落后关键帧出画，画面重复回退。落后超 8 秒
        # 才解钉试别的节点（仍不重置，别的节点时间轴
        # 真断裂拼接器自己判定）。一段媒体都没有才算
        # 节点没货，连 3 段解钉换节点，同样不重置。
        nonlocal empty_segs, pinned_host, pinned_url, pinned_fails
        if produced:
            empty_segs = 0
            return False
        if seg_in > 0 and lag is not None and 0 < lag <= 8000:
            empty_segs = 0
            return False
        empty_segs += 1
        if empty_segs >= 3:
            empty_segs = 0
            pinned_host = None
            pinned_url = None
            pinned_fails = 0
            return True
        return False

    try:
        while not stop.is_set() and (fails < 5 or splicer.key_out > 0):
            got = False
            # 快速路：已钉住就同 URL 直连，不取接口、不验首包
            if pinned_url:
                try:
                    req = urllib.request.Request(
                        pinned_url,
                        headers={"User-Agent": _HY_UA,
                                 "Referer": "https://www.huya.com/"})
                    resp = urllib.request.urlopen(req, timeout=8)
                except Exception as exc:
                    # 47 版：签名过期/节点连死只解钉重签，
                    # 不重置拼接器——水位留着挡已播内容，
                    # 重置清掉水位会从旧关键帧出画回退
                    if getattr(exc, 'code', None) in (403, 404):
                        pinned_url = None
                        pinned_host = None
                        pinned_fails = 0
                    else:
                        pinned_fails += 1
                        if pinned_fails >= 3:
                            pinned_url = None
                            pinned_host = None
                            pinned_fails = 0
                    fails += 1
                    if not stop.is_set():
                        time.sleep(min(0.3 + 0.3 * fails, 3))
                    continue
                got = True
                pinned_fails = 0
                try:
                    media_delta, _key_delta, seg_in, lag = \
                        run_segment(resp, b'')
                finally:
                    try:
                        resp.close()
                    except Exception:
                        pass
                if media_delta > 0:
                    _HY_FLV_GOOD[rid] = (time.time(), pinned_host)
                if note_empty(media_delta > 0, seg_in, lag):
                    got = False
                fails = 0 if got else fails + 1
                if not stop.is_set():
                    time.sleep(min(0.3 + 0.3 * fails, 3))
                continue
            # 一轮：缓存签名试全部候选，全灭再强制重签试一轮
            for force in (False, True):
                if got or stop.is_set():
                    break
                cands = _hy_flv_ordered(
                    rid, _hy_api_stream(rid, force=force))
                if pinned_host:
                    pinned = [u for u in cands
                              if urllib.parse.urlparse(u).netloc
                              == pinned_host]
                    if not pinned and cands:
                        p = urllib.parse.urlparse(cands[0])
                        pinned = ['https://%s%s%s' % (
                            pinned_host, p.path,
                            ('?' + p.query) if p.query else '')]
                    cands = pinned
                elif splicer.key_out == 0:
                    cands = [u for u in cands
                             if urllib.parse.urlparse(u).netloc
                             not in bad_hosts]
                trial = list(cands)
                deferred = []   # 出画前让给 AVC 的 HEVC/AV1 候选
                idx = 0
                while not stop.is_set():
                    if idx >= len(trial):
                        if not deferred:
                            break
                        trial, deferred, idx = deferred, [], 0
                    url = trial[idx]
                    idx += 1
                    host = urllib.parse.urlparse(url).netloc
                    if splicer.key_out == 0 and host in bad_hosts:
                        continue
                    try:
                        resp, first = _hy_open_flv(url)
                    except Exception:
                        if pinned_host == host:
                            pinned_fails += 1
                        continue        # 这个节点没货，换下一
                    if splicer.key_out == 0 and not pinned_host:
                        codec = _hy_flv_first_codec(first)
                        rest = trial[idx:] + deferred
                        if codec in ("HEVC/H265", "AV1") and any(
                                urllib.parse.urlparse(u).netloc
                                not in bad_hosts
                                and urllib.parse.urlparse(u).netloc
                                != host for u in rest):
                            # 连得上但大概率出不了画，先试 AVC
                            # 候选；AVC 全灭再回来用这条
                            try:
                                resp.close()
                            except Exception:
                                pass
                            deferred.append(url)
                            continue
                    # 47 版：换节点不抢先重置。编码/序列头
                    # 变、时间轴差超 15 秒拼接器自己判定
                    # 断裂；同时间轴换节点水位照常挡已播
                    # 内容，不从旧关键帧重复出画
                    try:
                        media_delta, key_delta, seg_in, lag = \
                            run_segment(resp, first)
                    finally:
                        try:
                            resp.close()
                        except Exception:
                            pass
                    if splicer.key_out == 0 and key_delta == 0 \
                            and not pinned_host:
                        # 一段没关键帧：记坏节点换下一候选，
                        # 不钉、不记好节点（旧逻辑只看头和
                        # metadata 就算产出，钉死无画节点）
                        bad_hosts.add(host)
                        hit = _HY_FLV_GOOD.get(rid)
                        if hit and hit[1] == host:
                            _HY_FLV_GOOD.pop(rid, None)
                        # 还没出画：清掉坏节点污染的水位，
                        # 不影响已播内容（还没播出任何画）
                        splicer.force_reset()
                        continue
                    _HY_FLV_GOOD[rid] = (time.time(), host)
                    pinned_host = host
                    pinned_url = url
                    pinned_fails = 0
                    got = True
                    if note_empty(media_delta > 0, seg_in, lag):
                        got = False
                    break               # 本段已用这个节点
            if pinned_host and pinned_fails >= 3:
                # 钉住的节点连死 3 次才许换；47 版换节点
                # 不重置拼接器，水位留着挡已播内容
                pinned_host = None
                pinned_url = None
                pinned_fails = 0
            if got:
                fails = 0
            else:
                fails += 1
            if not stop.is_set():
                time.sleep(min(0.3 + 0.3 * fails, 3))
    finally:
        q.put(None)


def _hy_flv_proxy(handler, rid):
    """本地 FLV 代理拼接：预缓冲后出流，上游断流后台重连续写。

    裸拼接时间戳倒退约 4.8 秒播放器必卡；拼接器做 tag 级
    重叠跳过、时间戳重写与断裂重置。75 版预缓冲等首个
    关键帧 + 512KB 或 3 秒上限先到为准出流（73/74 版
    256KB / 2 秒垫子太薄供货跟不上缓冲，旧版攒 1MB /
    等 6 秒电视等不及自动换源）；不足 64KB 跳中转线。
    39 版：3 秒内没关键帧不硬发只有头/metadata 的无画
    流，再等最多 4 秒让生产者换节点出画；仍无关键帧
    才跳中转。已出关键帧的起播口径不变，不拖慢好台。
    """
    rid = (rid or "").strip()
    if not rid.isdigit():
        handler.send_response(404)
        handler.end_headers()
        return
    url = _hy_resolve(rid, "")
    if not url:
        handler.send_response(302)
        handler.send_header("Location", _hy_fallback(rid))
        handler.end_headers()
        return
    q = _hy_queue.Queue()
    stop = _mg_threading.Event()
    queued = [0]
    _mg_threading.Thread(target=_hy_flv_producer,
                         args=(rid, q, stop, queued),
                         daemon=True).start()
    # 预缓冲：等到首个关键帧且攒够 512KB，或等满 3 秒，
    # 先到为准出流；上游全死/不足 64KB 则跳中转
    pre = []
    pre_bytes = 0
    has_key = False
    deadline = time.time() + 3
    hard_deadline = deadline + 4
    ended = False
    while time.time() < hard_deadline:
        if has_key and (pre_bytes >= 524288
                        or (time.time() >= deadline
                            and pre_bytes >= 65536)):
            break
        wait_until = hard_deadline if not has_key else deadline
        try:
            item = q.get(
                timeout=max(0.1, wait_until - time.time()))
        except Exception:
            break
        if item is None:
            ended = True
            break
        pre.append(item)
        pre_bytes += len(item)
        if not has_key and len(item) > 11 and item[0] == 9:
            has_key = _hy_video_kind(item[11:])[2]
    if pre_bytes < 65536 or not has_key:
        stop.set()
        handler.send_response(302)
        handler.send_header("Location", _hy_fallback(rid))
        handler.send_header("Cache-Control", "no-cache, no-store")
        handler.end_headers()
        return
    handler.send_response(200)
    handler.send_header("Content-Type", "video/x-flv")
    handler.send_header("Cache-Control", "no-cache, no-store")
    handler.end_headers()
    try:
        for item in pre:
            handler.wfile.write(item)
            queued[0] -= len(item)
        handler.wfile.flush()
        while not ended:
            item = q.get()
            if item is None:
                break
            handler.wfile.write(item)
            queued[0] -= len(item)
            # 排空队列里现成的 tag 一起写，减少 flush 次数
            while True:
                try:
                    item = q.get_nowait()
                except Exception:
                    break
                if item is None:
                    ended = True
                    break
                handler.wfile.write(item)
                queued[0] -= len(item)
            handler.wfile.flush()
    except Exception:
        pass                            # 播放器断开，停生产者
    finally:
        stop.set()


def _hy_fallback(rid):
    rid = (rid or "").strip()
    if rid.isdigit():
        return "https://live.metshop.top/huya/" + rid
    return ""


# ---- 调度主页接口（只认这六口，内部 _hy_* 名字不动）----
def relay_room(url):
    m = _HY_RELAY_RE.search(url or "")
    return m.group(1) if m else ""


def resolve(rid, host):
    return _hy_resolve(rid, host)


def fallback(rid):
    return _hy_fallback(rid)


def flv_proxy(handler, rid):
    return _hy_flv_proxy(handler, rid)


def seg_serve(rid, name):
    return _hy_seg_serve(rid, name)


def hls_playlist(rid, host="127.0.0.1:18977"):
    return _hy_hls_playlist(rid, host)
