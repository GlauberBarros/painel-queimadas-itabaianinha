# Painel meteorológico e de risco de queimadas: Itabaianinha (SE)

Este projeto é o painel público da Secretaria Municipal de Meio Ambiente, com o boletim em PDF e o envio por e-mail. Ele roda sozinho no GitHub Actions e publica no GitHub Pages.

## O que tem aqui

| Caminho | Para que serve |
|---|---|
| `scripts/coletar.py` | Coleta a previsão hora a hora (Open-Meteo, com o MET Norway como reserva), a chuva e a ET0 dos últimos 60 dias, a qualidade do ar (MP2,5, MP10, NO₂ e SO₂ do modelo CAMS), uma grade de previsão para todo o estado de Sergipe (chuva, temperatura, nuvens, umidade e risco de fogo, usada nos mapas), a previsão e os avisos do INMET e os focos de calor do INPE (raio de 50 km, últimas 72 h). |
| `scripts/agro.py` | Dados agrometeorológicos diários (NASA POWER e Open-Meteo) para o balanço hídrico. Roda uma vez por dia, às 6h. |
| `scripts/relatorio.py` | Gera o boletim `relatorio.pdf`: risco (índice de Angström), resumo de 24 e 48 h, seca, INMET, gráficos e mapa dos focos. |
| `scripts/pagina_dados.py` | Gera o `dados.js` que a página lê. |
| `scripts/email_boletim.py` | Monta o assunto e o corpo HTML do e-mail. |
| `scripts/enviar_email.py` | Envia o e-mail por SMTP, com o PDF em anexo. |
| `dados/` | Últimos dados coletados. Se uma fonte falhar, o painel continua com o último arquivo bom. `municipios.json` tem os limites municipais do IBGE usados no mapa e `agro_normal.json` as normais agrometeorológicas 1991–2020. |
| `docs/` | O site publicado: `index.html`, `dados.js`, `relatorio.pdf`, `sergipe.js` (limites municipais do IBGE para os mapas do estado) e `img/` (brasão do município e logo da SEMA). |
| `.github/workflows/atualizar.yml` | A rotina automática. Atualiza o painel a cada 3 horas e envia o e-mail às 6h e às 18h (horário de Sergipe). |

## Como publicar (uma vez só)

1. **Crie o repositório.** No GitHub, crie um repositório novo, por exemplo `painel-queimadas-itabaianinha`. Ele precisa ser público para usar o GitHub Pages no plano gratuito. Envie todos os arquivos desta pasta, inclusive a pasta oculta `.github`:
   ```bash
   git init && git add . && git commit -m "Painel meteorológico"
   git branch -M main
   git remote add origin https://github.com/<usuario>/painel-queimadas-itabaianinha.git
   git push -u origin main
   ```
2. **Ligue o site.** Em *Settings › Pages*, escolha *Deploy from a branch*, a branch `main` e a pasta `/docs`. O endereço fica assim: `https://<usuario>.github.io/painel-queimadas-itabaianinha/`.
3. **Autorize a gravação.** Em *Settings › Actions › General › Workflow permissions*, marque *Read and write permissions*. Sem isso a rotina não consegue gravar os dados atualizados.
4. **Configure o e-mail (opcional).** Em *Settings › Secrets and variables › Actions*, cadastre:
   - Secrets:
     - `SMTP_HOST`: para Microsoft 365, `smtp.office365.com`.
     - `SMTP_PORT`: `587`.
     - `SMTP_USER`: a conta que envia, por exemplo um e-mail da Secretaria.
     - `SMTP_PASS`: a senha dessa conta, ou uma senha de aplicativo.
     - `EMAIL_PARA`: os destinatários, separados por vírgula.
   - Variável (aba *Variables*): `PAINEL_URL` com o endereço do site do passo 2. É o link que vai no e-mail.

   No Microsoft 365, o administrador precisa habilitar o *SMTP autenticado* para a conta que envia. Enquanto os secrets não forem cadastrados, a rotina só pula o envio e atualiza o painel normalmente.
5. **Teste.** Em *Actions › Atualizar painel meteorológico › Run workflow*, rode a rotina. Marque a opção de e-mail para testar o envio também.

## Rodar no próprio computador

```bash
pip install -r requirements.txt
python3 scripts/coletar.py dados
python3 scripts/relatorio.py dados
python3 scripts/pagina_dados.py dados && cp dados/dados.js dados/relatorio.pdf docs/
python3 -m http.server -d docs 8000   # abra http://localhost:8000
```

## Observações

- **Horário das execuções.** O GitHub pode atrasar as rotinas agendadas em alguns minutos, principalmente nos horários de pico.
- **Índice de Angström.** O cálculo é UR/20 + (27 − T)/10. Abaixo de 2,0 o risco é crítico, de 2,0 a 2,5 é alto, de 2,5 a 4,0 é moderado e acima disso é baixo.
- **Estação do INMET.** A estação automática A417, de Itabaianinha, está fora de operação. Por isso a chuva recente é uma estimativa de modelo (Open-Meteo).
