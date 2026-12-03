import json, os, sys
from datetime import datetime, timedelta, timezone
D = sys.argv[1] if len(sys.argv) > 1 else '.'
TZ = timezone(timedelta(hours=-3))
load = lambda n: json.load(open(os.path.join(D, n), encoding='utf-8'))
horario = load('horario.json')
chuva = load('chuva_diaria.json')
avisos = [a for a in load('avisos.json') if a.get('id') != 'nenhum']
focos = [f for f in load('focos.json') if f.get('id') != 'nenhum']
inmet = load('inmet_previsao.json')
PAINEL = os.environ.get('PAINEL_URL') or 'https://claude.ai/artifact/MNB9yCC5fGRPqqvFdhLAEQ'
agora = datetime.now(TZ)

def br(v, d=1):
    if v is None:
        return '—'
    s = f'{v:,.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')
for r in horario:
    r['angstrom'] = round(r['umidade_pct'] / 20 + (27 - r['temp_c']) / 10, 2)
NOMES = {4: 'CRÍTICO', 3: 'ALTO', 2: 'MODERADO', 1: 'BAIXO'}

def resumo(n):
    h = horario[:n]
    pior = min(h, key=lambda r: r['angstrom'])
    i = pior['angstrom']
    return {'nivel': 4 if i < 2 else 3 if i < 2.5 else 2 if i < 4 else 1, 'ang': i, 'hora': datetime.fromisoformat(pior['hora']).strftime('%d/%m às %Hh'), 'tmax': max((r['temp_c'] for r in h)), 'urmin': min((r['umidade_pct'] for r in h)), 'raj': max((r['rajada_kmh'] for r in h if r.get('rajada_kmh') is not None), default=None), 'chuva': sum((r['chuva_mm'] or 0 for r in h)), 'uv': max((r['uv'] or 0 for r in h)), 'h30': sum((r['umidade_pct'] < 30 for r in h))}
a, b = (resumo(24), resumo(48))
c = chuva[:-1]
u = c[-30:]
dias = 0
for r in reversed(c):
    if (r['chuva_mm'] or 0) >= 1:
        break
    dias += 1
ch30 = sum((r['chuva_mm'] or 0 for r in u))
bal = ch30 - sum((r['et0_mm'] or 0 for r in u))
periodo = 'manhã' if agora.hour < 12 else 'tarde'
assunto = f"Boletim de risco de queimadas · Itabaianinha · {agora:%d/%m} ({periodo}) · risco {NOMES[a['nivel']].lower()} nas próximas 24 h"
linhas = [('Nível de risco de queimadas', f"<b>{NOMES[a['nivel']]}</b>", f"<b>{NOMES[b['nivel']]}</b>"), ('Índice de Angström mínimo (hora)', f"{br(a['ang'], 2)} ({a['hora']})", f"{br(b['ang'], 2)} ({b['hora']})"), ('Temperatura máxima', f"{br(a['tmax'])} °C", f"{br(b['tmax'])} °C"), ('Umidade relativa mínima', f"{a['urmin']}%", f"{b['urmin']}%"), ('Horas com umidade abaixo de 30%', str(a['h30']), str(b['h30'])), ('Rajada máxima', f"{br(a['raj'], 0)} km/h" if a['raj'] is not None else 'não disponível', f"{br(b['raj'], 0)} km/h" if b['raj'] is not None else 'não disponível'), ('Chuva prevista', f"{br(a['chuva'])} mm", f"{br(b['chuva'])} mm"), ('Índice UV máximo', br(a['uv']), br(b['uv']))]
tab = ''.join((f'<tr><td>{x}</td><td>{y}</td><td>{z}</td></tr>' for x, y, z in linhas))
if avisos:
    av = '<ul>' + ''.join((f"<li><b>{x['evento']}</b> ({x['severidade']}) · {x['quando'].lower()}, de {x['inicio']} a {x['fim']}</li>" for x in avisos)) + '</ul>'
else:
    av = '<p>Nenhum aviso do INMET ativo ou previsto para Itabaianinha.</p>'
if focos:
    mais = min(focos, key=lambda f: f['distancia_km'])
    fc = f"""<p><b>{len(focos)}</b> focos de calor detectados por satélite nas últimas 72 h num raio de 50 km; o mais próximo a <b>{br(mais['distancia_km'])} km</b> ({mais['municipio']}/{mais['uf']}).</p><table border="1" cellpadding="5" cellspacing="0"><tr><th>Data e hora</th><th>Município</th><th>Distância</th><th>Satélite</th></tr>""" + ''.join((f"<tr><td>{datetime.fromisoformat(f['data_hora']):%d/%m %H:%M}</td><td>{f['municipio']}/{f['uf']}</td><td>{br(f['distancia_km'])} km</td><td>{f['satelite']}</td></tr>" for f in focos[:15])) + '</table>' + ('<p>(mostrando os 15 mais recentes)</p>' if len(focos) > 15 else '')
else:
    fc = '<p>Nenhum foco de calor detectado num raio de 50 km nas últimas 72 h.</p>'
inm = ''.join((f"<tr><td>{datetime.fromisoformat(r['dia']):%d/%m}</td><td>{r['periodo']}</td><td>{r['resumo'] or ''}</td><td>{r['temp_min_c']} / {r['temp_max_c']} °C</td><td>{r['umidade_min_pct']} / {r['umidade_max_pct']}%</td><td>{r['dir_vento'] or ''} {(r['int_vento'] or '').lower()}</td></tr>" for r in inmet))
corpo = f'''<p>Bom dia,</p>\n<p>Segue o boletim meteorológico e de risco de queimadas de Itabaianinha (SE), gerado em {agora:%d/%m/%Y às %Hh%M}.</p>\n<p><b><a href="{PAINEL}">Abrir o painel meteorológico</a></b>: gráficos hora a hora e o link "Baixar o boletim em PDF". O boletim completo (3 páginas) também segue em anexo.</p>\n<h3>Resumo</h3>\n<table border="1" cellpadding="6" cellspacing="0">\n<tr><th></th><th>Próximas 24 h</th><th>Próximas 48 h</th></tr>\n{tab}\n</table>\n<h3>Seca</h3>\n<p>Dias seguidos sem chuva: <b>{dias}</b> · chuva nos últimos 30 dias: <b>{br(ch30)} mm</b> · balanço hídrico em 30 dias: <b>{('+' if bal > 0 else '')}{br(bal)} mm</b>.</p>\n<h3>Previsão oficial do INMET</h3>\n<table border="1" cellpadding="5" cellspacing="0">\n<tr><th>Dia</th><th>Período</th><th>Tempo</th><th>Temp. mín/máx</th><th>Umidade mín/máx</th><th>Vento</th></tr>\n{inm}\n</table>\n<h3>Avisos do INMET</h3>\n{av}\n<h3>Focos de calor (INPE)</h3>\n{fc}\n<p><i>Índice de Angström = umidade/20 + (27 menos a temperatura)/10; abaixo de 2,0 indica risco crítico. Fontes: {horario[0].get('fonte', 'Open-Meteo')} (previsão horária), INMET e INPE. Mensagem enviada automaticamente pelo painel meteorológico da Secretaria de Meio Ambiente.</i></p>'''
if agora.hour >= 12:
    corpo = corpo.replace('<p>Bom dia,</p>', '<p>Boa tarde,</p>', 1)
json.dump({'assunto': assunto, 'corpo_html': corpo}, open(os.path.join(D, 'email.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print(assunto)
