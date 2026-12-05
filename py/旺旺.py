# 旺旺 v1.5 · 2026-11-15 集数正序版（原名柠檬，站方原名旺旺影视）
# -*- coding: utf-8 -*-
"""
旺旺 (原柠檬/Nmvod) TVBox Python 爬虫 (type=3)
站点: https://vip.wwgz.cn:5200

这是 vip.json 里 csp_Nmvod 那个 jar 蜘蛛的 py 复刻版。
那个站没有 MacCMS 采集接口 (api.php 被别的程序占着, 返回
"Api 调试模式已关闭"), jar 本来就是靠抓网页干活的, 这个 py 同理:
  - 分类/列表: /index.php?m=vod-list-id-<分类>-pg-<页>-....html
  - 详情:     /vod-detail-id-<id>.html  解析简介和分集链接
  - 播放:     分集页 /vod-play-id-<id>-src-<源>-num-<集>.html 里
              有一行 mac_url='第01集$....m3u8#第02集$....m3u8'
              py 把对应集的 m3u8 抠出来 parse=0 直播。
  - 搜索:     POST /index.php?m=vod-search (wd=关键词)
              注意: 2026-11-13 实测站点自己的搜索模板文件缺失,
              搜索页返回"缺少文件", 站方修好前 jar 和 py 的搜索
              都用不了, 这不是 py 的问题。

请求必须带 jar 里那个手机 UA, 否则站点给的是缺模板的 PC 页。
协议/域名变了只改下面 CONFIG 即可。
"""
import json
import re
import sys
import urllib.parse
import urllib.request

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:  # 本地调试时没有 TVBox 环境
    class BaseSpider(object):
        def log(self, msg):
            print(msg)

# ================= CONFIG: 协议变了只改这里 =================
CONFIG = {
    'host': 'https://vip.wwgz.cn:5200',
}
UA = ('Mozilla/5.0 (Linux; Android 11; M2007J3SC Build/RKQ1.200826.002; wv) '
      'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 '
      'Chrome/77.0.3865.120 MQQBrowser/6.2 TBS/045714 Mobile Safari/537.36')
HEADER = {'User-Agent': UA, 'Referer': CONFIG['host'] + '/'}

CLASSES = [
    ('1', '电影'), ('2', '连续剧'), ('3', '综艺'), ('4', '动漫'),
    ('26', '短剧'), ('20', '小姐姐'), ('31', '音乐'),
]
# ===========================================================



# ================= 自检(分类版) =================
import socket as _jc_socket
import threading as _jc_threading
from urllib.parse import urlparse as _jc_urlparse

_JC = {"done": False, "started": False, "lines": []}
_JC_LOCK = _jc_threading.Lock()


def _jc_texts():
    return _JC["lines"] if _JC["done"] else ["正在检测, 等几秒退出重进来看"]


def _jc_cards():
    return [{"vod_id": "jc%d" % i, "vod_name": t, "vod_pic": "",
             "vod_remarks": "检测", "vod_content": t}
            for i, t in enumerate(_jc_texts())]


