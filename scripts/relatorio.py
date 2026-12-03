import io, json, os, sys
from datetime import datetime, timedelta, timezone
import logging
import matplotlib
logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
D = sys.argv[1] if len(sys.argv) > 1 else '.'
TZ = timezone(timedelta(hours=-3))
load = lambda n: json.load(open(os.path.join(D, n), encoding='utf-8'))
horario = load('horario.json')
chuva = load('chuva_diaria.json')
inmet = load('inmet_previsao.json')
avisos = [a for a in load('avisos.json') if a.get('id') != 'nenhum']
focos = [f for f in load('focos.json') if f.get('id') != 'nenhum']
agora = datetime.now(TZ)

def br(v, d=1):
    if v is None:
        return '—'
    s = f'{v:,.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')

def hora_txt(s):
    t = datetime.fromisoformat(s)
    return t.strftime('%d/%m às %Hh')
for r in horario:
    r['angstrom'] = round(r['umidade_pct'] / 20 + (27 - r['temp_c']) / 10, 2)

def nivel(i):
    return 4 if i < 2 else 3 if i < 2.5 else 2 if i < 4 else 1
NOMES = {4: 'CRÍTICO', 3: 'ALTO', 2: 'MODERADO', 1: 'BAIXO'}
CORES = {4: colors.HexColor('#b42318'), 3: colors.HexColor('#c4320a'), 2: colors.HexColor('#b54708'), 1: colors.HexColor('#067647')}

def resumo(n):
    h = horario[:n]
    pior = min(h, key=lambda r: r['angstrom'])
    mx = lambda k: max((r[k] for r in h if r.get(k) is not None), default=None)
    mn = lambda k: min((r[k] for r in h if r.get(k) is not None), default=None)
    return {'temp_max': mx('temp_c'), 'temp_min': mn('temp_c'), 'sens_max': mx('sensacao_c'), 'ur_min': mn('umidade_pct'), 'raj_max': mx('rajada_kmh'), 'vento_max': mx('vento_kmh'), 'chuva': round(sum((r['chuva_mm'] or 0 for r in h)), 1), 'prob_max': mx('prob_chuva_pct'), 'uv_max': mx('uv'), 'h_ur30': sum((r['umidade_pct'] < 30 for r in h)), 'h_risco': sum((r['angstrom'] < 2.5 for r in h)), 'ang_min': pior['angstrom'], 'pior_hora': pior['hora'], 'nivel': nivel(pior['angstrom'])}
R24, R48 = (resumo(24), resumo(48))
c = chuva[:-1]
u = c[-30:]
dias_sem = 0
for r in reversed(c):
    if (r['chuva_mm'] or 0) >= 1:
        break
    dias_sem += 1
chuva30 = round(sum((r['chuva_mm'] or 0 for r in u)), 1)
et030 = round(sum((r['et0_mm'] or 0 for r in u)), 1)
balanco = round(chuva30 - et030, 1)
ss = getSampleStyleSheet()
H1 = ParagraphStyle('h1', parent=ss['Title'], fontSize=17, leading=21, alignment=0, spaceAfter=4)
H2 = ParagraphStyle('h2', parent=ss['Heading2'], fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=5)
P = ParagraphStyle('p', parent=ss['BodyText'], fontSize=9.5, leading=13)
SM = ParagraphStyle('sm', parent=P, fontSize=8, leading=10.5, textColor=colors.HexColor('#555555'))
CELL = ParagraphStyle('cell', parent=P, fontSize=8.5, leading=11)
GRID = colors.HexColor('#d0d5dd')
HEAD = colors.HexColor('#f2f4f7')

