"""
pdf_utils.py — Çığ Risk Raporu PDF Oluşturucu
Tasarım: Minimal · Akademik · Siyah/Gri
"""
import logging, os
from pathlib import Path
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, PageBreak, HRFlowable, KeepTogether,
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)
PW = 17 * cm

C = {
    'black':  colors.HexColor('#111111'),
    'dark':   colors.HexColor('#222222'),
    'mid':    colors.HexColor('#555555'),
    'light':  colors.HexColor('#888888'),
    'n100':   colors.HexColor('#f4f4f4'),
    'n200':   colors.HexColor('#e8e8e8'),
    'n300':   colors.HexColor('#cccccc'),
    'white':  colors.white,
    'r_crit': colors.HexColor('#c0392b'),
    'r_high': colors.HexColor('#d35400'),
    'r_med':  colors.HexColor('#b8860b'),
    'r_low':  colors.HexColor('#27ae60'),
    'yes':    colors.HexColor('#1a5c35'),
    'no':     colors.HexColor('#7b1111'),
    'dom':    colors.HexColor('#0b4f6c'),
}

_FONTS = [
    ('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
     '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'),
    ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
     '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    ('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf',
     '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'),
    (r'C:\Windows\Fonts\calibri.ttf', r'C:\Windows\Fonts\calibrib.ttf'),
    (r'C:\Windows\Fonts\arial.ttf',   r'C:\Windows\Fonts\arialbd.ttf'),
]

def _font():
    for n, b in _FONTS:
        if os.path.exists(n):
            try:
                pdfmetrics.registerFont(TTFont('F',  n))
                pdfmetrics.registerFont(TTFont('FB', b if os.path.exists(b) else n))
                return 'F', 'FB'
            except Exception:
                pass
    return 'Helvetica', 'Helvetica-Bold'

def _rcol(s):
    if s >= 80: return C['r_crit']
    if s >= 60: return C['r_high']
    if s >= 40: return C['r_med']
    return C['r_low']

def _rlabel(s):
    if s >= 80: return 'KRİTİK'
    if s >= 60: return 'YÜKSEK'
    if s >= 40: return 'ORTA'
    if s >= 20: return 'DÜŞÜK'
    return 'GÜVENLİ'

def _katki(sc, w):
    v = sc * w
    if v >= 0.50: return 'DOMINANT', C['dom']
    if v >= 0.25: return 'Yüksek',   C['dark']
    if v >= 0.10: return 'Orta',     C['mid']
    if v >  0.01: return 'Düşük',    C['light']
    return 'Minimal', C['light']

def _thick(t):
    try:
        t = float(t)
        if 7 <= t <= 30: return f'{t:.1f} cm  (kritik aralık)'
        if t > 30:       return f'{t:.1f} cm  (kalın slab)'
        return f'{t:.1f} cm  (ince slab)'
    except: return str(t)

def _depth(d):
    try:
        d = float(d)
        if d == 0: return '—'
        if d < 80: return f'{d:.1f} cm  (hassas)'
        return f'{d:.1f} cm'
    except: return str(d)

def _hard(h):
    try:
        h = float(h)
        m = {-6:'Çok Sert',-5:'Sert',-4:'P-K',-3:'4F',-2:'F',-1:'Yumuşak'}
        lbl = m.get(int(h), '')
        return f'{h:.2f}  ({lbl})' if lbl else f'{h:.2f}'
    except: return str(h)


def _P(FN, FB):
    def P(txt, bold=False, size=9, color=None, align=TA_LEFT):
        return Paragraph(str(txt), ParagraphStyle(
            '_p', fontName=FB if bold else FN,
            fontSize=size, leading=size + 5,
            textColor=color or C['black'],
            alignment=align,
        ))
    return P


def _sec(title, story, FB):
    t = Table([[Paragraph(title, ParagraphStyle(
        '_sh', fontName=FB, fontSize=10,
        textColor=C['black'], leading=14,
    ))]], colWidths=[PW])
    t.setStyle(TableStyle([
        ('BACKGROUND',    (0,0),(-1,-1), C['n100']),
        ('LINEBEFORE',    (0,0),(0,-1),  3.5, C['black']),
        ('TOPPADDING',    (0,0),(-1,-1), 8),
        ('BOTTOMPADDING', (0,0),(-1,-1), 8),
        ('LEFTPADDING',   (0,0),(-1,-1), 12),
        ('LINEBELOW',     (0,-1),(-1,-1), .5, C['n300']),
    ]))
    story.append(t)
    story.append(Spacer(1, .3*cm))


