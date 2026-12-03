"""Dados agrometeorológicos diários de Itabaianinha (SE) para o painel.

Uso: python3 -I scripts/agro.py <pasta> [--normal]
Gera <pasta>/agro_diario.json (desde 1º de julho do ano retrasado/passado até hoje + previsão de 7 dias)
e, com --normal, <pasta>/agro_normal.json (normais mensais 1991–2020, inclusive do balanço hídrico).

Fontes: NASA POWER (MERRA-2/CERES, comunidade AG) para o histórico; Open-Meteo para os dias recentes
que o POWER ainda não publicou e para a previsão; MET Norway como reserva da previsão.
"""
import json, math, os, sys, time, urllib.request, urllib.error
from datetime import date, datetime, timedelta, timezone

LAT, LON, ALT = -11.2733, -37.7906, 226.0
TZ = timezone(timedelta(hours=-3))
CAD = 100.0          # capacidade de água disponível (mm)
KC_CITROS = 0.65     # FAO-56, citros sem cobertura do solo, ~70% de cobertura de copa
OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
UA = {'User-Agent': 'Mozilla/5.0 (painel-agrometeorologico-itabaianinha)'}
hoje = datetime.now(TZ).date()


def get(url, tries=3, timeout=180):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode('utf-8')
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 404, 429):
                break
        except Exception as e:
            last = e
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'falhou: {url[:90]}…: {last}')


def r1(v, d=1):
    return None if v is None else round(v, d)


# ---------- FAO-56 ----------
def es(t):
    return 0.6108 * math.exp(17.27 * t / (t + 237.3))


def ra(dia):
    j = dia.timetuple().tm_yday
    phi = math.radians(LAT)
    dr = 1 + 0.033 * math.cos(2 * math.pi * j / 365)
    dec = 0.409 * math.sin(2 * math.pi * j / 365 - 1.39)
    ws = math.acos(-math.tan(phi) * math.tan(dec))
    return 24 * 60 / math.pi * 0.0820 * dr * (ws * math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.sin(ws))


def et0_pm(dia, tmax, tmin, ur, u2, rs, p_kpa=None):
    """Penman-Monteith FAO-56, passo diário. ur = umidade relativa média (%), rs em MJ/m²/dia."""
    tm = (tmax + tmin) / 2
    p = p_kpa if p_kpa else 101.3 * ((293 - 0.0065 * ALT) / 293) ** 5.26
    gam = 0.000665 * p
    esm = (es(tmax) + es(tmin)) / 2
    ea = ur / 100 * esm
    delta = 4098 * es(tm) / (tm + 237.3) ** 2
    Ra = ra(dia)
    rso = (0.75 + 2e-5 * ALT) * Ra
    rns = 0.77 * rs
    sig = 4.903e-9
    rnl = sig * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 * (0.34 - 0.14 * math.sqrt(max(ea, 0))) * (1.35 * min(rs / rso, 1.0) - 0.35)
    rn = rns - rnl
    et = (0.408 * delta * rn + gam * 900 / (tm + 273) * u2 * (esm - ea)) / (delta + gam * (1 + 0.34 * u2))
    return max(et, 0.0), max(esm - ea, 0.0)


def dpv_medio(tmax, tmin, ur):
    if None in (tmax, tmin, ur):
        return None
    esm = (es(tmax) + es(tmin)) / 2
    return max(esm * (1 - ur / 100), 0.0)


def et0_hs(dia, tmax, tmin):
    """Hargreaves-Samani (só na previsão de reserva, sem radiação)."""
    tm = (tmax + tmin) / 2
    return 0.0023 * (tm + 17.8) * math.sqrt(max(tmax - tmin, 0)) * ra(dia) * 0.408


# ---------- balanço hídrico (Thornthwaite & Mather, passo diário) ----------
def bhc(chuvas, etps, arm0=CAD):
    arm, nac, out = arm0, CAD * math.log(arm0 / CAD), []
    for p, etp in zip(chuvas, etps):
        d = p - etp
        ant = arm
        if d < 0:
            nac += d
            arm = CAD * math.exp(nac / CAD)
        else:
            arm = min(CAD, arm + d)
            nac = CAD * math.log(arm / CAD)
        alt = arm - ant
        etr = etp if d >= 0 else p - alt
        exc = d - alt if d >= 0 and arm >= CAD - 1e-9 else 0.0
        out.append((arm, etr, etp - etr, exc))
    return out


# ---------- NASA POWER ----------
PARS = 'PRECTOTCORR,T2M,T2M_MAX,T2M_MIN,RH2M,WS2M,ALLSKY_SFC_SW_DWN,GWETTOP,GWETROOT,PS'