def tabela(rows, widths, head=True, num_cols=()):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [('FONTSIZE', (0, 0), (-1, -1), 8.5), ('GRID', (0, 0), (-1, -1), 0.4, GRID), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    if head:
        st += [('BACKGROUND', (0, 0), (-1, 0), HEAD), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold')]
    for ci in num_cols:
        st.append(('ALIGN', (ci, 0), (ci, -1), 'RIGHT'))
    t.setStyle(TableStyle(st))
    return t
plt.rcParams.update({'pdf.use14corefonts': True, 'font.family': 'sans-serif', 'font.sans-serif': ['Helvetica'], 'axes.unicode_minus': False, 'pdf.compression': 9, 'font.size': 8, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e4e7ec', 'grid.linewidth': 0.6})
AZUL, LARANJA, VERDE, ROXO = ('#2e6fdb', '#e07a1f', '#2f9e6e', '#8a5cd1')
t = [datetime.fromisoformat(r['hora']) for r in horario]
nz = lambda k: [float('nan') if r.get(k) is None else r[k] for r in horario]
corte = t[min(24, len(t) - 1)]

def fmt_x(ax):
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m\n%Hh'))
    ax.axvline(corte, color='#98a2b3', lw=0.8, ls='--')
fig = plt.figure(figsize=(8.27, 11.69))
gs = fig.add_gridspec(4, 2, left=0.08, right=0.93, top=0.9, bottom=0.07, hspace=0.55, wspace=0.28, height_ratios=[1, 1, 1, 0.9])
axs = [[fig.add_subplot(gs[i, j]) for j in range(2)] for i in range(3)]
fig.text(0.08, 0.955, 'Previsão hora a hora - próximas 48 horas', fontsize=13, weight='bold')
fig.text(0.08, 0.935, 'A linha tracejada vertical marca o fim das primeiras 24 horas.', fontsize=8, color='#555555')
ax = axs[0][0]
ang = [r['angstrom'] for r in horario]
ax.axhspan(-5, 2, color='#b42318', alpha=0.08)
ax.axhspan(2, 2.5, color='#dc6803', alpha=0.08)
ax.axhspan(4, 20, color='#067647', alpha=0.07)
ax.plot(t, ang, color=AZUL, lw=1.8)
ax.set_ylim(min(1, min(ang) - 0.2), max(5, max(ang) + 0.2))
ax.set_title('Risco de fogo - índice de Angström (menor = pior)', loc='left', fontsize=9)
ax.axhline(2, color='#b42318', lw=0.8, ls='--')
ax.axhline(2.5, color='#dc6803', lw=0.8, ls='--')
fmt_x(ax)
ax = axs[0][1]
ax.plot(t, nz('temp_c'), color=AZUL, lw=1.8, label='Temperatura')
ax.plot(t, nz('sensacao_c'), color=LARANJA, lw=1.4, ls='--', label='Sensação térmica')
ax.set_title('Temperatura (°C)', loc='left', fontsize=9)
ax.legend(frameon=False, fontsize=7)
fmt_x(ax)
ax = axs[1][0]
ur = [r['umidade_pct'] for r in horario]
ax.axhspan(0, 30, color='#b42318', alpha=0.08)
ax.plot(t, ur, color=AZUL, lw=1.8)
ax.axhline(30, color='#b42318', lw=0.8, ls='--')
ax.set_ylim(min(20, min(ur) - 5), 100)
ax.set_title('Umidade relativa (%) - abaixo de 30% é crítico', loc='left', fontsize=9)
fmt_x(ax)
ax = axs[1][1]
ax.plot(t, nz('vento_kmh'), color=AZUL, lw=1.8, label='Vento médio')
ax.plot(t, nz('rajada_kmh'), color=VERDE, lw=1.4, label='Rajadas')
ax.set_ylim(bottom=0)
ax.set_title('Vento (km/h)', loc='left', fontsize=9)
ax.legend(frameon=False, fontsize=7)
fmt_x(ax)
ax = axs[2][0]
ax.bar(t, [r['chuva_mm'] or 0 for r in horario], width=1 / 24 * 0.85, color=AZUL, align='edge', label='Chuva (mm)')
ax.set_ylim(0, max(1, max((r['chuva_mm'] or 0 for r in horario)) * 1.2))
ax2 = ax.twinx()
ax2.plot(t, nz('prob_chuva_pct'), color=ROXO, lw=1.3, label='Probabilidade (%)')
ax2.set_ylim(0, 100)
ax2.grid(False)
ax2.spines['right'].set_visible(True)
ax.set_title('Chuva (mm/h, barras) e probabilidade (%, linha)', loc='left', fontsize=9)
fmt_x(ax)
ax = axs[2][1]
uv = [r['uv'] or 0 for r in horario]
ax.bar(t, uv, width=1 / 24 * 0.85, align='edge', color=['#b42318' if v >= 8 else '#dc6803' if v >= 3 else '#98a2b3' for v in uv])
ax.axhline(8, color='#b42318', lw=0.8, ls='--')
ax.set_ylim(0, max(11, max(uv) + 0.5))
ax.set_title('Índice UV (8 ou mais: muito alto)', loc='left', fontsize=9)
fmt_x(ax)
ax = fig.add_subplot(gs[3, :])
dias = [datetime.fromisoformat(r['dia']) for r in chuva]
ax.bar(dias, [r['chuva_mm'] or 0 for r in chuva], color=[AZUL] * (len(chuva) - 1) + ['#98a2b3'], width=0.8)
ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m'))
ax.set_title('Chuva diária nos últimos 60 dias (mm) - último dia parcial', loc='left', fontsize=9)
fig.text(0.08, 0.025, 'Secretaria de Meio Ambiente de Itabaianinha · Fontes: Open-Meteo, INMET, INPE', fontsize=6.5, color='#667085')
fig.text(0.93, 0.025, f'Gerado em {agora:%d/%m/%Y %H:%M} · página 2', fontsize=6.5, color='#667085', ha='right')
for row in axs:
    for a in row:
        a.tick_params(labelsize=6.5)
ax.tick_params(labelsize=6.5)
pag2 = io.BytesIO()
fig.savefig(pag2, format='pdf')
plt.close(fig)
pag2.seek(0)
from reportlab.graphics.shapes import Drawing, Polygon, Circle, String, Line, Rect, PolyLine
from reportlab.pdfbase.pdfmetrics import stringWidth
import math

def clip_poly(pts, xmin, ymin, xmax, ymax):

    def corta(pts, dentro, inter):
        out = []
        for i, b in enumerate(pts):
            a = pts[i - 1]
            if dentro(b):
                if not dentro(a):
                    out.append(inter(a, b))
                out.append(b)
            elif dentro(a):
                out.append(inter(a, b))
        return out
    for dentro, inter in ((lambda p: p[0] >= xmin, lambda a, b: (xmin, a[1] + (b[1] - a[1]) * (xmin - a[0]) / (b[0] - a[0]))), (lambda p: p[0] <= xmax, lambda a, b: (xmax, a[1] + (b[1] - a[1]) * (xmax - a[0]) / (b[0] - a[0]))), (lambda p: p[1] >= ymin, lambda a, b: (a[0] + (b[0] - a[0]) * (ymin - a[1]) / (b[1] - a[1]), ymin)), (lambda p: p[1] <= ymax, lambda a, b: (a[0] + (b[0] - a[0]) * (ymax - a[1]) / (b[1] - a[1]), ymax))):
        if not pts:
            break
        pts = corta(pts, dentro, inter)
    return pts

def mapa_focos(largura):
    LAT0, LON0, RVIEW, ITA = (-11.2733, -37.7906, 56, '2803005')
    w, h = (largura, largura * 0.72)
    k = min(w, h) / 2 / RVIEW
    cosl = math.cos(math.radians(LAT0))
    P = lambda lon, lat: (w / 2 + (lon - LON0) * 111.32 * cosl * k, h / 2 + (lat - LAT0) * 110.57 * k)
    d = Drawing(w, h + 16)
    d.add(Rect(0, 16, w, h, fillColor=colors.white, strokeColor=None))
    mun = []
    try:
        mun = load('municipios.json')
    except Exception:
        pass
    cinza = colors.HexColor('#98a2b3')
    for r in mun:
        pts = [P(*map(float, c.split(','))) for c in str(r['contorno']).split(';')]
        pts = clip_poly(pts, 0, 0, w, h)
        if len(pts) < 3:
            continue
        ita = str(r['codigo']) == ITA
        fill = colors.HexColor('#d0d5dd') if ita else colors.HexColor('#f2f4f7') if r['uf'] == 'SE' else colors.HexColor('#fbfbfc')
        d.add(Polygon([v for p in pts for v in (p[0], p[1] + 16)], fillColor=fill, strokeColor=cinza, strokeWidth=1.2 if ita else 0.4))
    for km in (10, 25, 50):
        n = 120
        anel = [(w / 2 + km * k * math.cos(2 * math.pi * i / n), h / 2 + 16 + km * k * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
        anel = [p for p in anel if 0 <= p[0] <= w and 16 <= p[1] <= h + 16]
        if len(anel) > 1:
            d.add(PolyLine([v for p in anel for v in p], strokeColor=colors.HexColor('#667085'), strokeWidth=0.6, strokeDashArray=[3, 2]))
        if h / 2 + km * k < h - 4:
            d.add(String(w / 2 + 3, h / 2 + 16 + km * k + 2, f'{km} km', fontSize=6.5, fillColor=colors.HexColor('#475467'), fontName='Helvetica'))
    caixas, vistos = ([], set())
    nomes = []
    for r in mun:
        if r['codigo'] in vistos:
            continue
        vistos.add(r['codigo'])
        x, y = P(float(r['lon_centro']), float(r['lat_centro']))
        if 15 < x < w - 15 and 8 < y < h - 8:
            nomes.append((str(r['codigo']) != ITA, math.hypot(x - w / 2, y - h / 2), x, y, r['nome'], str(r['codigo']) == ITA))
    for _, _, x, y, nome, ita in sorted(nomes):
        fs = 7.5 if ita else 6
        fn = 'Helvetica-Bold' if ita else 'Helvetica'
        tw = stringWidth(nome, fn, fs)
        bx = (x - tw / 2 - 2, y - 2, x + tw / 2 + 2, y + fs)
        if any((bx[0] < c[2] and c[0] < bx[2] and (bx[1] < c[3]) and (c[1] < bx[3]) for c in caixas)):
            continue
        caixas.append(bx)
        d.add(String(x, y + 16, nome, fontSize=fs, fontName=fn, textAnchor='middle', fillColor=colors.HexColor('#344054')))

    def cor_foco(f):
        idade = (agora - datetime.fromisoformat(f['data_hora']).replace(tzinfo=TZ)).total_seconds() / 3600
        return colors.HexColor('#d92d20') if idade <= 24 else colors.HexColor('#f79009') if idade <= 48 else colors.HexColor('#98a2b3')
    for f in sorted(focos, key=lambda f: f['data_hora']):
        x, y = P(f['lon'], f['lat'])
        if 0 <= x <= w and 0 <= y <= h:
            d.add(Circle(x, y + 16, 3.2, fillColor=cor_foco(f), strokeColor=colors.white, strokeWidth=0.6))
    d.add(Circle(w / 2, h / 2 + 16, 2, fillColor=colors.black, strokeColor=None))
    d.add(Rect(0, 16, w, h, fillColor=None, strokeColor=cinza, strokeWidth=0.6))
    d.add(Polygon([w - 14, h + 6, w - 18, h - 6, w - 14, h - 3, w - 10, h - 6], fillColor=colors.HexColor('#344054'), strokeColor=None))
    d.add(String(w - 14, h - 15, 'N', fontSize=7, textAnchor='middle', fillColor=colors.HexColor('#344054'), fontName='Helvetica'))
    d.add(Line(8, 24, 8 + 10 * k, 24, strokeColor=colors.black, strokeWidth=1.2))
    d.add(String(8 + 5 * k, 27, '10 km', fontSize=6.5, textAnchor='middle', fontName='Helvetica'))
    x = 0
    for txt, cor in (('Foco nas últimas 24 h', '#d92d20'), ('24 a 48 h', '#f79009'), ('48 a 72 h', '#98a2b3')):
        d.add(Circle(x + 4, 6, 3.2, fillColor=colors.HexColor(cor), strokeColor=None))
        d.add(String(x + 10, 3.5, txt, fontSize=7, fillColor=colors.HexColor('#344054'), fontName='Helvetica'))
        x += 20 + stringWidth(txt, 'Helvetica', 7)
    d.add(Rect(x, 2.5, 9, 7, fillColor=colors.HexColor('#d0d5dd'), strokeColor=cinza, strokeWidth=0.6))
    d.add(String(x + 13, 3.5, 'Itabaianinha · limites municipais: IBGE', fontSize=7, fillColor=colors.HexColor('#344054'), fontName='Helvetica'))
    return d
out = os.path.join(D, 'relatorio.pdf')

def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 7.5)
    canvas.setFillColor(colors.HexColor('#667085'))
    canvas.drawString(1.6 * cm, 1.0 * cm, 'Secretaria de Meio Ambiente de Itabaianinha · Fontes: Open-Meteo, INMET, INPE')
    canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f'Gerado em {agora:%d/%m/%Y %H:%M} · página {(1 if doc.page == 1 else doc.page + 1)}')
    canvas.restoreState()
texto = io.BytesIO()
doc = SimpleDocTemplate(texto, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm, title='Boletim meteorológico e de risco de queimadas - Itabaianinha (SE)', author='Secretaria de Meio Ambiente de Itabaianinha')
W = A4[0] - 3.2 * cm
s = []
s.append(Paragraph('Boletim meteorológico e de risco de queimadas', H1))
s.append(Paragraph(f"<b>Itabaianinha (SE)</b> · Secretaria de Meio Ambiente · gerado em {agora:%d/%m/%Y às %Hh%M} · previsão a partir de {hora_txt(horario[0]['hora'])} (horário local)", P))
s.append(Spacer(1, 8))

def caixa_risco(r, n):
    cor = CORES[r['nivel']]
    txt = f"<font size=8 color='#555555'>PRÓXIMAS {n} HORAS</font><br/><font size=15 color='#{cor.hexval()[2:]}'><b>Risco {NOMES[r['nivel']].lower()}</b></font><br/>Índice de Angström mínimo <b>{br(r['ang_min'], 2)}</b> ({hora_txt(r['pior_hora'])}).<br/>{r['h_risco']} de {n} h com risco alto ou crítico · {r['h_ur30']} h com umidade &lt; 30%."
    return Paragraph(txt, ParagraphStyle('rk', parent=P, leading=15))
rk = Table([[caixa_risco(R24, 24), caixa_risco(R48, 48)]], colWidths=[W / 2 - 3, W / 2 - 3])
rk.setStyle(TableStyle([('BOX', (0, 0), (0, 0), 0.6, GRID), ('BOX', (1, 0), (1, 0), 0.6, GRID), ('LINEBEFORE', (0, 0), (0, 0), 4, CORES[R24['nivel']]), ('LINEBEFORE', (1, 0), (1, 0), 4, CORES[R48['nivel']]), ('LEFTPADDING', (0, 0), (-1, -1), 9), ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 8), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
s.append(rk)
s.append(Paragraph('Resumo da previsão', H2))
linhas = [['', 'Próximas 24 h', 'Próximas 48 h'], ['Temperatura máxima / mínima (°C)', f"{br(R24['temp_max'])} / {br(R24['temp_min'])}", f"{br(R48['temp_max'])} / {br(R48['temp_min'])}"], ['Sensação térmica máxima (°C)', br(R24['sens_max']), br(R48['sens_max'])], ['Umidade relativa mínima (%)', br(R24['ur_min'], 0), br(R48['ur_min'], 0)], ['Horas com umidade abaixo de 30%', str(R24['h_ur30']), str(R48['h_ur30'])], ['Rajada máxima / vento médio máx. (km/h)', f"{br(R24['raj_max'], 0)} / {br(R24['vento_max'], 0)}", f"{br(R48['raj_max'], 0)} / {br(R48['vento_max'], 0)}"], ['Chuva prevista total (mm)', br(R24['chuva']), br(R48['chuva'])], ['Probabilidade máxima de chuva (%)', br(R24['prob_max'], 0), br(R48['prob_max'], 0)], ['Índice UV máximo', br(R24['uv_max']), br(R48['uv_max'])]]
s.append(tabela(linhas, [W * 0.5, W * 0.25, W * 0.25], num_cols=(1, 2)))
s.append(Paragraph('Seca e chuva recente', H2))
s.append(tabela([['Dias seguidos sem chuva (&lt; 1 mm, até ontem)'.replace('&lt;', '<'), f'{dias_sem} dias'], ['Chuva nos últimos 30 dias', f'{br(chuva30)} mm'], ['Evapotranspiração (ET0) em 30 dias', f'{br(et030, 0)} mm'], ['Balanço hídrico em 30 dias (chuva menos ET0)', f"{('+' if balanco > 0 else '')}{br(balanco)} mm"]], [W * 0.75, W * 0.25], head=False, num_cols=(1,)))
s.append(Paragraph('Avisos meteorológicos do INMET', H2))
if not avisos:
    s.append(Paragraph('Nenhum aviso do INMET ativo ou previsto para Itabaianinha no momento da geração.', P))
else:
    rows = [['Situação', 'Evento', 'Severidade', 'Início', 'Fim', 'Riscos']]
    for a in avisos:
        rows.append([a['quando'], Paragraph(a['evento'] or '', CELL), a['severidade'] or '', a['inicio'] or '', a['fim'] or '', Paragraph(a['riscos'] or '', CELL)])
    s.append(tabela(rows, [W * 0.1, W * 0.17, W * 0.14, W * 0.14, W * 0.14, W * 0.31]))
s.append(Paragraph('Previsão oficial do INMET por período', H2))
rows = [['Dia', 'Período', 'Tempo', 'Mín °C', 'Máx °C', 'UR mín %', 'UR máx %', 'Vento']]
for r in inmet:
    rows.append([datetime.fromisoformat(r['dia']).strftime('%d/%m'), r['periodo'], Paragraph(r['resumo'] or '', CELL), r['temp_min_c'], r['temp_max_c'], r['umidade_min_pct'], r['umidade_max_pct'], f"{r['dir_vento'] or ''} {(r['int_vento'] or '').lower()}"])
s.append(tabela(rows, [W * 0.08, W * 0.1, W * 0.26, W * 0.09, W * 0.09, W * 0.1, W * 0.1, W * 0.18], num_cols=(3, 4, 5, 6)))
s.append(PageBreak())
s.append(Paragraph('Focos de calor detectados por satélite (INPE) – raio de 50 km, últimas 72 h', H2))
if not focos:
    s.append(Paragraph('Nenhum foco de calor detectado no raio de 50 km nas últimas 72 horas.', P))
else:
    mais = min(focos, key=lambda f: f['distancia_km'])
    s.append(Paragraph(f"<b>{len(focos)}</b> detecções em {len({(f['municipio'], f['uf']) for f in focos})} município(s); a mais próxima a <b>{br(mais['distancia_km'])} km</b> ({mais['municipio']}/{mais['uf']}). Um mesmo incêndio pode gerar várias detecções.", P))
    s.append(Spacer(1, 6))
    s.append(mapa_focos(W))
    s.append(Spacer(1, 8))
    rows = [['Data e hora', 'Município', 'UF', 'Distância (km)', 'Satélite', 'Lat, lon']]
    for f in focos[:60]:
        rows.append([datetime.fromisoformat(f['data_hora']).strftime('%d/%m %H:%M'), f['municipio'], f['uf'], br(f['distancia_km']), f['satelite'], f"{br(f['lat'], 4)}; {br(f['lon'], 4)}"])
    s.append(tabela(rows, [W * 0.15, W * 0.22, W * 0.13, W * 0.14, W * 0.14, W * 0.22], num_cols=(3,)))
s.append(Paragraph('Como ler este boletim', H2))
s.append(Paragraph(f"<b>Índice de Angström</b> = umidade relativa / 20 + (27 menos a temperatura) / 10, calculado hora a hora. Abaixo de 2,0: risco crítico; 2,0 a 2,5: alto; 2,5 a 4,0: moderado; acima de 4,0: baixo. O nível de cada período usa a pior hora. Previsão horária: {horario[0].get('fonte', 'Open-Meteo')}. Chuva recente: Open-Meteo (modelos numéricos para o ponto -11,27; -37,79; a chuva recente é estimativa de modelo). Previsão por período e avisos: INMET. Focos de calor: INPE, Programa Queimadas. A estação automática do INMET em Itabaianinha (A417) está fora de operação.", SM))
doc.build(s, onFirstPage=rodape, onLaterPages=rodape)
texto.seek(0)
from pypdf import PdfReader, PdfWriter
rt, rg = (PdfReader(texto), PdfReader(pag2))
w = PdfWriter()
w.add_page(rt.pages[0])
w.add_page(rg.pages[0])
for pg in rt.pages[1:]:
    w.add_page(pg)
for pg in w.pages:
    pg.compress_content_streams()
w.add_metadata({'/Title': 'Boletim meteorológico e de risco de queimadas - Itabaianinha (SE)', '/Author': 'Secretaria de Meio Ambiente de Itabaianinha'})
with open(out, 'wb') as f:
    w.write(f)
print('relatorio.pdf', os.path.getsize(out), 'bytes')