def create_langchain_pdf(
    agent_results, pdf_path,
    chart_paths=None, niviz_image_path=None, metadata=None,
):
    try:
        FN, FB = _font()
        P = _P(FN, FB)
        chart_paths = chart_paths or {}
        metadata    = metadata or {}

        doc = SimpleDocTemplate(
            str(pdf_path), pagesize=A4,
            topMargin=2.2*cm, bottomMargin=2.2*cm,
            leftMargin=2*cm,  rightMargin=2*cm,
        )

        ra      = agent_results.get('risk_assessment', {})
        hrd     = ra.get('high_risk_days', []) or []
        max_s   = max((float(d.get('risk_score', 0)) for d in hrd), default=0)
        max_100 = max_s * 10

        story = []

        # ── KAPAK ────────────────────────────────────────────
        story.append(HRFlowable(width=PW, thickness=3, color=C['black'], spaceAfter=14))

        story.append(Paragraph('ÇIĞ RİSK ANALİZİ RAPORU', ParagraphStyle(
            '_title', fontName=FB, fontSize=22,
            textColor=C['black'], alignment=TA_CENTER,
            leading=28, spaceAfter=4,
        )))
        story.append(Paragraph('Avalanche Risk Analysis Report', ParagraphStyle(
            '_sub', fontName=FN, fontSize=11,
            textColor=C['mid'], alignment=TA_CENTER,
            leading=16, spaceAfter=8,
        )))
        story.append(HRFlowable(width=PW, thickness=.8, color=C['n300'], spaceAfter=18))
        story.append(Spacer(1, .4*cm))

        # Meta bilgi tablosu
        meta = [
            ['İstasyon',      metadata.get('station_name', '—')],
            ['Konum',         metadata.get('coordinates',  '—')],
            ['Eğim',          f"{metadata.get('slope', 0):.1f}°"],
            ['Yamaç Yönü',    metadata.get('aspect', '—')],
            ['Tarih Aralığı', metadata.get('date_range', '—')],
            ['Rapor Tarihi',  datetime.now().strftime('%d.%m.%Y  %H:%M')],
        ]
        meta_rows = [[P(k, bold=True, size=9), P(v, size=9)] for k, v in meta]
        mt = Table(meta_rows, colWidths=[4.5*cm, 12.5*cm])
        mt_cmds = [
            ('FONTNAME',     (0,0),(-1,-1), FN),
            ('TOPPADDING',   (0,0),(-1,-1), 6),
            ('BOTTOMPADDING',(0,0),(-1,-1), 6),
            ('LEFTPADDING',  (0,0),(-1,-1), 8),
            ('LINEBELOW',    (0,0),(-1,-1), .3, C['n300']),
        ]
        for i in range(len(meta)):
            bg = C['n100'] if i % 2 == 0 else C['white']
            mt_cmds.append(('BACKGROUND', (0,i),(-1,i), bg))
        mt.setStyle(TableStyle(mt_cmds))
        story.append(mt)
        story.append(Spacer(1, .6*cm))

        # Özet
        if hrd:
            rc = _rcol(max_100)
            d0 = hrd[0]
            fmap = {
                'Warming': float(d0.get('warming_rain_v3', 0) or 0) * 0.60,
                'Loading': float(d0.get('loading_snow_v3', 0) or 0) * 0.40,
                'Wind':    float(d0.get('wind_slab_v3',    0) or 0) * 0.30,
                'Rapid':   float(d0.get('rapid_loading_v3',0) or 0) * 0.35,
            }
            dominant = max(fmap.items(), key=lambda x: x[1])[0]

            ozet = [
                [P('ÖZET', bold=True, size=10, color=C['white']), P('')],
                [P('Kritik Gün Sayısı',   size=9), P(str(len(hrd)), bold=True, size=11)],
                [P('Maksimum Risk Skoru', size=9),
                 P(f'{max_100:.0f} / 100  —  {_rlabel(max_100)}',
                   bold=True, size=11, color=rc)],
                [P('En Kritik Gün',       size=9),
                 P(str(ra.get('most_critical_day', '—')), bold=True, size=10)],
                [P('Dominant Faktör',     size=9),
                 P(dominant, bold=True, size=10)],
            ]
            ot = Table(ozet, colWidths=[6*cm, 11*cm])
            ot.setStyle(TableStyle([
                ('BACKGROUND',   (0,0),(-1,0),  C['dark']),
                ('SPAN',         (0,0),(1,0)),
                ('BACKGROUND',   (0,1),(-1,-1), C['n100']),
                ('TOPPADDING',   (0,0),(-1,-1), 7),
                ('BOTTOMPADDING',(0,0),(-1,-1), 7),
                ('LEFTPADDING',  (0,0),(-1,-1), 10),
                ('LINEBELOW',    (0,0),(-1,-1), .3, C['n300']),
                ('BOX',          (0,0),(-1,-1), 1, C['n300']),
            ]))
            story.append(ot)

        story.append(PageBreak())

        # ── DÖNEM TABLOSU ────────────────────────────────────
        if hrd:
            _sec('Dönem Geneli Risk Tablosu', story, FB)
            hdr = [
                P('#',           bold=True, size=9, color=C['white'], align=TA_CENTER),
                P('Tarih / Saat',bold=True, size=9, color=C['white']),
                P('Risk (0-100)',bold=True, size=9, color=C['white'], align=TA_CENTER),
                P('Seviye',      bold=True, size=9, color=C['white'], align=TA_CENTER),
                P('S (Kar)',     bold=True, size=9, color=C['white'], align=TA_CENTER),
                P('M (Meteo)',   bold=True, size=9, color=C['white'], align=TA_CENTER),
                P('Dominant',   bold=True, size=9, color=C['white'], align=TA_CENTER),
            ]
            tdata = [hdr]
            for i, day in enumerate(hrd, 1):
                risk = float(day.get('risk_score', 0)) * 10
                rc   = _rcol(risk)
                lbl  = _rlabel(risk)
                loading = float(day.get('loading_snow_v3',  0) or 0) * 0.40
                wind    = float(day.get('wind_slab_v3',     0) or 0) * 0.30
                warming = float(day.get('warming_rain_v3',  0) or 0) * 0.60
                rapid   = float(day.get('rapid_loading_v3', 0) or 0) * 0.35
                dom = max(
                    {'Loading':loading,'Wind':wind,'Warming':warming,'Rapid':rapid}.items(),
                    key=lambda x: x[1])[0]
                tdata.append([
                    P(f'{i:02d}', size=9, align=TA_CENTER),
                    P(f'{day.get("date","?")} {day.get("time","")}', size=9),
                    P(f'{risk:.1f}', bold=True, size=10, align=TA_CENTER),
                    P(lbl, bold=True, size=9, color=rc, align=TA_CENTER),
                    P(f'{float(day.get("S_score",0)):.3f}', size=9, align=TA_CENTER),
                    P(f'{float(day.get("M_score",0)):.3f}', size=9, align=TA_CENTER),
                    P(dom, size=9, align=TA_CENTER),
                ])
            st_cmds = [
                ('BACKGROUND',    (0,0),(-1,0), C['dark']),
                ('GRID',          (0,0),(-1,-1), .3, C['n300']),
                ('TOPPADDING',    (0,0),(-1,-1), 7),
                ('BOTTOMPADDING', (0,0),(-1,-1), 7),
                ('LEFTPADDING',   (0,0),(-1,-1), 6),
                ('VALIGN',        (0,0),(-1,-1), 'MIDDLE'),
            ]
            for i in range(1, len(tdata)):
                bg = C['n100'] if i % 2 == 0 else C['white']
                st_cmds.append(('BACKGROUND', (0,i),(-1,i), bg))
            summary_t = Table(tdata,
                colWidths=[1.2*cm, 3.8*cm, 2.5*cm, 2.5*cm, 2.2*cm, 2.2*cm, 2.6*cm])
            summary_t.setStyle(TableStyle(st_cmds))
            story.append(summary_t)
            story.append(PageBreak())

        # ── NIVİZ ────────────────────────────────────────────
        if niviz_image_path and Path(niviz_image_path).exists():
            _sec('Kar Paketi Profili  (NIViz)', story, FB)
            try:
                story.append(RLImage(niviz_image_path, width=PW, height=9*cm))
                story.append(Spacer(1, .1*cm))
                story.append(Paragraph(
                    'Her sütun bir zaman adımını; renkler tane tipini gösterir.',
                    ParagraphStyle('_cap', fontName=FN, fontSize=7.5,
                                   textColor=C['light'], alignment=TA_CENTER)))
            except Exception as e:
                logger.warning(f'NIViz eklenemedi: {e}')
            story.append(Spacer(1, .5*cm))

        # ── GRAFİK ───────────────────────────────────────────
        cp = chart_paths.get('componentBreakdown', '')
        if cp and Path(cp).exists():
            _sec('S x M → R  Bileşen Analiz Grafiği', story, FB)
            try:
                story.append(RLImage(cp, width=PW, height=8.5*cm))
                story.append(Spacer(1, .1*cm))
                story.append(Paragraph(
                    'S (mavi): Kar yapısı riski  |  M (teal): Meteorolojik tetikleyiciler  |  R (turuncu): Final risk skoru',
                    ParagraphStyle('_cap', fontName=FN, fontSize=7.5,
                                   textColor=C['light'], alignment=TA_CENTER)))
            except Exception as e:
                logger.warning(f'Grafik eklenemedi: {e}')
            story.append(PageBreak())

        # ── KRİTİK GÜNLER ────────────────────────────────────
        _sec('Kritik Gün Analizleri', story, FB)

        if not hrd:
            story.append(Paragraph('Kritik risk seviyesinde gün bulunamadı.',
                ParagraphStyle('_b', fontName=FN, fontSize=9, textColor=C['mid'])))
        else:
            for idx, day in enumerate(hrd, 1):
                block = _day_block(day, idx, P, FN, FB)
                story.append(KeepTogether(block[:5]))
                for item in block[5:]:
                    story.append(item)
                story.append(Spacer(1, .6*cm))
                if idx < len(hrd):
                    story.append(HRFlowable(
                        width=PW, thickness=.4, color=C['n300'], spaceAfter=4))

        doc.build(story)
        logger.info(f'PDF olusturuldu: {pdf_path}')
        return True

    except Exception as e:
        logger.error(f'PDF hatasi: {e}')
        import traceback; traceback.print_exc()
        return False