def power(ini, fim):
    url = ('https://power.larc.nasa.gov/api/temporal/daily/point?parameters=%s&community=AG&longitude=%s&latitude=%s'
           '&start=%s&end=%s&format=JSON' % (PARS, LON, LAT, ini.strftime('%Y%m%d'), fim.strftime('%Y%m%d')))
    p = json.loads(get(url))['properties']['parameter']
    dias = []
    for k in sorted(p['T2M_MAX']):
        v = {n: p[n][k] for n in p}
        if any(v[n] is None or v[n] <= -900 for n in ('PRECTOTCORR', 'T2M_MAX', 'T2M_MIN', 'RH2M', 'WS2M', 'ALLSKY_SFC_SW_DWN')):
            continue
        dia = datetime.strptime(k, '%Y%m%d').date()
        et0, dpv = et0_pm(dia, v['T2M_MAX'], v['T2M_MIN'], v['RH2M'], v['WS2M'], v['ALLSKY_SFC_SW_DWN'], v['PS'] if v['PS'] > 0 else None)
        sol = lambda x: None if x is None or x <= -900 else round(x * 100, 1)
        dias.append({'dia': dia.isoformat(), 'tipo': 'observado', 'fonte': 'NASA POWER', 'chuva_mm': r1(max(v['PRECTOTCORR'], 0)),
                     'et0_mm': r1(et0, 2), 'tmax_c': r1(v['T2M_MAX']), 'tmin_c': r1(v['T2M_MIN']), 'tmed_c': r1(v['T2M']),
                     'ur_pct': r1(v['RH2M'], 0), 'vento_ms': r1(v['WS2M']), 'rad_mj': r1(v['ALLSKY_SFC_SW_DWN']),
                     'dpv_kpa': r1(dpv, 2), 'solo_sup_pct': sol(v['GWETTOP']), 'solo_raiz_pct': sol(v['GWETROOT'])})
    return dias


# ---------- recentes e previsão ----------
def open_meteo():
    dv = ['precipitation_sum', 'et0_fao_evapotranspiration', 'temperature_2m_max', 'temperature_2m_min', 'temperature_2m_mean',
          'relative_humidity_2m_mean', 'wind_speed_10m_mean', 'shortwave_radiation_sum']
    url = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&daily=%s&past_days=7&forecast_days=8'
           '&timezone=America%%2FMaceio&wind_speed_unit=ms' % (LAT, LON, ','.join(dv)))
    d = json.loads(get(url, tries=2))['daily']
    rows = []
    for i, t in enumerate(d['time']):
        g = lambda k: d[k][i]
        if g('precipitation_sum') is None or g('et0_fao_evapotranspiration') is None:
            continue
        u10 = g('wind_speed_10m_mean')
        rows.append({'dia': t, 'fonte': 'Open-Meteo', 'chuva_mm': r1(g('precipitation_sum')), 'et0_mm': r1(g('et0_fao_evapotranspiration'), 2),
                     'tmax_c': r1(g('temperature_2m_max')), 'tmin_c': r1(g('temperature_2m_min')), 'tmed_c': r1(g('temperature_2m_mean')),
                     'ur_pct': r1(g('relative_humidity_2m_mean'), 0), 'vento_ms': r1(None if u10 is None else u10 * 0.748),
                     'rad_mj': r1(g('shortwave_radiation_sum')), 'dpv_kpa': r1(dpv_medio(g('temperature_2m_max'), g('temperature_2m_min'), g('relative_humidity_2m_mean')), 2),
                     'solo_sup_pct': None, 'solo_raiz_pct': None})
    return rows


def met_norway():
    d = json.loads(get('https://api.met.no/weatherapi/locationforecast/2.0/complete?lat=%.4f&lon=%.4f' % (LAT, LON), tries=2))
    by = {}
    for ts in d['properties']['timeseries']:
        t = datetime.fromisoformat(ts['time'].replace('Z', '+00:00')).astimezone(TZ)
        x = ts['data']['instant']['details']
        n = ts['data'].get('next_1_hours') or ts['data'].get('next_6_hours')
        if n is None:
            continue
        h = 1 if 'next_1_hours' in ts['data'] else 6
        b = by.setdefault(t.date(), {'t': [], 'u': [], 'v': [], 'p': 0.0, 'h': 0})
        b['t'].append(x['air_temperature']); b['u'].append(x.get('relative_humidity', 0)); b['v'].append(x.get('wind_speed', 0))
        b['p'] += n.get('details', {}).get('precipitation_amount', 0.0); b['h'] += h
    rows = []
    for dia, b in sorted(by.items()):
        if b['h'] < 20:
            continue
        tx, tn = max(b['t']), min(b['t'])
        rows.append({'dia': dia.isoformat(), 'fonte': 'MET Norway', 'chuva_mm': r1(b['p']), 'et0_mm': r1(et0_hs(dia, tx, tn), 2),
                     'tmax_c': r1(tx), 'tmin_c': r1(tn), 'tmed_c': r1(sum(b['t']) / len(b['t'])), 'ur_pct': r1(sum(b['u']) / len(b['u']), 0),
                     'vento_ms': r1(sum(b['v']) / len(b['v']) * 0.748), 'rad_mj': None, 'dpv_kpa': r1(dpv_medio(tx, tn, sum(b['u']) / len(b['u'])), 2), 'solo_sup_pct': None, 'solo_raiz_pct': None})
    return rows


