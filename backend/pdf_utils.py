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
                from reportlab.pdfbase.pdfmetrics import registerFontFamily
                registerFontFamily('F', normal='F', bold='FB', italic='F', boldItalic='FB')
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
    risk_data=None, pro_data=None, selected_date=None,
):
    """
    Raporu düzenli bir belge olarak dizer: numaralı bölümler, düz metin, ince çizgili tablolar,
    açıklamalı şekiller, her sayfada üst bilgi ve "Sayfa X / Y". PDF düzenlemeye kapalıdır.
    (chart_paths / niviz_image_path kullanılmaz: grafikler veriden çizilir, ekran görüntüsü yoktur.)
    """
    try:
        FN, FB = _font()
        metadata = metadata or {}
        ra = agent_results.get('risk_assessment', {}) or {}
        hrd = ra.get('high_risk_days', []) or []
        S = _Styles(FN, FB)
        station = _clean_station(metadata.get('station_name', '') or '—')

        doc = SimpleDocTemplate(
            str(pdf_path), pagesize=A4,
            leftMargin=MARGIN_X, rightMargin=MARGIN_X, topMargin=2.6 * cm, bottomMargin=2.2 * cm,
            title='Çığ Risk Analizi Raporu', author='MeteoSens', subject=station,
            encrypt=_read_only(),
        )
        TW = doc.width
        story = []

        # ── Başlık ─────────────────────────────────────────
        story.append(Paragraph('Çığ Risk Analizi Raporu', S.title))
        story.append(Paragraph(f'{station} · {_fmt_range(metadata.get("date_range", ""))}', S.subtitle))
        story.append(HRFlowable(width=TW, thickness=0.8, color=C['n300'], spaceBefore=2, spaceAfter=14))

        # ── 1. Rapor bilgileri ─────────────────────────────
        story.append(Paragraph('1. Rapor Bilgileri', S.h1))
        info = [
            ('Bölge', station),
            ('Konum', _fmt_coords(metadata.get('coordinates', ''))),
            ('Eğim', _fmt_num(metadata.get('slope'), '°', 1)),
            ('Yamacın baktığı yön', metadata.get('aspect') or '—'),
            ('Analiz dönemi', _fmt_range(metadata.get('date_range', ''))),
            ('Raporlanan gün', _fmt_date(selected_date) if selected_date else '—'),
            ('Rapor tarihi', datetime.now().strftime('%d.%m.%Y %H:%M')),
        ]
        story.append(_kv_table(info, S, [4.6 * cm, TW - 4.6 * cm]))

        # ── 2. Özet ────────────────────────────────────────
        story.append(Paragraph('2. Özet', S.h1))
        for txt in (ra.get('summary'), ra.get('overall_assessment')):
            if txt and str(txt).strip():
                story.append(Paragraph(_esc(txt), S.body))
        if hrd:
            top = max(hrd, key=lambda d: float(d.get('risk_score', 0) or 0))
            top100 = float(top.get('risk_score', 0) or 0) * 10
            facts = [
                ('Kritik saat sayısı', str(len(hrd))),
                ('En yüksek risk', f'{top100:.0f} / 100 ({_level_tr(top100)})'),
                ('En kritik zaman', f'{_fmt_date(top.get("date"))} {top.get("time", "")}'.strip()),
                ('Baskın etken', _dominant(top)),
            ]
            story.append(_kv_table(facts, S, [4.6 * cm, TW - 4.6 * cm]))
        else:
            story.append(Paragraph('Analiz döneminde kritik düzeyde (80 ve üstü) risk bulunmadı.', S.body))

        # ── 3. Kritik saatler ──────────────────────────────
        sec = 3
        if hrd:
            story.append(Paragraph(f'{sec}. Kritik Saatler', S.h1))
            story.append(Paragraph('Risk skoru 80 ve üzerinde olan saatler aşağıda listelenmiştir.', S.body))
            head = ['No', 'Tarih ve saat', 'Risk (0–100)', 'Düzey', 'S (kar)', 'M (meteoroloji)', 'Baskın etken']
            rows = [[Paragraph(h, S.th) for h in head]]
            for n, d in enumerate(hrd, 1):
                r100 = float(d.get('risk_score', 0) or 0) * 10
                rows.append([
                    Paragraph(str(n), S.tdc),
                    Paragraph(f'{_fmt_date(d.get("date"))} {d.get("time", "")}', S.td),
                    Paragraph(f'{r100:.1f}', S.tdc),
                    Paragraph(f'<font color="#{_rcol(r100).hexval()[2:]}">{_level_tr(r100)}</font>', S.tdc),
                    Paragraph(f'{float(d.get("S_score", 0) or 0):.3f}', S.tdc),
                    Paragraph(f'{float(d.get("M_score", 0) or 0):.3f}', S.tdc),
                    Paragraph(_dominant(d), S.td),
                ])
            w = [1.0, 3.2, 2.2, 1.9, 1.7, 2.6]
            w = [x * cm for x in w] + [TW - sum(x * cm for x in w)]
            story.append(_grid_table(rows, w))
            sec += 1

        # ── 4. Grafikler ───────────────────────────────────
        if risk_data:
            try:
                from report_charts import build_report_figures
                figs = build_report_figures(risk_data, pro_data, selected_date, TW, FN, FB)
            except Exception as e:
                logger.warning(f'Grafikler çizilemedi: {e}')
                figs = []
            if figs:
                intro = [Paragraph(f'{sec}. Grafikler', S.h1), Paragraph(
                    'Şekiller raporlanan gün ile önceki ve sonraki günün saatlik verisinden çizilmiştir; '
                    'raporlanan gün gri alanla gösterilir.', S.body)]
                for n, (fl, cap) in enumerate(figs, 1):
                    block = [fl, Paragraph(f'<b>Şekil {n}.</b> {_esc(cap)}', S.caption)]
                    story.append(KeepTogether((intro if n == 1 else []) + block))
                sec += 1

        # ── 5. Kritik saat analizleri ──────────────────────
        if hrd:
            story.append(Paragraph(f'{sec}. Kritik Saat Analizleri', S.h1))
            for n, d in enumerate(hrd, 1):
                story.extend(_day_section(d, f'{sec}.{n}', S, TW))
            sec += 1

        # ── 6. Yöntem ve notlar ────────────────────────────
        story.append(Paragraph(f'{sec}. Yöntem ve Notlar', S.h1))
        story.append(Paragraph(
            'Kar örtüsü SNOWPACK modeliyle saatlik olarak hesaplanmıştır; meteorolojik girdiler NASA POWER ve '
            'Open-Meteo kaynaklarından alınmıştır. <b>S</b> kar örtüsünün yapısından (zayıf tabaka ve levha) gelen '
            'kararsızlığı, <b>M</b> kar yüklenmesi, rüzgâr ve ısınma gibi meteorolojik tetikleyicileri 0–1 arasında '
            'ölçer; nihai risk <b>R</b> bu ikisinden 0–100 ölçeğinde hesaplanır. 80 ve üzeri kritik kabul edilir. '
            'Değerlendirme metinleri yapay zekâ destekli analizle üretilmiştir ve uzman görüşünün yerini tutmaz.',
            S.body))

        doc.build(story, canvasmaker=_canvas_factory(station, FN))
        logger.info(f'PDF olusturuldu: {pdf_path}')
        return True

    except Exception as e:
        logger.error(f'PDF hatasi: {e}')
        import traceback; traceback.print_exc()
        return False


