import csv, io, json, math, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
LAT, LON = (-11.2733, -37.7906)
IBGE = '2803005'
TZ = timezone(timedelta(hours=-3))
RAIO_KM = 50
OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
UA = {'User-Agent': 'Mozilla/5.0 (painel-meteorologico-itabaianinha)'}

def get(url, tries=6, binary=False):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                return data if binary else data.decode('utf-8')
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                raise
        except Exception as e:
            last = e
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'falhou: {url}: {last}')

def save(name, rows):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, separators=(',', ':'))
    print(name, len(rows), 'linhas')
agora = datetime.now(TZ)
hora_atual = agora.replace(minute=0, second=0, microsecond=0)
FALHAS = []

def fonte(nome):

    def dec(fn):
        try:
            fn()
        except Exception as e:
            FALHAS.append(nome)
            print('FALHA', nome, e)
    return dec

def horario_met_norway():
    d = json.loads(get('https://api.met.no/weatherapi/locationforecast/2.0/complete?lat=%.4f&lon=%.4f' % (LAT, LON), tries=3))
    rows = []
    for ts in d['properties']['timeseries']:
        t = datetime.fromisoformat(ts['time'].replace('Z', '+00:00')).astimezone(TZ)
        if t < hora_atual or 'next_1_hours' not in ts['data']:
            continue
        x = ts['data']['instant']['details']
        n1 = ts['data']['next_1_hours'].get('details', {})
        ms = lambda v: None if v is None else round(v * 3.6, 1)
        rows.append({'hora': t.strftime('%Y-%m-%dT%H:%M'), 'fonte': 'MET Norway', 'temp_c': x.get('air_temperature'), 'sensacao_c': x.get('apparent_air_temperature', x.get('air_temperature')), 'umidade_pct': round(x['relative_humidity']) if x.get('relative_humidity') is not None else None, 'chuva_mm': n1.get('precipitation_amount', 0.0), 'prob_chuva_pct': n1.get('probability_of_precipitation'), 'vento_kmh': ms(x.get('wind_speed')), 'dir_vento_graus': x.get('wind_from_direction'), 'rajada_kmh': ms(x.get('wind_speed_of_gust')), 'uv': x.get('ultraviolet_index_clear_sky'), 'nuvens_pct': x.get('cloud_area_fraction'), 'dpv_kpa': None})
        if len(rows) == 48:
            break
    if len(rows) < 24:
        raise RuntimeError('MET Norway: poucas horas')
    save('horario.json', rows)
    print('previsão horária: MET Norway')

@fonte('open-meteo')
def _():
    hv = ['temperature_2m', 'apparent_temperature', 'relative_humidity_2m', 'precipitation', 'precipitation_probability', 'wind_speed_10m', 'wind_direction_10m', 'wind_gusts_10m', 'uv_index', 'cloud_cover', 'vapour_pressure_deficit']
    url = 'https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=%s&daily=precipitation_sum,et0_fao_evapotranspiration&past_days=60&forecast_days=4&timezone=America%%2FMaceio&wind_speed_unit=kmh' % (LAT, LON, ','.join(hv))
    om = None
    for tentativa in range(2):
        try:
            om = json.loads(get(url, tries=2))
            break
        except Exception as e:
            print('open-meteo: tentativa', tentativa + 1, e)
            time.sleep(30)
    if om is None:
        horario_met_norway()
        raise RuntimeError('Open-Meteo indisponível (previsão horária feita com MET Norway; chuva diária mantida)')
    h = om['hourly']
    names = {'temperature_2m': 'temp_c', 'apparent_temperature': 'sensacao_c', 'relative_humidity_2m': 'umidade_pct', 'precipitation': 'chuva_mm', 'precipitation_probability': 'prob_chuva_pct', 'wind_speed_10m': 'vento_kmh', 'wind_direction_10m': 'dir_vento_graus', 'wind_gusts_10m': 'rajada_kmh', 'uv_index': 'uv', 'cloud_cover': 'nuvens_pct', 'vapour_pressure_deficit': 'dpv_kpa'}
    rows = []
    for i, t in enumerate(h['time']):
        if datetime.fromisoformat(t).replace(tzinfo=TZ) < hora_atual:
            continue
        r = {'hora': t, 'fonte': 'Open-Meteo'}
        for k, n in names.items():
            r[n] = h[k][i]
        rows.append(r)
        if len(rows) == 48:
            break
    save('horario.json', rows)
    d = om['daily']
    hoje = agora.strftime('%Y-%m-%d')
    save('chuva_diaria.json', [{'dia': t, 'chuva_mm': d['precipitation_sum'][i], 'et0_mm': d['et0_fao_evapotranspiration'][i]} for i, t in enumerate(d['time']) if t <= hoje])