def main():
    FALHAS = []
    ini = date(hoje.year - (1 if hoje.month >= 10 else 2), 7, 1)
    obs = power(ini, hoje)
    ult = obs[-1]['dia']
    print('NASA POWER:', obs[0]['dia'], 'a', ult, len(obs), 'dias')
    extra = []
    try:
        extra = open_meteo()
        print('recentes e previsão: Open-Meteo')
    except Exception as e:
        FALHAS.append('open-meteo')
        print('FALHA open-meteo', e)
        try:
            extra = met_norway()
            print('previsão: MET Norway (ET0 por Hargreaves-Samani)')
        except Exception as e2:
            FALHAS.append('met-norway')
            print('FALHA met-norway', e2)
    hoje_s = hoje.isoformat()
    for r in extra:
        if r['dia'] <= ult:
            continue
        r['tipo'] = 'previsao' if r['dia'] > hoje_s else 'observado'
        if r['tipo'] == 'observado' and r['fonte'] == 'MET Norway':
            continue
        obs.append({'dia': r['dia'], 'tipo': r['tipo'], **{k: v for k, v in r.items() if k not in ('dia', 'tipo')}})
    # dias recentes ainda sem dado: usa a chuva e a ET0 diárias do Open-Meteo já coletadas para o painel
    tem = {r['dia'] for r in obs}
    cd = os.path.join(OUT, 'chuva_diaria.json')
    if os.path.exists(cd):
        for r in json.load(open(cd, encoding='utf-8')):
            if ult < r['dia'] <= hoje_s and r['dia'] not in tem and r.get('chuva_mm') is not None and r.get('et0_mm') is not None:
                obs.append({'dia': r['dia'], 'tipo': 'observado', 'fonte': 'Open-Meteo (painel)', 'chuva_mm': r1(r['chuva_mm']), 'et0_mm': r1(r['et0_mm'], 2),
                            'tmax_c': None, 'tmin_c': None, 'tmed_c': None, 'ur_pct': None, 'vento_ms': None, 'rad_mj': None, 'dpv_kpa': None,
                            'solo_sup_pct': None, 'solo_raiz_pct': None})
    obs.sort(key=lambda r: r['dia'])
    with open(os.path.join(OUT, 'agro_diario.json'), 'w', encoding='utf-8') as f:
        json.dump(obs, f, ensure_ascii=False, separators=(',', ':'))
    print('agro_diario.json', len(obs), 'linhas; previsão:', sum(r['tipo'] == 'previsao' for r in obs), 'dias')

    if '--normal' in sys.argv:
        hist = power(date(1991, 1, 1), date(2020, 12, 31))
        ch = [r['chuva_mm'] for r in hist]
        e0 = [r['et0_mm'] for r in hist]
        res = {'referencia': bhc(ch, e0), 'citros': bhc(ch, [x * KC_CITROS for x in e0])}
        acc = {}
        for i, r in enumerate(hist):
            y, m = int(r['dia'][:4]), int(r['dia'][5:7])
            a = acc.setdefault(m, {'n_anos': set(), 'chuva': 0, 'et0': 0, 'tmed': [], 'solo': [], 'ref': [0, 0, 0, 0], 'cit': [0, 0, 0, 0], 'arm_ref': [], 'arm_cit': []})
            a['n_anos'].add(y); a['chuva'] += r['chuva_mm']; a['et0'] += r['et0_mm']; a['tmed'].append(r['tmed_c'])
            if r['solo_raiz_pct'] is not None:
                a['solo'].append(r['solo_raiz_pct'])
            for key, lab in (('referencia', 'ref'), ('citros', 'cit')):
                arm, etr, de, ex = res[key][i]
                etp = r['et0_mm'] * (KC_CITROS if key == 'citros' else 1)
                a[lab][0] += etp; a[lab][1] += etr; a[lab][2] += de; a[lab][3] += ex
                a['arm_' + lab].append(arm)
        rows = []
        for base, lab in (('citros', 'cit'), ('referencia', 'ref')):
            for m in range(1, 13):
                a = acc[m]; n = len(a['n_anos'])
                rows.append({'chave': f'{base} {m:02d}', 'base': base, 'mes': m, 'chuva_mm': r1(a['chuva'] / n), 'et0_mm': r1(a['et0'] / n),
                             'etp_mm': r1(a[lab][0] / n), 'etr_mm': r1(a[lab][1] / n), 'def_mm': r1(a[lab][2] / n), 'exc_mm': r1(a[lab][3] / n),
                             'arm_mm': r1(sum(a['arm_' + lab]) / len(a['arm_' + lab])), 'tmed_c': r1(sum(a['tmed']) / len(a['tmed'])),
                             'solo_raiz_pct': r1(sum(a['solo']) / len(a['solo'])) if a['solo'] else None})
        with open(os.path.join(OUT, 'agro_normal.json'), 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, separators=(',', ':'))
        print('agro_normal.json', len(rows), 'linhas; chuva anual normal', round(sum(r['chuva_mm'] for r in rows if r['base'] == 'citros')), 'mm')
    if FALHAS:
        print('FONTES COM FALHA:', ', '.join(FALHAS))


main()