# ───────────────────────── yardımcılar ─────────────────────────

MARGIN_X = 2.5 * cm
TEXT = colors.HexColor('#1a1a1a')
GRAY = colors.HexColor('#6b6b6b')
LINE = colors.HexColor('#bdbdbd')
HEAD_BG = colors.HexColor('#efefef')


class _Styles:
    def __init__(self, FN, FB):
        base = dict(fontName=FN, textColor=TEXT, allowWidows=0, allowOrphans=0)
        self.title = ParagraphStyle('title', **{**base, 'fontName': FB}, fontSize=20, leading=25, spaceAfter=3)
        self.subtitle = ParagraphStyle('subtitle', **{**base, 'textColor': GRAY}, fontSize=11, leading=15)
        self.h1 = ParagraphStyle('h1', **{**base, 'fontName': FB}, fontSize=13, leading=17,
                                 spaceBefore=14, spaceAfter=6, keepWithNext=1)
        self.h2 = ParagraphStyle('h2', **{**base, 'fontName': FB}, fontSize=11, leading=15,
                                 spaceBefore=10, spaceAfter=4, keepWithNext=1)
        self.body = ParagraphStyle('body', **base, fontSize=10, leading=14.5, alignment=TA_JUSTIFY, spaceAfter=6)
        self.caption = ParagraphStyle('caption', **{**base, 'textColor': GRAY}, fontSize=8.5, leading=12,
                                      spaceBefore=3, spaceAfter=12)
        self.th = ParagraphStyle('th', **{**base, 'fontName': FB}, fontSize=8.8, leading=11.5)
        self.td = ParagraphStyle('td', **base, fontSize=9, leading=12)
        self.tdc = ParagraphStyle('tdc', **base, fontSize=9, leading=12, alignment=TA_CENTER)
        self.key = ParagraphStyle('key', **{**base, 'textColor': GRAY}, fontSize=9.5, leading=13)
        self.val = ParagraphStyle('val', **base, fontSize=9.5, leading=13)


