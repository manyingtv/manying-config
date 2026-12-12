# -*- coding: utf-8 -*-
"""
YY轮播
YY 直播间直取：点播时现调 YY 接口拿 FLV 播放地址，不走中转。
房间号写死在文件里，播放地址每次现取。
"""

# 采集地址
YY_ROOM_PAGE = "https://www.yy.com/"
YY_STREAM_API = "https://stream-manager.yy.com/v3/channel/streams"

from base.spider import Spider
import json
import re
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0"

# 频道名 -> YY 房间号（写死）
ROOMS = [
    ("周星驰电影", "29945997"),
    ("成龙电影", "1354888751"),
    ("李连杰电影", "74613175"),
    ("林正英电影", "34229877"),
    ("洪金宝电影", "1354924839"),
    ("甄子丹电影", "1382745176"),
    ("张国荣电影", "1354930961"),
    ("吴京电影", "1382773714"),
    ("狄仁杰电影", "1351755386"),
    ("鹿鼎记周星驰", "1354658049"),
]
ROOM_BY_NAME = dict(ROOMS)


class Spider(Spider):
    def init(self, extend=''):
        pass

    def getName(self):
        return "YY轮播"

    def _fetch_flv(self, rid):
        # 第一步：房间页拿 sid
        req = urllib.request.Request(YY_ROOM_PAGE + rid, headers={"User-Agent": UA})
        html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
        m = re.search(r'sid : "(.*?)",\s+ssid', html, re.DOTALL)
        nick_m = re.search(r'nick: "(.*?)",\s+logo', html, re.DOTALL)
        nick = nick_m.group(1) if nick_m else ""
        if not m:
            return nick, []
        cid = m.group(1)
        # 第二步：取流接口拿 FLV 地址（多条线）
        seq = str(int(time.time() * 1000))
        body = ('{"head":{"seq":' + seq + ',"appidstr":"0","bidstr":"121","cidstr":"' + cid +
                '","sidstr":"' + cid + '","uid64":0,"client_type":108,"client_ver":"5.17.0",'
                '"stream_sys_ver":1,"app":"yylive_web","playersdk_ver":"5.17.0",'
                '"thundersdk_ver":"0","streamsdk_ver":"5.17.0"},'
                '"client_attribute":{"client":"web","model":"web0","cpu":"","graphics_card":"",'
                '"os":"chrome","osversion":"0","vsdk_version":"","app_identify":"","app_version":"",'
                '"business":"","width":"1920","height":"1080","scale":"","client_type":8,"h265":0},'
                '"avp_parameter":{"version":1,"client_type":8,"service_type":0,"imsi":0,'
                '"send_time":' + str(int(time.time())) +
                ',"line_seq":-1,"gear":4,"ssl":1,"stream_format":0}}')
        params = urllib.parse.urlencode(
            {"uid": "0", "cid": cid, "sid": cid, "appid": "0",
             "sequence": seq, "encode": "json"})
        req2 = urllib.request.Request(
            YY_STREAM_API + "?" + params, data=body.encode("utf-8"),
            headers={"User-Agent": UA, "Content-Type": "application/json",
                     "Referer": YY_ROOM_PAGE + rid})
        raw = urllib.request.urlopen(req2, timeout=10).read().decode("utf-8", "ignore")
        data = json.loads(raw)
        urls = []
        addrs = (data.get("avp_info_res") or {}).get("stream_line_addr") or {}
        for _k, v in addrs.items():
            u = ((v or {}).get("cdn_info") or {}).get("url", "")
            if u:
                urls.append(u)
        return nick, urls

    def homeContent(self, filter):
        classes = [{"type_id": name, "type_name": name} for name, _ in ROOMS]
        return {"class": classes, "list": [], "filters": {}}

    def categoryContent(self, tid, pg, filter, extend):
        rid = ROOM_BY_NAME.get(tid, "")
        if not rid:
            return {"list": [], "page": 1, "pagecount": 1, "total": 0}
        vod = {"vod_id": "yy:" + rid, "vod_name": tid, "vod_pic": "",
               "vod_remarks": "YY直连", "vod_content": tid}
        return {"list": [vod], "page": 1, "pagecount": 1, "total": 1}

    def detailContent(self, ids):
        rid = (ids[0] or "").replace("yy:", "")
        name = ""
        for n, r in ROOMS:
            if r == rid:
                name = n
                break
        flags = ["HLS老接口", "HLS老接口无头", "FLV线1", "FLV线2", "FLV线1无头"]
        vod = {
            "vod_id": "yy:" + rid,
            "vod_name": name or rid,
            "vod_pic": "",
            "vod_content": name,
            "vod_remarks": "YY直连",
            "vod_play_from": "$$$".join(flags),
            "vod_play_url": "$$$".join([(name or rid) + "$yy:" + rid] * len(flags)),
        }
        return {"list": [vod]}

    def _fetch_hls_old(self, rid):
        # 老接口：interface.yy.com 两步拿 HLS
        req = urllib.request.Request(
            "https://interface.yy.com/hls/new/get/" + rid + "/" + rid +
            "/1200?source=wapyy&callback=",
            headers={"User-Agent": UA, "Referer": "https://wap.yy.com/mobileweb/" + rid})
        raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
        data = json.loads(raw[1:-1])
        if not data.get("hls"):
            return ""
        xa = data["audio"]
        xv = re.sub(r"_0_\d+_0", "_0_0_0", data["video"])
        url = ("https://interface.yy.com/hls/get/stream/15013/" + xv +
               "/15013/" + xa + "?source=h5player&type=m3u8")
        req2 = urllib.request.Request(url, headers={"User-Agent": UA})
        res = json.loads(urllib.request.urlopen(req2, timeout=10).read().decode("utf-8", "ignore"))
        return res.get("hls", "")

    def playerContent(self, flag, id, vipFlags):
        rid = (id or "").replace("yy:", "")
        no_header = flag.endswith("无头")
        idx = 0
        m = re.search(r"线(\d)", flag)
        if m:
            idx = int(m.group(1)) - 1
        url = ""
        if flag.startswith("HLS老接口"):
            try:
                url = self._fetch_hls_old(rid)
            except Exception:
                url = ""
        else:
            try:
                _nick, urls = self._fetch_flv(rid)
                if urls:
                    url = urls[idx] if idx < len(urls) else urls[0]
            except Exception:
                url = ""
        if no_header:
            return {"parse": 0, "url": url}
        return {"parse": 0, "url": url,
                "header": {"User-Agent": UA, "Referer": YY_ROOM_PAGE + rid}}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        out = []
        for name, rid in ROOMS:
            if key in name:
                out.append({"vod_id": "yy:" + rid, "vod_name": name,
                            "vod_pic": "", "vod_remarks": ""})
        return {"list": out}