@fonte('qualidade-ar')
def _():
    # CAMS (Copernicus) via Open-Meteo: 71 h passadas (para as médias de 24 h) + 48 h de previsão
    hv = ['pm2_5', 'pm10', 'nitrogen_dioxide', 'sulphur_dioxide']
    url = 'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%s&longitude=%s&hourly=%s&past_days=4&forecast_days=3&timezone=America%%2FMaceio' % (LAT, LON, ','.join(hv))
    h = json.loads(get(url, tries=3))['hourly']
    names = {'pm2_5': 'mp25_ugm3', 'pm10': 'mp10_ugm3', 'nitrogen_dioxide': 'no2_ugm3', 'sulphur_dioxide': 'so2_ugm3'}
    pas, prev = [], []
    for i, t in enumerate(h['time']):
        r = {'hora': t, 'periodo': 'passado' if datetime.fromisoformat(t).replace(tzinfo=TZ) < hora_atual else 'previsao'}
        for k, n in names.items():
            v = h[k][i]
            r[n] = None if v is None else round(v, 1)
        (pas if r['periodo'] == 'passado' else prev).append(r)
    rows = pas[-71:] + prev[:48]
    if len(prev) < 24 or all(r['mp25_ugm3'] is None for r in prev[:24]):
        raise RuntimeError('qualidade do ar: previsão incompleta')
    save('qualidade_ar.json', rows)

@fonte('mapas-sergipe')
def _():
    # Grade regular de 0,15° cobrindo todo o estado (Open-Meteo, vários pontos numa só requisição).
    # Para cada ponto: chuva acumulada, temperatura máxima, nuvens médias, umidade mínima e índice de Angström
    # mínimo nas próximas 24 h e 48 h, contadas a partir da hora atual.
    LON0, LAT0, PASSO, NLON, NLAT = -38.35, -11.65, 0.15, 15, 16
    pts = [(round(LAT0 + j * PASSO, 3), round(LON0 + i * PASSO, 3)) for j in range(NLAT) for i in range(NLON)]
    hv = 'temperature_2m,relative_humidity_2m,precipitation,cloud_cover'
    url = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=%s&forecast_hours=48&timezone=America%%2FMaceio'
           % (','.join(str(p[0]) for p in pts), ','.join(str(p[1]) for p in pts), hv))
    res = json.loads(get(url, tries=3))
    if isinstance(res, dict):
        res = [res]
    if len(res) != len(pts):
        raise RuntimeError(f'mapas: {len(res)} pontos de {len(pts)}')
    campos = {k: [] for k in ('chuva24', 'chuva48', 'tmax24', 'tmax48', 'nuvens24', 'nuvens48', 'urmin24', 'urmin48', 'ang24', 'ang48')}
    inicio = res[0]['hourly']['time'][0]
    for r in res:
        h = r['hourly']
        t, u, p, c = h['temperature_2m'], h['relative_humidity_2m'], h['precipitation'], h['cloud_cover']
        for n in (24, 48):
            ok = lambda xs: [x for x in xs[:n] if x is not None]
            tt, uu, pp, cc = ok(t), ok(u), ok(p), ok(c)
            ang = [uh / 20 + (27 - th) / 10 for th, uh in zip(t[:n], u[:n]) if th is not None and uh is not None]
            campos[f'chuva{n}'].append(round(sum(pp), 1) if pp else None)
            campos[f'tmax{n}'].append(round(max(tt), 1) if tt else None)
            campos[f'nuvens{n}'].append(round(sum(cc) / len(cc)) if cc else None)
            campos[f'urmin{n}'].append(round(min(uu)) if uu else None)
            campos[f'ang{n}'].append(round(min(ang), 2) if ang else None)
    grade = {'gerado_em': agora.strftime('%Y-%m-%dT%H:%M'), 'inicio': inicio, 'fonte': 'Open-Meteo',
             'lon0': LON0, 'lat0': LAT0, 'passo': PASSO, 'nlon': NLON, 'nlat': NLAT, 'campos': campos}
    with open(os.path.join(OUT, 'mapa_grade.json'), 'w', encoding='utf-8') as f:
        json.dump(grade, f, ensure_ascii=False, separators=(',', ':'))
    print('mapa_grade.json', len(pts), 'pontos')

