"""name: 订单查询
description: 按客户、日期和状态查询订单，查看详情并导出 CSV
tags: 订单,运营
"""
import csv
import io
import random
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response

ROOT = Path(__file__).resolve().parent
MODULES = ROOT / 'node_modules'
if not MODULES.exists():
    MODULES = ROOT.parent.parent / 'frontend/node_modules'
ASSETS = {
    'vue.js': 'vue/dist/vue.global.prod.js',
    'element.js': 'element-plus/dist/index.full.min.js',
    'element.css': 'element-plus/dist/index.css',
    'zh.js': 'element-plus/dist/locale/zh-cn.min.js',
}
app = FastAPI(title='NiceTool · 订单查询 Demo')
PRODUCTS = [
    ('headset', 'AirBeat Pro 无线降噪耳机', '曜石黑 · 头戴式', 1299),
    ('keyboard', 'K75 机械键盘', '云雾白 · 茶轴', 469),
    ('camera', 'Pocket Mini 数码相机', '复古银 · 64GB', 2199),
    ('watch', 'Pulse S2 智能手表', '深空灰 · 45mm', 899),
    ('speaker', 'SoundBox 蓝牙音箱', '森林绿 · 便携款', 329),
    ('mouse', 'M3 无线鼠标', '冰川白 · 双模', 199),
]
CUSTOMERS = '林晓雨 陈子航 张一鸣 周芷晴 李嘉宁 许嘉禾 赵明远 王诗涵 苏晨 方可欣 沈知夏 徐洋 孙若彤 徐浩然 郑宇 黄安琪 郭靖宇 唐佳宁 罗星宇 谢文静'.split()
CITIES = '杭州 上海 北京 南京 深圳 成都 广州 厦门 苏州 武汉 重庆 西安'.split()
CHANNELS = ['天猫旗舰店', '微信小程序', '京东自营', '抖音商城']
STATES = ['待付款', '待发货', '运输中', '已完成', '已取消']
NOW = datetime.now().replace(microsecond=0)


def generate():
    rng = random.Random(731)
    for i in range(428):
        time = NOW - timedelta(minutes=3 + i * 100 + rng.randrange(0, 60))
        product = i if i < 6 else rng.randrange(6)
        sku, name, spec, price = PRODUCTS[product]
        qty = 2 if i == 1 else rng.choice([1, 1, 1, 1, 2, 3])
        who = i if i < 6 else rng.randrange(len(CUSTOMERS))
        state = [1, 3, 2, 0, 3, 4][i] if i < 6 else rng.choices(range(5), [5, 13, 20, 55, 7])[0]
        yield dict(id=f'NT{time:%Y%m%d}{8951-i:04d}', created=time.isoformat(' '),
                   sku=sku, name=name, spec=spec, price=price, qty=qty, amount=price*qty,
                   customer=CUSTOMERS[who], city=CITIES[who % len(CITIES)],
                   phone=f'13{who % 10}****{2068+who*163:04d}',
                   channel=CHANNELS[i % 4], status=STATES[state])


ORDERS = {o['id']: o for o in generate()}


@app.get('/')
def home():
    return FileResponse(ROOT / 'index.html', headers={'Cache-Control': 'no-store'})


@app.get('/assets/{key}')
def asset(key: str):
    if key == "compact.css":
        return FileResponse(ROOT.parent.parent / "frontend/compact.css")
    if key not in ASSETS:
        raise HTTPException(404)
    return FileResponse(MODULES / ASSETS[key])


@app.get('/api/orders')
def orders(keyword: str = '', channel: str = '', status: str = '',
           start: date | None = None, end: date | None = None,
           page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=50),
           sort: str = 'created', descending: bool = True, export: bool = False):
    if sort not in ('created', 'amount'):
        raise HTTPException(400, '排序字段无效')
    if start and end and start > end:
        raise HTTPException(400, '日期范围无效')
    term = keyword.strip().lower()
    rows = [o for o in ORDERS.values()
            if (not channel or channel == o['channel'])
            and (not start or o['created'][:10] >= start.isoformat())
            and (not end or o['created'][:10] <= end.isoformat())
            and any(term in o[k].lower() for k in ('id', 'customer', 'name', 'phone'))]
    counts = Counter(o['status'] for o in rows)
    paid = sum(o['amount'] for o in rows if o['status'] not in ('待付款', '已取消'))
    selected = sorted((o for o in rows if not status or status == o['status']),
                      key=lambda o: o[sort], reverse=descending)
    if export:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow('订单号 商品 规格 数量 客户 手机 渠道 订单金额 订单状态 下单时间'.split())
        for o in selected:
            writer.writerow(o[k] for k in 'id name spec qty customer phone channel amount status created'.split())
        return Response(output.getvalue().encode('utf-8-sig'), media_type='text/csv',
                        headers={'Content-Disposition': 'attachment; filename="orders.csv"'})
    return dict(rows=selected[(page-1)*size:page*size], total=len(selected),
                count=len(rows), paid=paid, counts=counts, states=STATES, channels=CHANNELS,
                today=NOW.date(), first=min(o['created'][:10] for o in ORDERS.values()))


@app.get('/api/orders/{number}')
def detail(number: str):
    if number not in ORDERS:
        raise HTTPException(404, '订单不存在')
    return ORDERS[number]


if __name__ == '__main__':
    if not all((MODULES / path).is_file() for path in ASSETS.values()):
        raise SystemExit(__doc__)
    uvicorn.run(app, host='127.0.0.1', port=18088)
