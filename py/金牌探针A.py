# -*- coding: utf-8 -*-
"""
@header({
  searchable: 0,
  filterable: 0,
  quickSearch: 0,
  title: '金牌探针A',
  lang: 'hipy',
})
================================================================================
金牌探针A — 最小探针, 只测电视壳能不能跑起一个静态分类 py。

与金牌.py 的区别: 无网络、无重 import、无大常量、无 init、无 getName,
只有写死的 2 个分类。金牌.py 也是无 init、无 getName, 结构与此探针一致。
如果此探针在电视上出分类, 说明电视会拉新 py 文件、且无 init 也能跑,
问题出在金牌.py 文件本身; 如果此探针也不出, 说明电视壳没拉到新文件
(缓存) 或加载路径有问题。
================================================================================
"""

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):

    def __init__(self):
        self._mark = 'probeA'

    def homeContent(self, filter):
        return {'class': [{'type_id': '1', 'type_name': '探针电影'},
                          {'type_id': '2', 'type_name': '探针剧集'}],
                'filters': {}}

    def homeVideoContent(self):
        return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        return {'page': 1, 'pagecount': 0, 'limit': 20, 'total': 0, 'list': []}