@fonte('inmet-previsao')
def _():
    p = json.loads(get('https://apiprevmet3.inmet.gov.br/previsao/' + IBGE))[IBGE]
    ordem = {'manha': 1, 'tarde': 2, 'noite': 3}
    nome_per = {'manha': 'Manhã', 'tarde': 'Tarde', 'noite': 'Noite'}
    inm = []
    for dia, v in list(p.items())[:2]:
        dd = datetime.strptime(dia, '%d/%m/%Y').strftime('%Y-%m-%d')
        pers = {k: x for k, x in v.items() if k in ordem} or {'dia': v}
        for per, x in pers.items():
            inm.append({'chave': f'{dd} {ordem.get(per, 0)}', 'dia': dd, 'periodo': nome_per.get(per, 'Dia'), 'dia_semana': x.get('dia_semana'), 'resumo': x.get('resumo'), 'temp_max_c': x.get('temp_max'), 'temp_min_c': x.get('temp_min'), 'umidade_max_pct': x.get('umidade_max'), 'umidade_min_pct': x.get('umidade_min'), 'dir_vento': x.get('dir_vento'), 'int_vento': x.get('int_vento')})
    save('inmet_previsao.json', inm)

@fonte('inmet-avisos')
def _():
    a = json.loads(get('https://apiprevmet3.inmet.gov.br/avisos/ativos'))
    av = []
    for quando, lista in a.items():
        for x in lista:
            if IBGE not in str(x.get('geocodes', '')).split(','):
                continue
            av.append({'id': str(x.get('id')), 'quando': 'Vigente' if quando == 'hoje' else 'Previsto', 'evento': x.get('descricao'), 'severidade': x.get('severidade'), 'cor': x.get('aviso_cor'), 'inicio': x.get('inicio'), 'fim': x.get('fim'), 'riscos': ' '.join(x.get('riscos') or []), 'instrucoes': ' '.join((i.strip() for i in x.get('instrucoes') or []))})
    if not av:
        av = [{'id': 'nenhum', 'quando': 'Sem aviso', 'evento': 'Nenhum aviso ativo ou previsto para Itabaianinha', 'severidade': None, 'cor': None, 'inicio': None, 'fim': None, 'riscos': None, 'instrucoes': None}]
    save('avisos.json', av)

def dist(la, lo):
    R = 6371.0
    p1, p2 = (math.radians(LAT), math.radians(la))
    dp, dl = (p2 - p1, math.radians(lo - LON))
    s = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(s))

def nome(x):
    return ' '.join((w if w in ('do', 'da', 'de', 'dos', 'das', 'e') else w.capitalize() for w in x.lower().split()))

@fonte('inpe-focos')
def _():
    focos = []
    hoje_utc = datetime.now(timezone.utc).date()
    for k in range(3):
        dia = hoje_utc - timedelta(days=k)
        u = f'https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/diario/Brasil/focos_diario_br_{dia:%Y%m%d}.csv'
        try:
            txt = get(u, tries=3)
        except Exception as e:
            print('sem arquivo', dia, e)
            continue
        for r in csv.DictReader(io.StringIO(txt)):
            try:
                la, lo = (float(r['lat']), float(r['lon']))
            except ValueError:
                continue
            km = dist(la, lo)
            if km > RAIO_KM:
                continue
            t = datetime.strptime(r['data_hora_gmt'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
            if agora - t > timedelta(hours=72):
                continue
            focos.append({'id': r['id'], 'data_hora': t.astimezone(TZ).strftime('%Y-%m-%dT%H:%M'), 'municipio': nome(r['municipio']), 'uf': nome(r['estado']), 'satelite': r['satelite'], 'distancia_km': round(km, 1), 'lat': la, 'lon': lo, 'bioma': r.get('bioma') or None})
    focos.sort(key=lambda r: r['data_hora'], reverse=True)
    if not focos:
        focos = [{'id': 'nenhum', 'data_hora': None, 'municipio': None, 'uf': None, 'satelite': None, 'distancia_km': None, 'lat': None, 'lon': None, 'bioma': None}]
    save('focos.json', focos)
print('gerado em', agora.isoformat(timespec='minutes'))
if FALHAS:
    print('FONTES COM FALHA:', ', '.join(FALHAS))