def _jc_run(sp, hosts):
    lines = []

    def add(t):
        lines.append(t)

    for h in hosts:
        if not h:
            continue
        try:
            u = _jc_urlparse(h)
            port = u.port or (443 if u.scheme == "https" else 80)
            s = _jc_socket.create_connection((u.hostname, port), timeout=6)
            s.close()
            add("✅ 域名连通: %s" % h)
        except Exception as e:
            add("❌ 域名连通: %s (%s)" % (h, str(e)[:60]))
    first_vod = None
    try:
        cls = sp.homeContent(False).get("class", [])
        real = [c for c in cls if str(c.get("type_id")) != "jc"]
        add("✅ 分类表: %d 个" % len(real) if real else "❌ 分类表: 空")
        if real:
            tid = str(real[0].get("type_id"))
            try:
                cat = sp.categoryContent(tid, "1", False, None)
                lst = cat.get("list", [])
                add("✅ 分类片单: 「%s」%d 条" % (real[0].get("type_name", tid), len(lst)) if lst else "❌ 分类片单: 「%s」0 条" % real[0].get("type_name", tid))
                if lst:
                    first_vod = lst[0]
            except Exception as e:
                add("❌ 分类片单: " + str(e)[:80])
    except Exception as e:
        add("❌ 分类表: " + str(e)[:80])
    if first_vod:
        try:
            det = sp.detailContent([first_vod.get("vod_id")]).get("list", [])
            if det and det[0].get("vod_play_url"):
                add("✅ 详情: 《%s》线路 %d 条" % (first_vod.get("vod_name", ""), len(str(det[0].get("vod_play_from", "")).split("$$$"))))
                fu = det[0].get("vod_play_url", "")
                ep = fu.split("#")[0]
                ep_id = ep.split("$", 1)[1] if "$" in ep else ""
                flag = str(det[0].get("vod_play_from", "")).split("$$$")[0]
                try:
                    pr = sp.playerContent(flag, ep_id, None)
                    u = pr.get("url") or ""
                    add("✅ 播放: 第一线取到地址" if u else "❌ 播放: 第一线没取到地址 " + str(pr.get("msg", ""))[:50])
                except Exception as e:
                    add("❌ 播放: " + str(e)[:80])
            else:
                add("❌ 详情: 《%s》打不开或没有线路" % first_vod.get("vod_name", ""))
        except Exception as e:
            add("❌ 详情: " + str(e)[:80])
    with _JC_LOCK:
        _JC["lines"] = lines
        _JC["done"] = True


def _jc_start(sp, hosts):
    with _JC_LOCK:
        if _JC["started"]:
            return
        _JC["started"] = True
    _jc_threading.Thread(target=_jc_run, args=(sp, hosts), daemon=True).start()


