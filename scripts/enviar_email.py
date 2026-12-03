"""Envia dados/email.json (assunto + corpo HTML) com dados/relatorio.pdf em anexo, por SMTP.

Variáveis de ambiente (cadastre como Secrets do repositório):
  SMTP_HOST   ex.: smtp.office365.com
  SMTP_PORT   ex.: 587 (STARTTLS)
  SMTP_USER   conta que envia
  SMTP_PASS   senha (ou senha de aplicativo)
  EMAIL_PARA  destinatários separados por vírgula
Uso: python3 scripts/enviar_email.py dados
"""
import json, os, smtplib, sys
from email.message import EmailMessage

D = sys.argv[1] if len(sys.argv) > 1 else 'dados'
cfg = {k: os.environ.get(k, '').strip() for k in ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASS', 'EMAIL_PARA')}
faltando = [k for k, v in cfg.items() if not v and k != 'SMTP_PORT']
if faltando:
    print('E-mail não enviado: faltam os secrets', ', '.join(faltando))
    sys.exit(0)

e = json.load(open(os.path.join(D, 'email.json'), encoding='utf-8'))
para = [x.strip() for x in cfg['EMAIL_PARA'].split(',') if x.strip()]
msg = EmailMessage()
msg['Subject'] = e['assunto']
msg['From'] = cfg['SMTP_USER']
msg['To'] = ', '.join(para)
msg.set_content('Este boletim está em HTML. Abra-o num programa de e-mail que mostre HTML.')
msg.add_alternative(e['corpo_html'], subtype='html')
pdf = os.path.join(D, 'relatorio.pdf')
if os.path.exists(pdf):
    with open(pdf, 'rb') as f:
        msg.add_attachment(f.read(), maintype='application', subtype='pdf', filename='boletim-queimadas-itabaianinha.pdf')

with smtplib.SMTP(cfg['SMTP_HOST'], int(cfg['SMTP_PORT'] or 587), timeout=60) as s:
    s.starttls()
    s.login(cfg['SMTP_USER'], cfg['SMTP_PASS'])
    s.send_message(msg)
print('E-mail enviado para', ', '.join(para))