def _day_block(day, idx, P, FN, FB):
    items = []
    date_str = day.get('date', '?')
    time_str = day.get('time', '')
    risk_s   = float(day.get('risk_score', 0))
    risk_100 = risk_s * 10
    rc       = _rcol(risk_100)
    S_val    = float(day.get('S_score', 0) or 0)
    M_val    = float(day.get('M_score', 0) or 0)
    rl       = _rlabel(risk_100)

    hdr = Table([[
        P(f'{idx:02d}   {date_str}  {time_str}', bold=True, size=12),
        P(f'Risk: {risk_s:.1f} / 10  ({risk_100:.0f} / 100)  —  {rl}',
          bold=True, size=10, color=rc, align=TA_RIGHT),
    ]], colWidths=[9*cm, 8*cm])
    hdr.setStyle(TableStyle([
        ('BACKGROUND',    (0,0),(-1,-1), C['n100']),
        ('LINEBEFORE',    (0,0),(0,-1),  4, C['black']),
        ('LINEBELOW',     (0,-1),(-1,-1), 1, C['n300']),
        ('TOPPADDING',    (0,0),(-1,-1), 10),
        ('BOTTOMPADDING', (0,0),(-1,-1), 10),
        ('LEFTPADDING',   (0,0),(-1,-1), 12),
        ('RIGHTPADDING',  (0,0),(-1,-1), 10),
    ]))
    items.append(hdr)
    items.append(Spacer(1, .2*cm))
    items.append(_s_table(day, S_val, P, FN, FB))
    items.append(Spacer(1, .15*cm))
    items.append(_m_table(day, M_val, P, FN, FB))
    items.append(Spacer(1, .15*cm))

    kar = (day.get('snowpack_analysis', '') or '').strip()
    met = (day.get('meteo_analysis',    '') or '').strip()
    mek = (day.get('risk_mechanism',    '') or '').strip()

    if not kar and not met:
        rc_list = day.get('root_causes', []) or []
        exp     = (day.get('explanation', '') or '').strip()
        if rc_list: kar = '  '.join(str(c) for c in rc_list if c)
        if exp:     mek = exp

    def _ai_cell(title, text, width):
        return Table([
            [Paragraph(title, ParagraphStyle(
                '_at', fontName=FB, fontSize=8.5,
                textColor=C['black'], leading=13))],
            [Spacer(1, .08*cm)],
            [Paragraph(text or '—', ParagraphStyle(
                '_ab', fontName=FN, fontSize=8.5,
                textColor=C['dark'], leading=13,
                alignment=TA_JUSTIFY))],
        ], colWidths=[width])

    if kar or met:
        two = Table([[
            _ai_cell('KAR ÖRTÜSÜ ANALİZİ',  kar, 8.1*cm),
            _ai_cell('METEOROLOJİK ANALİZ', met, 8.1*cm),
        ]], colWidths=[8.5*cm, 8.5*cm])
        two.setStyle(TableStyle([
            ('BACKGROUND',    (0,0),(-1,-1), C['n100']),
            ('BOX',           (0,0),(-1,-1), .4, C['n300']),
            ('LINEBETWEEN',   (0,0),(0,-1),  .4, C['n300']),
            ('TOPPADDING',    (0,0),(-1,-1), 8),
            ('BOTTOMPADDING', (0,0),(-1,-1), 8),
            ('LEFTPADDING',   (0,0),(-1,-1), 10),
            ('RIGHTPADDING',  (0,0),(-1,-1), 10),
            ('VALIGN',        (0,0),(-1,-1), 'TOP'),
        ]))
        items.append(two)

    if mek:
        items.append(Spacer(1, .1*cm))
        mek_t = Table([[
            Paragraph('FİZİKSEL MEKANİZMA', ParagraphStyle(
                '_mt', fontName=FB, fontSize=8.5,
                textColor=C['black'], leading=13)),
            Paragraph(mek, ParagraphStyle(
                '_mb', fontName=FN, fontSize=8.5,
                textColor=C['dark'], leading=13,
                alignment=TA_JUSTIFY)),
        ]], colWidths=[4.5*cm, 12.5*cm])
        mek_t.setStyle(TableStyle([
            ('BACKGROUND',    (0,0),(-1,-1), C['white']),
            ('BOX',           (0,0),(-1,-1), .4, C['n300']),
            ('LINEBEFORE',    (0,0),(0,-1),  2.5, C['black']),
            ('TOPPADDING',    (0,0),(-1,-1), 8),
            ('BOTTOMPADDING', (0,0),(-1,-1), 8),
            ('LEFTPADDING',   (0,0),(-1,-1), 10),
            ('RIGHTPADDING',  (0,0),(-1,-1), 10),
            ('VALIGN',        (0,0),(-1,-1), 'TOP'),
        ]))
        items.append(mek_t)

    return items