class Spider(BaseSpider):
    def getName(self):
        return '旺旺'

    def init(self, extend=''):
        pass

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return ('.m3u8' in u or '.mp4' in u or '.mkv' in u
                or '.ts' in u or '.flv' in u)

    def manualVideoCheck(self):
        return False

    # ---------- 基础请求 ----------
    # v1.4 提速: 全站请求走模块级长连接 (keep-alive)。jar 用 OkHttp
    # 连接池是热的, 旧版 urllib 每请求都重新 DNS+TCP+TLS 建连, 这站
    # 每次冷连接光握手+首字节就要 1.8~2.9 秒, 复用连接只要约 0.4 秒
    # (云端实测)。连接按域名缓存, 跨调用复用; 断线自动重连重试 1 次。
    # 不再先试运行时 base 的 fetch: 两条路径行为不一致、云端测不准,
    # 统一一条路径, 盒子和云端表现一致才好排查。
    _conns = {}
    _lock = None

    def _conn_for(self, parts):
        import http.client
        port = parts.port or (443 if parts.scheme == 'https' else 80)
        key = (parts.scheme, parts.hostname, port)
        conn = Spider._conns.get(key)
        if conn is None:
            cls = (http.client.HTTPSConnection
                   if parts.scheme == 'https' else http.client.HTTPConnection)
            conn = cls(parts.hostname, port, timeout=12)
            Spider._conns[key] = conn
        return key, conn

    def _fetch_once(self, url, data):
        parts = urllib.parse.urlparse(url)
        key, conn = self._conn_for(parts)
        path = parts.path or '/'
        if parts.query:
            path += '?' + parts.query
        headers = dict(HEADER)
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        try:
            conn.request('POST' if data is not None else 'GET',
                         path, body=data, headers=headers)
            resp = conn.getresponse()
            body = resp.read()
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            Spider._conns.pop(key, None)
            raise
        if resp.status in (301, 302, 303, 307, 308):
            loc = resp.getheader('Location')
            if loc:
                return self._fetch_text(
                    urllib.parse.urljoin(url, loc),
                    None if resp.status == 303 else data)
        return body.decode('utf-8', 'ignore')

    _ka_ok = True

    def _fetch_urllib(self, url, data):
        req = urllib.request.Request(url, data=data, headers=HEADER)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode('utf-8', 'ignore')

    def _fetch_text(self, url, data=None):
        import ssl
        import threading
        if Spider._ka_ok:
            if Spider._lock is None:
                Spider._lock = threading.Lock()
            try:
                with Spider._lock:
                    try:
                        return self._fetch_once(url, data)
                    except Exception:
                        # 连接可能已被服务器掐断 (这站常有), 换新连接再试
                        return self._fetch_once(url, data)
            except ssl.SSLError:
                # 环境里有代理等中间层时 http.client 直连会 SSL 报错,
                # 本会话禁用长连接, 后续全走 urllib 兜底保证可用
                Spider._ka_ok = False
            except Exception:
                pass  # 长连接两次都失败, 落到 urllib 兜底
        return self._fetch_urllib(url, data)

    def _parse_list(self, html):
        """解析 ul.resize_list 里的条目, 首页/列表/搜索页共用"""
        vods = []
        for chunk in re.findall(r'<li>(.*?)</li>', html, re.S):
            m = re.search(r'href="/vod-detail-id-(\d+)\.html"\s+title="([^"]*)"',
                          chunk)
            if not m:
                m = re.search(r'href="/vod-detail-id-(\d+)\.html"', chunk)
                if not m:
                    continue
                name = ''
            else:
                name = m.group(2)
            vid = m.group(1)
            pic = re.search(r'<img[^>]+src="([^"]+)"', chunk)
            tit = re.search(r'class="sTit">([^<]*)<', chunk)
            remarks = ''
            rem = re.search(r'class="sBottom"><span>(.*?)</span>', chunk, re.S)
            if rem:
                inner = rem.group(1)
                before = re.sub(r'<[^>]+>', '', inner.split('<em>')[0]).strip()
                em = re.search(r'<em>([^<]*)</em>', inner)
                remarks = before or (em.group(1) if em else '')
            vods.append({
                'vod_id': vid,
                'vod_name': name or (tit.group(1) if tit else ''),
                'vod_pic': pic.group(1) if pic else '',
                'vod_remarks': remarks,
            })
        return vods

    # ---------- 首页 ----------
    def homeContent(self, filter):
        try: _jc_start(self, [CONFIG['host']])
        except Exception: pass
        classes = [{'type_id': tid, 'type_name': name}
                   for tid, name in CLASSES]
        return {'class': [{'type_id': 'jc', 'type_name': '🔧检测'}] + classes, 'filters': {}}

    def homeVideoContent(self):
        try:
            html = self._fetch_text(CONFIG['host'] + '/')
            return {'list': self._parse_list(html)}
        except Exception as e:
            self.log('旺旺 homeVideo 失败: %s' % e)
            return {'list': []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        if str(tid or "").strip() == "jc":
            cards = _jc_cards()
            return {"page": 1, "pagecount": 1, "limit": len(cards), "total": len(cards), "list": cards}
        url = (CONFIG['host'] + '/index.php?m=vod-list-id-' + str(tid)
               + '-pg-' + str(pg)
               + '-order--by-time-class-0-year-0-letter--area--lang-.html')
        try:
            html = self._fetch_text(url)
        except Exception as e:
            self.log('旺旺 category 失败: %s' % e)
            return {'list': [], 'page': int(pg), 'pagecount': 1,
                    'limit': 0, 'total': 0}
        vods = self._parse_list(html)
        pagecount = 1
        m = re.search(r'href="/vod-list-id-[^"]*-pg-(\d+)-[^"]*"[^>]*>尾页', html)
        if m:
            pagecount = int(m.group(1))
        return {'list': vods, 'page': int(pg), 'pagecount': pagecount,
                'limit': len(vods), 'total': pagecount * max(len(vods), 1)}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        _f = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(_f).startswith("jc"):
            return {"list": [{"vod_id": str(_f), "vod_name": "检测", "vod_pic": "", "vod_content": "\n".join(_jc_texts()), "vod_play_from": "检测", "vod_play_url": "全文$jc0"}]}
        vid = str(ids[0])
        url = CONFIG['host'] + '/vod-detail-id-' + vid + '.html'
        try:
            html = self._fetch_text(url)
        except Exception as e:
            self.log('旺旺 detail 失败: %s' % e)
            return {'list': []}
        name = ''
        m = re.search(r'<h1 class="title"><a[^>]+title="([^"]*)"', html)
        if m:
            name = m.group(1)
        pic = ''
        m = re.search(r'class="page-hd"><a[^>]*><img src="([^"]+)"', html)
        if m:
            pic = m.group(1)

        def desc_of(label):
            m = re.search(r'<span>' + label + r':&nbsp;</span>(.*?)</div>',
                          html, re.S)
            if not m:
                return ''
            txt = re.sub(r'<[^>]+>', '', m.group(1))
            return txt.replace('&nbsp;', ' ').strip().strip('&')

        remarks = desc_of('状态')
        actor = desc_of('主演')
        director = desc_of('导演')
        year = desc_of('年代')
        content = ''
        m = re.search(r'<article class="detail-con">(.*?)</article>',
                      html, re.S)
        if m:
            p = re.search(r'<p>(.*?)</p>', m.group(1), re.S)
            if p:
                content = re.sub(r'<[^>]+>', '', p.group(1))
                content = content.replace('&nbsp;', ' ')
                content = re.sub(r'\s+', ' ', content).strip()
                content = re.sub(r'^简\s*介[：:]\s*', '', content)

        # 分集: 页面里每个源是一个 class="numList" 块, 顺序与
        # 线路标签 (线路③/线路②...) 一一对应; 块外有"立即播放"
        # 链接, 不能算作一集。
        tabs = re.findall(r'<li><a href="javascript:;">([^<]+)</a></li>',
                          html)
        play_from = []
        play_url = []
        blocks = re.findall(r'class="numList">(.*?)</div>', html, re.S)
        for i, block in enumerate(blocks):
            eps = []
            for href, txt in re.findall(
                    r'<a href="(/vod-play-id-[^"]+\.html)"[^>]*>([^<]*)</a>',
                    block):
                ep_name = txt.strip()
                if ep_name:
                    eps.append(ep_name + '$' + href)
            # v1.5: 站方详情页的分集是倒序给的 (最新集排最前), 按集名
            # 里的数字排成正序再交出去。集名与地址成对搬动, 地址里
            # 本来就带 -num-<集数>, 排序不会串集; 没数字的集名保持
            # 原来的相对顺序、排在最后。
            def _ep_key(item):
                nums = re.findall(r'\d+', item.split('$', 1)[0])
                return (0, tuple(int(n) for n in nums)) if nums else (1, ())
            eps.sort(key=_ep_key)
            if eps:
                play_from.append(tabs[i] if i < len(tabs)
                                 else '线路' + str(i + 1))
                play_url.append('#'.join(eps))
        if not play_url:
            play_from = ['蓝光']
            play_url = ['']
        # 线路排序 (v1.2): Kevin 盒子实测 src-2 那条线 (多为线路②/量子)
        # 明显比 src-1 (西瓜 xgplay) 稳和快, 把 src-2 的线路挪到最前面
        # 作默认; 取址仍按各自 href 里的 src 走, 挪顺序不会串线。
        for j, pu in enumerate(play_url):
            if j and '-src-2-' in pu:
                play_from.insert(0, play_from.pop(j))
                play_url.insert(0, play_url.pop(j))
                break
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_year': year,
            'vod_actor': actor,
            'vod_director': director,
            'vod_remarks': remarks,
            'vod_content': content,
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_url),
        }
        return {'list': [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg=1):
        url = CONFIG['host'] + '/index.php?m=vod-search'
        vods = []
        try:
            data = urllib.parse.urlencode({'wd': key}).encode('utf-8')
            html = self._fetch_text(url, data=data)
            vods = self._parse_list(html)
            if not vods:
                gurl = (CONFIG['host'] + '/index.php?m=vod-search-wd-'
                        + urllib.parse.quote(key))
                html = self._fetch_text(gurl)
                vods = self._parse_list(html)
        except Exception as e:
            self.log('旺旺 search 失败: %s' % e)
        return {'list': vods, 'page': int(pg) if str(pg).isdigit() else 1}

    # ---------- 播放 ----------
    def _pick_candidates(self, mac, page_url):
        """从 mac_url 里挑本集的直链候选 (v1.1 修复), 按优先级排序。

        实测站点的 mac_url 不是一份分集表, 而是把每条线路的分集表用
        $$$ 首尾相接拼在一起 (如两条线各 18 集拼成 35 段, 边界处没有
        # 分隔)。旧版直接按 # 平铺后用集数作下标, 集数正好落在分组
        边界时会拼出 'm3u8$$$第01集$另一条线地址' 这种残缺地址,
        播放器拿到后一直转圈; 落在后面分组还会取错集。
        正解: 先按 $$$ 分组, 用播放页地址里的 -src-N- 选组,
        再在组内按集名里的数字对号入座; 其余组的同集地址作备选。"""
        ms = re.search(r'-src-(\d+)-num-(\d+)\.html', page_url)
        src = int(ms.group(1)) if ms else 1
        num = int(ms.group(2)) if ms else 1
        groups = []
        for g in mac.split('$$$'):
            eps = []
            for part in g.split('#'):
                if '$' in part:
                    nm, u = part.split('$', 1)
                    eps.append((nm.strip(), u.strip()))
                elif part.strip().startswith('http'):
                    eps.append(('', part.strip()))
            if eps:
                groups.append(eps)

        def by_num(eps):
            for nm, u in eps:
                d = re.search(r'(\d+)', nm)
                if d and int(d.group(1)) == num:
                    return u
            if 0 <= num - 1 < len(eps):
                return eps[num - 1][1]
            return ''

        order = []
        if 1 <= src <= len(groups):
            order.append(src - 1)
        order += [i for i in range(len(groups)) if i not in order]
        out = []
        for i in order:
            u = by_num(groups[i])
            if u and u not in out:
                out.append(u)
        return out

    def _clean_url(self, u):
        u = u.strip()
        if '$$$' in u:  # 兜底: 万一还混着分组分隔符, 在第一处截断
            u = u.split('$$$')[0]
        if not u.isascii():  # 地址带中文时转成百分号编码, 播放器才认
            u = urllib.parse.quote(u, safe=':/?#[]@!$&\'()*+,;=%')
        return u

    def playerContent(self, flag, id, vipFlags):
        if str(id or "").startswith("jc"):
            return {"parse": 0, "url": "", "msg": "这是检测结果，不是播放地址"}
        url = id if str(id).startswith('http') else CONFIG['host'] + str(id)
        found = ''
        try:
            html = self._fetch_text(url)
            m = re.search(r"mac_url='(.*?)';", html, re.S)
            if m:
                # v1.2: 不再探活 (v1.1 的探活多一轮请求拖慢起播, 且只探
                # 主列表、探不准分片好坏), 直接交本线地址, 和其他软件
                # 一样秒起播; 本线真死了由用户手动切线。
                cands = [self._clean_url(u)
                         for u in self._pick_candidates(m.group(1), url)]
                if cands:
                    found = cands[0]
            if not found:
                m = re.search(r"var url='(https?://[^']+)'", html)
                if m:
                    found = m.group(1)
        except Exception as e:
            self.log('旺旺 player 失败: %s' % e)
        if found:
            # v1.3: 直链返回时不要带站点 Referer! 123 云盘那批片子的
            # 分片托管在小红书/快手 CDN 上, 它们按 Referer 防盗链:
            # 带 vip.wwgz.cn 的 Referer 直接 403 (实测《侵略机器》
            # 分片带 Referer 403、不带 200), 播放器每片都被拒就一直
            # 转圈; 别家的源能播就是因为没带这个 Referer。西瓜/123
            # 云盘的索引和分片实测不带 Referer 也都正常 200。
            return {'parse': 0, 'url': self._clean_url(found),
                    'header': {'User-Agent': HEADER['User-Agent']}}
        # 抠不到直链时回退到播放页嗅探, 不白屏
        return {'parse': 1, 'jx': 1, 'url': url, 'header': HEADER}
