import json, os, sys
from datetime import datetime, timedelta, timezone
D = sys.argv[1] if len(sys.argv) > 1 else '.'
TZ = timezone(timedelta(hours=-3))

def load(n, padrao=None):
    try:
        return json.load(open(os.path.join(D, n), encoding='utf-8'))
    except Exception:
        return padrao
horario = load('horario.json', [])
dados = {'gerado_em': datetime.now(TZ).strftime('%Y-%m-%dT%H:%M'), 'fonte_horaria': (horario[0].get('fonte') if horario else None) or 'Open-Meteo', 'horario': [{k: r.get(k) for k in ('hora', 'temp_c', 'sensacao_c', 'umidade_pct', 'chuva_mm', 'prob_chuva_pct', 'vento_kmh', 'rajada_kmh', 'dir_vento_graus', 'uv')} for r in horario], 'chuva': load('chuva_diaria.json', []), 'inmet': load('inmet_previsao.json', []), 'avisos': [a for a in load('avisos.json', []) if a.get('id') != 'nenhum'], 'focos': [{k: f.get(k) for k in ('data_hora', 'municipio', 'uf', 'distancia_km', 'satelite', 'lat', 'lon')} for f in load('focos.json', []) if f.get('id') != 'nenhum'], 'municipios': [{k: m.get(k) for k in ('codigo', 'nome', 'uf', 'lon_centro', 'lat_centro', 'contorno')} for m in load('municipios.json', [])]}
txt = 'window.DADOS = ' + json.dumps(dados, ensure_ascii=False, separators=(',', ':')) + ';\n'
open(os.path.join(D, 'dados.js'), 'w', encoding='utf-8').write(txt)
print('dados.js', len(txt.encode()), 'bytes')