def _s_table(day, S_val, P, FN, FB):
    wl  = bool(day.get('weak_layer_present', False))
    dep = day.get('weak_layer_depth_cm', 0)
    gr  = day.get('weak_layer_grain_type', 'Bilinmiyor')
    sl  = bool(day.get('slab_present', False))
    th  = day.get('slab_thickness_cm', 0)
    hd  = day.get('slab_hardness_avg', 0)

    def yn(v):
        return P('Mevcut' if v else 'Yok', bold=True, size=9,
                 color=C['yes'] if v else C['no'])

    rows = [
        [P(f'S = {S_val:.3f}   |   Kar Yapısı (Snowpack)',
           bold=True, size=9, color=C['white']),
         P('Değer / Notlar', bold=True, size=8.5, color=C['white'], align=TA_RIGHT)],
        [P('Weak Layer',   bold=True, size=9, color=C['white']), yn(wl)],
        [P('  Derinlik',   size=9), P(_depth(dep))],
        [P('  Grain Type', size=9), P(str(gr))],
        [P('Slab',         bold=True, size=9, color=C['white']), yn(sl)],
        [P('  Kalınlık',   size=9), P(_thick(th))],
        [P('  Hardness',   size=9), P(_hard(hd))],
    ]
    t = Table(rows, colWidths=[5.5*cm, 11.5*cm])
    t.setStyle(TableStyle([
        ('SPAN',          (0,0),(-1,0)),
        ('BACKGROUND',    (0,0),(-1,0),  C['dark']),
        ('BACKGROUND',    (0,1),(0,1),   C['dark']),
        ('BACKGROUND',    (1,1),(1,3),   C['n100']),
        ('BACKGROUND',    (0,2),(0,3),   C['mid']),
        ('BACKGROUND',    (0,4),(0,4),   C['dark']),
        ('BACKGROUND',    (1,4),(1,6),   C['n100']),
        ('BACKGROUND',    (0,5),(0,6),   C['mid']),
        ('FONTNAME',      (0,0),(-1,-1), FN),
        ('FONTSIZE',      (0,0),(-1,-1), 9),
        ('TOPPADDING',    (0,0),(-1,-1), 6),
        ('BOTTOMPADDING', (0,0),(-1,-1), 6),
        ('LEFTPADDING',   (0,0),(-1,-1), 10),
        ('RIGHTPADDING',  (0,0),(-1,-1), 10),
        ('GRID',          (0,0),(-1,-1), .3, C['n300']),
        ('VALIGN',        (0,0),(-1,-1), 'MIDDLE'),
        ('LINEABOVE',     (0,4),(-1,4),  1, C['dark']),
    ]))
    return t


