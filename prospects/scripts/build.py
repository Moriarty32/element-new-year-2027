#!/usr/bin/env python3
"""Build the browser card, HTTPS email, offline preview and CID email draft."""
from pathlib import Path
from email.message import EmailMessage
from email import policy
import argparse
import base64
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--base-url', default='https://moriarty32.github.io/element-new-year-2027/prospects/')
args = parser.parse_args()
base = args.base_url.rstrip('/') + '/'
if not base.startswith('https://'):
    parser.error('--base-url must be an absolute HTTPS URL')
template = (ROOT / 'templates/card.html').read_text()
subject = 'С Новым 2027 годом! От команды «ELEMENT»'
preheader = 'Рады знакомству. Желаем вашему бизнесу новых возможностей, а вам — счастливого нового года!'
plain = '''С Новым 2027 годом!
В будущее — вместе!

Дорогие коллеги!

Команда «ELEMENT» поздравляет вас с наступающим 2027 годом!

Спасибо за интерес к ELEMENT и возможность познакомиться. Для нас важно понять ваши цели и предложить решения, которые будут полезны вашему бизнесу.

Пусть в 2027 году смелые идеи находят своё воплощение, технологии помогают двигаться вперёд, а новые возможности становятся началом хороших перемен.

В новом году будем рады продолжить диалог о ваших маркетинговых задачах и вместе найти решения для развития бизнеса.

Желаем вам больше времени для близких, вдохновения для новых планов и счастливых моментов, которые хочется сохранить в памяти.

С наступающим Новым годом!
С наилучшими пожеланиями,
команда «ELEMENT»

https://element.ru/
'''
assets = {'LOGO': ('logo-blue.png', 'image/png'), 'HERO': ('hero-2027.jpg', 'image/jpeg')}

def render(mode):
    html = template.replace('{{WEB_URL}}', base)
    for key, (name, mime) in assets.items():
        if mode == 'local':
            url = 'assets/' + name
        elif mode == 'https':
            url = base + 'assets/' + name
        elif mode == 'cid':
            url = 'cid:' + name + '@element-prospects-2027'
        elif mode == 'data':
            data = base64.b64encode((ROOT / 'assets' / name).read_bytes()).decode()
            url = 'data:' + mime + ';base64,' + data
        html = html.replace('{{' + key + '}}', url)
    return html

for path, mode in [('index.html', 'local'), ('email.html', 'https'), ('preview-offline.html', 'data')]:
    (ROOT / path).write_text(render(mode), encoding='utf-8')
(ROOT / 'email.txt').write_text(plain, encoding='utf-8')
(ROOT / 'campaign.json').write_text(json.dumps({
    'year': 2027,
    'sender_name': 'Команда ELEMENT',
    'subject': subject,
    'preheader': preheader,
    'preview_url': base,
    'hero_size': '1200×800',
    'email_display_width': 600,
}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

msg = EmailMessage(policy=policy.SMTP)
msg['Subject'] = subject
msg['X-Unsent'] = '1'
msg.set_content(plain)
msg.add_alternative(render('cid'), subtype='html')
related = msg.get_payload()[-1]
for name, mime in assets.values():
    main, sub = mime.split('/')
    related.add_related((ROOT / 'assets' / name).read_bytes(), maintype=main, subtype=sub,
                        cid='<' + name + '@element-prospects-2027>', filename=name, disposition='inline')
(ROOT / 'element-prospects-2027.eml').write_bytes(msg.as_bytes())

with zipfile.ZipFile(ROOT / 'element-prospects-2027-email.zip', 'w', compression=zipfile.ZIP_DEFLATED) as z:
    for name in ['index.html', 'email.html', 'email.txt', 'preview-offline.html',
                 'element-prospects-2027.eml', 'campaign.json', 'README.md', 'validation.json',
                 'assets/logo-blue.png', 'assets/hero-2027.jpg', 'assets/hero-prompt.txt']:
        path = ROOT / name
        if path.exists():
            z.write(path, name)
print('Built index.html, email.html, email.txt, preview-offline.html, EML and ZIP.')
print('HTML bytes:', (ROOT / 'email.html').stat().st_size)
