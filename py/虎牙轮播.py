# -*- coding: utf-8 -*-
"""
虎牙轮播
虎牙直播间直取：点播时现调虎牙房间接口拿最新播放地址，不走中转。
每个房间的每条线（HLS/FLV × 各 CDN）都单独列出来，电视上可切换试播。
房间号写死在文件里，播放地址每次现取，签名过期不怕。
"""

# 采集地址
HUYA_API = "https://mp.huya.com/cache.php?m=Live&do=profileRoom&roomid="

from base.spider import Spider
import json
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

# 频道名 -> 虎牙房间号（写死，模板顺序）
ROOMS = [
    ("刘德华电影", "11342424"),
    ("功夫电影", "11352941"),
    ("古天乐电影", "29982675"),
    ("周星驰电影", "11342412"),
    ("强森电影", "21059581"),
    ("怪兽电影", "21059577"),
    ("成龙电影", "11342386"),
    ("战争电影", "21059574"),
    ("李连杰电影", "11342390"),
    ("林正英电影", "11342421"),
    ("林青霞电影", "30631751"),
    ("枪战电影", "21059579"),
    ("武侠电影", "11342427"),
    ("沈腾电影", "11601968"),
    ("洪金宝电影", "11279251"),
    ("狄仁杰电影", "30080229"),
    ("玄幻电影", "11342414"),
    ("王晶电影", "11602058"),
    ("王祖贤电影", "30631750"),
    ("甄子丹电影", "11352935"),
    ("罪犯电影", "11352962"),
    ("谍战电影", "21059585"),
    ("贺岁电影", "11601986"),
    ("黄渤电影", "11352876"),
]
ROOM_BY_NAME = dict(ROOMS)


class Spider(Spider):
    def init(self, extend=''):
        pass

    def getName(self):
        return "虎牙轮播"

    def _room_info(self, rid):
        info = {"live": False, "nick": "", "room_name": "", "avatar": "", "lines": []}
        try:
            req = urllib.request.Request(
                HUYA_API + rid,
                headers={"User-Agent": UA, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            data = json.loads(raw).get("data", {}) or {}
            info["live"] = data.get("liveStatus") == "ON"
            info["nick"] = (data.get("profileInfo") or {}).get("nick", "")
            info["room_name"] = (data.get("liveData") or {}).get("roomName", "")
            info["avatar"] = (data.get("profileInfo") or {}).get("avatar180", "")
            stream = data.get("stream", {}) or {}
            for kind in ("hls", "flv"):
                for line in (stream.get(kind, {}) or {}).get("multiLine", []) or []:
                    u = line.get("url", "")
                    cdn = line.get("cdnType", "") or "?"
                    if u:
                        info["lines"].append((kind.upper() + "-" + cdn, u))
        except Exception:
            pass
        return info

    def homeContent(self, filter):
        classes = [{"type_id": name, "type_name": name} for name, _ in ROOMS]
        return {"class": classes, "list": [], "filters": {}}

    def categoryContent(self, tid, pg, filter, extend):
        rid = ROOM_BY_NAME.get(tid, "")
        if not rid:
            return {"list": [], "page": 1, "pagecount": 1, "total": 0}
        info = self._room_info(rid)
        vod = {
            "vod_id": "huya:" + rid,
            "vod_name": tid,
            "vod_pic": info.get("avatar", ""),
            "vod_remarks": "直播中" if info.get("live") else "未开播",
            "vod_content": info.get("room_name", "") or tid,
        }
        return {"list": [vod], "page": 1, "pagecount": 1, "total": 1}

    def detailContent(self, ids):
        rid = (ids[0] or "").replace("huya:", "")
        name = ""
        for n, r in ROOMS:
            if r == rid:
                name = n
                break
        info = self._room_info(rid)
        flags = []
        urls = []
        for flag, _u in info["lines"]:
            flags.append(flag)
            urls.append((info.get("nick") or name) + "$huya:" + rid)
            flags.append(flag + "无头")
            urls.append((info.get("nick") or name) + "$huya:" + rid)
        if not flags:
            flags = ["无线路"]
            urls = [(name or rid) + "$huya:" + rid]
        vod = {
            "vod_id": "huya:" + rid,
            "vod_name": name or rid,
            "vod_pic": info.get("avatar", ""),
            "vod_content": info.get("room_name", "") or name,
            "vod_remarks": "直播中" if info.get("live") else "未开播",
            "vod_play_from": "$$$".join(flags),
            "vod_play_url": "$$$".join(urls),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        rid = (id or "").replace("huya:", "")
        info = self._room_info(rid)
        no_header = flag.endswith("无头")
        want = flag[:-2] if no_header else flag
        url = ""
        for f, u in info["lines"]:
            if f == want:
                url = u
                break
        if not url and info["lines"]:
            url = info["lines"][0][1]
        if no_header:
            return {"parse": 0, "url": url}
        return {"parse": 0, "url": url,
                "header": {"User-Agent": UA, "Referer": "https://www.huya.com/"}}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        out = []
        for name, rid in ROOMS:
            if key in name:
                out.append({"vod_id": "huya:" + rid, "vod_name": name,
                            "vod_pic": "", "vod_remarks": ""})
        return {"list": out}