def _m_table(day, M_val, P, FN, FB):
    loading = float(day.get('loading_snow_v3',  0) or 0)
    wind    = float(day.get('wind_slab_v3',     0) or 0)
    warming = float(day.get('warming_rain_v3',  0) or 0)
    rapid   = float(day.get('rapid_loading_v3', 0) or 0)

    factors = [
        ('Loading  (24h)',  loading,  0.40),
        ('Wind Slab',       wind,     0.30),
        ('Warming / Rain',  warming,  0.60),
        ('Rapid Loading',   rapid,    0.35),
    ]

    rows = [[
        P(f'M = {M_val:.3f}   |   Meteoroloji (Meteo)',
          bold=True, size=9, color=C['white']),
        P('Skor',    bold=True, size=8.5, color=C['white'], align=TA_CENTER),
        P('Ağırlık', bold=True, size=8.5, color=C['white'], align=TA_CENTER),
        P('Katkı',   bold=True, size=8.5, color=C['white'], align=TA_CENTER),
    ]]

    bg_overrides = []
    for i, (lbl, sc, wt) in enumerate(factors):
        katki_lbl, katki_col = _katki(sc, wt)
        dom = katki_lbl == 'DOMINANT'
        rows.append([
            P(f'{lbl}  ◀' if dom else lbl, bold=dom, size=9),
            P(f'{sc:.3f}', bold=dom, size=9, align=TA_CENTER),
            P(f'{wt:.2f}', size=9, align=TA_CENTER),
            P(katki_lbl, bold=dom, size=9, color=katki_col, align=TA_CENTER),
        ])
        row_bg = C['n200'] if dom else (C['n100'] if i % 2 == 0 else C['white'])
        bg_overrides.append(('BACKGROUND', (0,i+1),(-1,i+1), row_bg))

    t = Table(rows, colWidths=[7*cm, 3*cm, 3*cm, 4*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0),(-1,0), C['dark']),
        ('FONTNAME',   (0,0),(-1,-1), FN),
        ('FONTSIZE',   (0,0),(-1,-1), 9),
        ('TOPPADDING', (0,0),(-1,-1), 6),
        ('BOTTOMPADDING',(0,0),(-1,-1), 6),
        ('LEFTPADDING', (0,0),(-1,-1), 10),
        ('RIGHTPADDING',(0,0),(-1,-1), 10),
        ('GRID',       (0,0),(-1,-1), .3, C['n300']),
        ('VALIGN',     (0,0),(-1,-1), 'MIDDLE'),
        ('ALIGN',      (1,1),(-1,-1), 'CENTER'),
    ] + bg_overrides))
    return t