def _read_only():
    """Yazdırılabilir, kopyalanabilir ama düzenlenemez PDF."""
    try:
        import secrets
        from reportlab.lib.pdfencrypt import StandardEncryption
        return StandardEncryption(userPassword='', ownerPassword=secrets.token_hex(16),
                                  canPrint=1, canModify=0, canCopy=1, canAnnotate=0, strength=128)
    except Exception as e:
        logger.warning(f'PDF korumasi eklenemedi: {e}')
        return None


def _canvas_factory(station, FN):
    """Her sayfaya üst bilgi (ilk sayfa hariç) ve 'Sayfa X / Y' yazan tuval."""
    from reportlab.pdfgen.canvas import Canvas

    class _NumberedCanvas(Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for st in self._pages:
                self.__dict__.update(st)
                self._decorate(total)
                super().showPage()
            super().save()

        def _decorate(self, total):
            w, h = A4
            n = self._pageNumber
            self.saveState()
            self.setFillColor(GRAY)
            self.setFont(FN, 8)
            if n > 1:
                self.drawString(MARGIN_X, h - 1.6 * cm, f'Çığ Risk Analizi Raporu · {station}')
                self.drawRightString(w - MARGIN_X, h - 1.6 * cm, datetime.now().strftime('%d.%m.%Y'))
                self.setStrokeColor(LINE); self.setLineWidth(0.5)
                self.line(MARGIN_X, h - 1.75 * cm, w - MARGIN_X, h - 1.75 * cm)
            self.drawCentredString(w / 2, 1.2 * cm, f'Sayfa {n} / {total}')
            self.restoreState()

    return _NumberedCanvas


def _kv_table(pairs, S, widths):
    rows = [[Paragraph(_esc(k), S.key), Paragraph(_esc(v), S.val)] for k, v in pairs]
    t = Table(rows, colWidths=widths, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, -1), 0.4, LINE),
        ('LINEABOVE', (0, 0), (-1, 0), 0.4, LINE),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    t.spaceAfter = 8
    return t


def _grid_table(rows, widths, repeat=1):
    t = Table(rows, colWidths=widths, repeatRows=repeat, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HEAD_BG),
        ('GRID', (0, 0), (-1, -1), 0.4, LINE),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 5), ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    t.spaceAfter = 10
    return t


def _day_section(d, num, S, TW):
    r100 = float(d.get('risk_score', 0) or 0) * 10
    head = Paragraph(f'{num} {_fmt_date(d.get("date"))} {d.get("time", "")} — risk {r100:.0f} / 100 '
                     f'({_level_tr(r100)})', S.h2)

    wl = bool(d.get('weak_layer_present', False))
    sl = bool(d.get('slab_present', False))
    snow = [
        [Paragraph('Kar örtüsü', S.th), Paragraph(f'S = {float(d.get("S_score", 0) or 0):.3f}', S.th)],
        [Paragraph('Zayıf tabaka', S.td), Paragraph('Var' if wl else 'Yok', S.td)],
        [Paragraph('Zayıf tabaka derinliği', S.td), Paragraph(_fmt_num(d.get('weak_layer_depth_cm'), ' cm', 1) if wl else '—', S.td)],
        [Paragraph('Tane tipi', S.td), Paragraph(_grain_name(d.get('weak_layer_grain_type')) if wl else '—', S.td)],
        [Paragraph('Levha (slab)', S.td), Paragraph('Var' if sl else 'Yok', S.td)],
        [Paragraph('Levha kalınlığı', S.td), Paragraph(_fmt_num(d.get('slab_thickness_cm'), ' cm', 1) if sl else '—', S.td)],
        [Paragraph('Levha sertliği', S.td), Paragraph(_hardness_name(d.get('slab_hardness_avg')) if sl else '—', S.td)],
    ]
    met = [[Paragraph(f'Meteoroloji (M = {float(d.get("M_score", 0) or 0):.3f})', S.th),
            Paragraph('Skor', S.th), Paragraph('Katkı', S.th)]]
    for key, name, wt in FACTORS:
        sc = float(d.get(key, 0) or 0)
        met.append([Paragraph(name, S.td), Paragraph(f'{sc:.3f}', S.tdc), Paragraph(_katki_tr(sc * wt), S.td)])

    gap = 0.4 * cm
    lw = (TW - gap) * 0.48
    rw = TW - gap - lw
    left = _grid_table(snow, [lw * 0.58, lw * 0.42])
    right = _grid_table(met, [rw * 0.52, rw * 0.2, rw * 0.28])
    pair = Table([[left, '', right]], colWidths=[lw, gap, rw], hAlign='LEFT')
    pair.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                              ('TOPPADDING', (0, 0), (-1, -1), 0), ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
                              ('VALIGN', (0, 0), (-1, -1), 'TOP')]))

    out = [KeepTogether([head, pair, Spacer(1, 0.25 * cm)])]
    kar = (d.get('snowpack_analysis') or '').strip()
    mete = (d.get('meteo_analysis') or '').strip()
    mek = (d.get('risk_mechanism') or '').strip()
    if not kar and not mete:
        rc = d.get('root_causes') or []
        kar = ' '.join(str(c) for c in rc if c)
        mek = mek or (d.get('explanation') or '').strip()
    for label, txt in (('Kar örtüsü değerlendirmesi.', kar), ('Meteorolojik değerlendirme.', mete),
                       ('Fiziksel mekanizma.', mek)):
        if txt:
            out.append(Paragraph(f'<b>{label}</b> {_esc(txt)}', S.body))
    return out


