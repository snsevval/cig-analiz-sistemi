"""
report_charts.py — Rapor grafikleri, PDF'in içine doğrudan (vektör) çizilir.

Ekran görüntüsü kullanılmaz: grafikler risk ve kar katmanı verisinden ReportLab
çizim nesneleriyle üretilir, PDF'te yakınlaştırınca da keskin kalır.
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import Spacer, Table, TableStyle

INK = colors.HexColor('#222222')
MUTED = colors.HexColor('#777777')
GRID = colors.HexColor('#e3e3e3')
DAY_BG = colors.HexColor('#f3f3f3')

RISK_BANDS = [  # (alt, üst, renk, etiket)
    (0, 20, '#27ae60', 'Çok düşük'),
    (20, 40, '#7dbb3c', 'Düşük'),
    (40, 60, '#d4a017', 'Orta'),
    (60, 80, '#e67e22', 'Yüksek'),
    (80, 100, '#c0392b', 'Çok yüksek'),
]

# Kar katmanı tane tipi renkleri (NiViz'e benzer)
GRAIN = {
    'PP': ('#b7ff4a', 'PP yeni kar'),
    'DF': ('#2e8b57', 'DF ayrışmış'),
    'RG': ('#f2b6c1', 'RG yuvarlak'),
    'FC': ('#7fbfea', 'FC köşeli (zayıf)'),
    'DH': ('#1f3fd6', 'DH derin kırağı (zayıf)'),
    'SH': ('#e040e0', 'SH yüzey kırağısı (zayıf)'),
    'MF': ('#d62828', 'MF erime-donma'),
    'IF': ('#00bcd4', 'IF buz'),
    'OT': ('#9e9e9e', 'Diğer'),
}
GRAIN_BY_DIGIT = {1: 'PP', 2: 'DF', 3: 'RG', 4: 'FC', 5: 'DH', 6: 'SH', 7: 'MF', 8: 'IF'}


def _ts(v: Any) -> Optional[datetime]:
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    try:
        return datetime.fromisoformat(str(v).replace('Z', '')[:19])
    except Exception:
        return None


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
        return f if f == f else None  # NaN değil
    except Exception:
        return None


def _grain(g: Any) -> str:
    if g is None:
        return 'OT'
    s = str(g).strip().upper()
    for k in ('PP', 'DF', 'RG', 'FC', 'DH', 'SH', 'MF', 'IF'):
        if s.startswith(k) or (k in ('FC', 'DH', 'SH') and k in s):
            return k
    try:
        return GRAIN_BY_DIGIT.get(int(float(s)) // 100, 'OT')
    except Exception:
        return 'OT'


class _Frame:
    """Bir grafiğin çizim alanı: zaman → x, değer → y dönüşümü."""

    def __init__(self, w, h, t0, t1, y0, y1, left=34, right=8, top=18, bottom=20):
        self.w, self.h = w, h
        self.x0, self.x1 = left, w - right
        self.yb, self.yt = bottom, h - top
        self.t0, self.t1 = t0, t1
        self.v0, self.v1 = y0, y1

    def x(self, t: datetime) -> float:
        span = (self.t1 - self.t0).total_seconds() or 1
        return self.x0 + (t - self.t0).total_seconds() / span * (self.x1 - self.x0)

    def y(self, v: float) -> float:
        v = min(max(v, self.v0), self.v1)
        return self.yb + (v - self.v0) / ((self.v1 - self.v0) or 1) * (self.yt - self.yb)


def _axes(d: Drawing, f: _Frame, title: str, ticks: Sequence[float], fmt, FN, FB,
          highlight: Optional[Tuple[datetime, datetime]] = None):
    if title:
        d.add(String(f.x0, f.h - 11, title, fontName=FB, fontSize=8.5, fillColor=INK))
    if highlight:
        a, b = max(highlight[0], f.t0), min(highlight[1], f.t1)
        if b > a:
            d.add(Rect(f.x(a), f.yb, f.x(b) - f.x(a), f.yt - f.yb, fillColor=DAY_BG, strokeColor=None))
    for v in ticks:
        y = f.y(v)
        d.add(Line(f.x0, y, f.x1, y, strokeColor=GRID, strokeWidth=0.5))
        d.add(String(f.x0 - 3, y - 2.5, fmt(v), fontName=FN, fontSize=6.5, fillColor=MUTED, textAnchor='end'))
    # gün sınırları ve tarih etiketleri
    day = datetime(f.t0.year, f.t0.month, f.t0.day)
    while day <= f.t1:
        if day >= f.t0:
            x = f.x(day)
            d.add(Line(x, f.yb, x, f.yt, strokeColor=GRID, strokeWidth=0.5))
        mid = day + timedelta(hours=12)
        if f.t0 <= mid <= f.t1:
            d.add(String(f.x(mid), f.yb - 10, mid.strftime('%d.%m.%Y'), fontName=FN, fontSize=6.5,
                         fillColor=MUTED, textAnchor='middle'))
        day += timedelta(days=1)
    d.add(Line(f.x0, f.yb, f.x1, f.yb, strokeColor=MUTED, strokeWidth=0.6))
    d.add(Line(f.x0, f.yb, f.x0, f.yt, strokeColor=MUTED, strokeWidth=0.6))


def _series(d: Drawing, f: _Frame, pts: List[Tuple[datetime, float]], color: str, width=1.3, fill=False):
    if len(pts) < 2:
        return
    xy: List[float] = []
    for t, v in pts:
        xy += [f.x(t), f.y(v)]
    if fill:
        poly = [f.x(pts[0][0]), f.y(f.v0)] + xy + [f.x(pts[-1][0]), f.y(f.v0)]
        d.add(Polygon(poly, fillColor=colors.HexColor(color), fillOpacity=0.18, strokeColor=None))
    d.add(PolyLine(xy, strokeColor=colors.HexColor(color), strokeWidth=width))


def _legend(d: Drawing, f: _Frame, items: List[Tuple[str, str]], FN):
    x = f.x1
    for label, color in reversed(items):
        w = 9 + len(label) * 3.6
        x -= w + 8
        d.add(Rect(x, f.h - 10, 7, 4, fillColor=colors.HexColor(color), strokeColor=None))
        d.add(String(x + 10, f.h - 11, label, fontName=FN, fontSize=6.5, fillColor=INK))


def _points(rows, key, scale=1.0):
    out = []
    for r in rows:
        v = _num(r.get(key))
        if v is not None:
            out.append((r['_t'], v * scale))
    return out


def _nice_range(vals: List[float], pad=0.1, floor_zero=False):
    if not vals:
        return 0.0, 1.0
    lo, hi = min(vals), max(vals)
    if floor_zero:
        lo = min(0.0, lo)
    if hi - lo < 1e-6:
        hi = lo + 1
    span = hi - lo
    return lo - (0 if floor_zero and lo == 0 else span * pad), hi + span * pad


def _nice_step(span: float, n: int = 4) -> float:
    import math
    raw = span / n if span > 0 else 1
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _nice(lo: float, hi: float, n: int = 4) -> Tuple[float, float, List[float]]:
    """Eksen sınırlarını ve çizgilerini yuvarlak değerlere oturtur."""
    import math
    step = _nice_step(hi - lo, n)
    a, b = math.floor(lo / step) * step, math.ceil(hi / step) * step
    ticks, v = [], a
    while v <= b + step * 1e-6:
        ticks.append(round(v, 6))
        v += step
    return a, b, ticks


def risk_chart(rows, t0, t1, hl, w, h, FN, FB) -> Drawing:
    d = Drawing(w, h)
    f = _Frame(w, h, t0, t1, 0, 100, top=6)
    # risk düzeyi bantları (açık renk)
    for lo, hi, col, _ in RISK_BANDS:
        d.add(Rect(f.x0, f.y(lo), f.x1 - f.x0, f.y(hi) - f.y(lo),
                   fillColor=colors.HexColor(col), fillOpacity=0.08, strokeColor=None))
    _axes(d, f, '', [0, 20, 40, 60, 80, 100], lambda v: f'{v:.0f}', FN, FB, hl)
    for lo, hi, col, _ in RISK_BANDS[1:]:
        d.add(Line(f.x0, f.y(lo), f.x1, f.y(lo), strokeColor=colors.HexColor(col), strokeWidth=0.6,
                   strokeDashArray=[2, 2]))
    _series(d, f, _points(rows, 'risk_score_v3_0_100'), '#e5232f', 1.6)
    return d


def sm_chart(rows, t0, t1, hl, w, h, FN, FB) -> Drawing:
    d = Drawing(w, h)
    f = _Frame(w, h, t0, t1, 0, 1, top=14)
    _axes(d, f, '', [0, 0.25, 0.5, 0.75, 1],
          lambda v: f'{v:.2f}', FN, FB, hl)
    _series(d, f, _points(rows, 'S_snowpack_instability_v3'), '#2f6fd6', 1.4, fill=True)
    _series(d, f, _points(rows, 'M_meteo_trigger_v3'), '#8b5cf6', 1.4, fill=True)
    _legend(d, f, [('S kar örtüsü', '#2f6fd6'), ('M meteoroloji', '#8b5cf6')], FN)
    return d


def small_chart(rows, key, title, color, t0, t1, hl, w, h, FN, FB, zero_line=False, floor_zero=False, bars=False):
    d = Drawing(w, h)
    pts = _points(rows, key)
    lo, hi = _nice_range([v for _, v in pts], floor_zero=floor_zero)
    if zero_line:
        lo, hi = min(lo, -1), max(hi, 1)
    lo, hi, ticks = _nice(lo, hi)
    f = _Frame(w, h, t0, t1, lo, hi)
    _axes(d, f, title, ticks, lambda v: f'{v:g}', FN, FB, hl)
    if zero_line or (lo < 0 < hi):
        d.add(Line(f.x0, f.y(0), f.x1, f.y(0), strokeColor=MUTED, strokeWidth=0.5, strokeDashArray=[2, 2]))
    if bars:
        bw = max(0.6, (f.x1 - f.x0) / max(len(pts), 1) * 0.8)
        for t, v in pts:
            y0, y1 = f.y(0), f.y(v)
            d.add(Rect(f.x(t) - bw / 2, min(y0, y1), bw, abs(y1 - y0),
                       fillColor=colors.HexColor(color), strokeColor=None))
    else:
        _series(d, f, pts, color, 1.3, fill=floor_zero)
    return d


def layer_chart(pro_rows, t0, t1, hl, w, h, FN, FB) -> Optional[Drawing]:
    """Kar katmanları: her sütun bir zaman adımı, renkler tane tipini gösterir."""
    cols = []
    for p in pro_rows:
        t = _ts(p.get('timestamp'))
        if t and t0 <= t <= t1 and p.get('layers'):
            cols.append((t, p['layers']))
    if not cols:
        return None
    # en fazla ~72 sütun (3 gün için saatte bir yerine 1 saatlik ya da seyrek)
    stepn = max(1, len(cols) // 72)
    cols = cols[::stepn]
    top = 0.0
    for _, layers in cols:
        for l in layers:
            top = max(top, _num(l.get('z_top_cm')) or 0)
    if top <= 0:
        return None
    _, hi, ticks = _nice(0, top * 1.05)
    d = Drawing(w, h)
    f = _Frame(w, h, t0, t1, 0, hi, bottom=34, top=6)
    _axes(d, f, '', ticks, lambda v: f'{v:g}', FN, FB, hl)
    colw = (f.x1 - f.x0) / max(len(cols), 1)
    used = []
    for t, layers in cols:
        x = f.x(t) - colw / 2
        for l in layers:
            zb, zt = _num(l.get('z_bot_cm')), _num(l.get('z_top_cm'))
            if zb is None or zt is None or zt <= zb:
                continue
            g = _grain(l.get('grain_type'))
            if g not in used:
                used.append(g)
            d.add(Rect(max(f.x0, x), f.y(zb), colw * 0.95, f.y(zt) - f.y(zb),
                       fillColor=colors.HexColor(GRAIN[g][0]), strokeColor=None))
    # alt lejant
    lx, ly = f.x0, 4
    for g in used:
        label = GRAIN[g][1]
        d.add(Rect(lx, ly, 7, 6, fillColor=colors.HexColor(GRAIN[g][0]), strokeColor=None))
        d.add(String(lx + 10, ly + 0.5, label, fontName=FN, fontSize=6.5, fillColor=INK))
        lx += 16 + len(label) * 3.5
    return d


def build_report_figures(risk_data: List[Dict], pro_data: Optional[List[Dict]], selected_date: Optional[str],
                         page_width: float, FN: str, FB: str) -> List[Tuple[Any, str]]:
    """Rapordaki şekiller: (çizim, şekil açıklaması) çiftleri."""
    rows = []
    for r in risk_data or []:
        t = _ts(r.get('timestamp'))
        if t:
            rows.append({**r, '_t': t})
    rows.sort(key=lambda r: r['_t'])
    if len(rows) < 2:
        return []
    t0, t1 = rows[0]['_t'], rows[-1]['_t']
    sel = _ts(selected_date)
    hl = None
    if sel:
        day = datetime(sel.year, sel.month, sel.day)
        hl = (day, day + timedelta(days=1))

    W = page_width
    figs: List[Tuple[Any, str]] = [
        (risk_chart(rows, t0, t1, hl, W, 5.0 * cm, FN, FB),
         'Saatlik risk skoru (R, 0–100). Renkli bantlar risk düzeylerini, kesikli çizgiler 20 / 40 / 60 / 80 '
         'sınırlarını, gri alan raporlanan günü gösterir.'),
        (sm_chart(rows, t0, t1, hl, W, 4.4 * cm, FN, FB),
         'Risk bileşenleri: S kar örtüsünün kararsızlığını, M meteorolojik tetikleyicileri gösterir (0–1).'),
    ]

    half = W / 2 - 0.2 * cm
    hh = 4.0 * cm
    grid = [
        [small_chart(rows, 'hs_cm', 'Kar derinliği (cm)', '#2f6fd6', t0, t1, hl, half, hh, FN, FB, floor_zero=True),
         small_chart(rows, 'temperature', 'Sıcaklık (°C)', '#e5232f', t0, t1, hl, half, hh, FN, FB, zero_line=True)],
        [small_chart(rows, 'wind_speed', 'Rüzgâr hızı (m/s)', '#555555', t0, t1, hl, half, hh, FN, FB, floor_zero=True),
         small_chart(rows, 'hs_change_24h', '24 saatlik kar değişimi (cm)', '#2f6fd6', t0, t1, hl, half, hh, FN, FB,
                     zero_line=True, bars=True)],
    ]
    tbl = Table(grid, colWidths=[W / 2, W / 2])
    tbl.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                             ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
    figs.append((tbl, 'Meteorolojik koşullar: kar derinliği, hava sıcaklığı, rüzgâr hızı ve 24 saatlik kar değişimi.'))

    lc = layer_chart(pro_data or [], t0, t1, hl, W, 6.0 * cm, FN, FB)
    if lc is not None:
        figs.append((lc, 'Kar örtüsünün katman yapısı (SNOWPACK). Her sütun bir zaman adımı, renkler tane tipini gösterir; '
                         'FC, DH ve SH zayıf tabaka oluşturan tiplerdir.'))
    return figs