FACTORS = [
    ('loading_snow_v3', 'Kar yüklenmesi (24 sa)', 0.40),
    ('wind_slab_v3', 'Rüzgâr levhası', 0.30),
    ('warming_rain_v3', 'Isınma / yağmur', 0.60),
    ('rapid_loading_v3', 'Hızlı yüklenme', 0.35),
]


def _level_tr(v):
    if v >= 80: return 'Kritik'
    if v >= 60: return 'Yüksek'
    if v >= 40: return 'Orta'
    if v >= 20: return 'Düşük'
    return 'Güvenli'


def _dominant(d):
    best = max(FACTORS, key=lambda f: float(d.get(f[0], 0) or 0) * f[2])
    return best[1] if float(d.get(best[0], 0) or 0) > 0 else '—'


def _katki_tr(v):
    if v >= 0.50: return 'Baskın'
    if v >= 0.25: return 'Yüksek'
    if v >= 0.10: return 'Orta'
    if v > 0.01: return 'Düşük'
    return 'Çok düşük'


GRAINS = {1: 'Yeni kar (PP)', 2: 'Ayrışmış kar (DF)', 3: 'Yuvarlak taneler (RG)', 4: 'Köşeli taneler (FC)',
          5: 'Derin kırağı (DH)', 6: 'Yüzey kırağısı (SH)', 7: 'Erime-donma (MF)', 8: 'Buz (IF)', 9: 'Graupel (PPgp)'}


def _grain_name(g):
    if g is None or g == '':
        return '—'
    s = str(g).strip().upper()
    for code, name in (('PP', 1), ('DF', 2), ('RG', 3), ('FC', 4), ('DH', 5), ('SH', 6), ('MF', 7), ('IF', 8)):
        if s.startswith(code):
            return GRAINS[name]
    try:
        return GRAINS.get(int(float(s)) // 100, f'Kod {s}')
    except ValueError:
        return str(g)


def _hardness_name(h):
    try:
        v = abs(float(h))
    except (TypeError, ValueError):
        return '—'
    if v < 0.5:
        return '—'
    names = {1: 'Çok yumuşak (F)', 2: 'Yumuşak (4F)', 3: 'Orta (1F)', 4: 'Sert (P)', 5: 'Çok sert (K)', 6: 'Buz'}
    return f'{names.get(min(6, max(1, round(v))), "")} · {v:.1f}'


def _fmt_date(v):
    if not v:
        return '—'
    s = str(v)[:10]
    try:
        return datetime.strptime(s, '%Y-%m-%d').strftime('%d.%m.%Y')
    except ValueError:
        return str(v)


def _fmt_range(r):
    parts = [p.strip() for p in str(r or '').replace('->', '→').split('→')]
    if len(parts) == 2:
        return f'{_fmt_date(parts[0])} – {_fmt_date(parts[1])}'
    return str(r) if r else '—'


def _fmt_coords(c):
    try:
        lat, lon = [float(x) for x in str(c).split(',')[:2]]
        return f'{lat:.4f}° K, {lon:.4f}° D'
    except Exception:
        return str(c) if c else '—'


def _fmt_num(v, unit='', nd=1):
    try:
        return f'{float(v):.{nd}f}{unit}'
    except (TypeError, ValueError):
        return '—'


def _clean_station(name):
    """'Bölge #3 (Kuzey, 37.9°)' → 'Bölge #3'; eğim ve yön zaten ayrıca yazılır."""
    import re
    return re.sub(r'\s*\([^)]*\)\s*$', '', str(name)).strip() or str(name)


def _esc(t):
    from xml.sax.saxutils import escape
    return escape(str(t)).replace('\n', '<br/>')
