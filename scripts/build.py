"""Build both ELEMENT greetings from the shared layout and approved plain text."""
import argparse
import base64
import html
import json
import re
import zipfile
from email import policy
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {'LOGO': ('logo-ink.png', 'png'), 'HERO': ('paper-hero.jpg', 'jpeg'), 'FIR': ('paper-foot.jpg', 'jpeg'), 'WALL': ('paper-wall.jpg', 'jpeg')}

def body_rows(copy):
    body = copy.split('Дорогие коллеги!', 1)[1].split('С наступающим Новым годом!', 1)[0].strip()
    rows = []
    for paragraph in body.split('\n\n'):
        value = html.escape(paragraph)
        value = re.sub(r'(?<!\S)([ВвСсИиКкУуАа]|на|за|не|по|из|для|2027) ', r'\1&nbsp;', value)
        value = value.replace(' — ', '&nbsp;— ')
        value = value.replace('2027&nbsp;годом!', '<strong style="color:#795318;">2027&nbsp;годом!</strong>')
        value = value.replace('вместе с&nbsp;нами.', 'вместе&nbsp;с&nbsp;нами.')
        value = value.replace('заветных мечтаний.', 'заветных&nbsp;мечтаний.')
        if paragraph.startswith('И пусть технологии'):
            rows.append(f"""<tr><td class="wish" align="center" style="padding:8px 10px 28px;color:#805715;font:italic 24px/33px Georgia,'Times New Roman',serif;">{value}</td></tr>""")
        else:
            classes = 'paragraph short' if len(paragraph) < 90 else 'paragraph'
            rows.append(f'<tr><td class="{classes}" style="padding:0 0 18px;font:17px/27px Arial,Helvetica,sans-serif;color:#2e2a29;">{value}</td></tr>')
    return '\n          '.join(rows)

def build(folder, base_url=None):
    config = json.loads((folder/'campaign.json').read_text())
    base = (base_url or config['preview_url']).rstrip('/') + '/'
    if not base.startswith('https://'):
        raise ValueError('Use an absolute HTTPS URL')
    prefix = 'element-2027' if folder == ROOT else 'element-prospects-2027'
    copy = (folder/'email.txt').read_text()
    layout = (ROOT/'templates/card.html').read_text().replace('{{PREVIEW}}', html.escape(config['preheader']))
    layout = layout.replace('{{PARAGRAPHS}}', body_rows(copy))
    link = f'<p style="margin:18px 0;text-align:center;font:13px/20px Arial,Helvetica,sans-serif;"><a style="color:#d8c6ae;" href="{html.escape(base)}">Открыть открытку в браузере</a></p>'

    def render(mode):
        page = layout.replace('{{WEB_LINK}}', link if mode in ('cid','https') else '')
        web_css = ('.surround{background-size:cover!important;background-attachment:fixed;background-position:center center!important}'
                   '.card{box-shadow:0 15px 65px rgba(0,0,0,.32)}')
        page = page.replace('{{WEB_CSS}}', web_css if mode in ('local','data') else '')
        for key,(name,subtype) in ASSETS.items():
            src = 'assets/' + name
            if mode == 'https':
                src = base + src
            elif mode == 'cid':
                src = f'cid:{name}@{prefix}'
            elif mode == 'data':
                src = f'data:image/{subtype};base64,' + base64.b64encode((folder/src).read_bytes()).decode()
            page = page.replace('{{'+key+'}}', src)
        return page

    for name,mode in [('index.html','local'),('email.html','https'),('preview-offline.html','data')]:
        (folder/name).write_text(render(mode))
    config.update(hero_size='1280×640', email_display_width=640)
    (folder/'campaign.json').write_text(json.dumps(config, ensure_ascii=False, indent=2)+'\n')
    msg = EmailMessage(policy=policy.SMTP)
    msg['Subject'] = config['subject']
    msg['X-Unsent'] = '1'
    msg.set_content(copy)
    msg.add_alternative(render('cid'),subtype='html')
    related = msg.get_payload()[-1]
    for name,subtype in ASSETS.values():
        related.add_related((folder/'assets'/name).read_bytes(), maintype='image', subtype=subtype,
                            cid=f'<{name}@{prefix}>', filename=name, disposition='inline')
    (folder/f'{prefix}.eml').write_bytes(msg.as_bytes())
    with zipfile.ZipFile(folder/f'{prefix}-email.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ['index.html','email.html','preview-offline.html','email.txt','campaign.json',f'{prefix}.eml','README.md']:
            z.write(folder/name,name)
        for name,_ in ASSETS.values():
            z.write(folder/'assets'/name,'assets/'+name)
    print(prefix, (folder/'email.html').stat().st_size, 'bytes')

def main(prospects_only=False):
    parser=argparse.ArgumentParser()
    parser.add_argument('--base-url')
    args=parser.parse_args()
    if not prospects_only:
        build(ROOT, args.base_url)
    url=args.base_url
    if url and not prospects_only:
        url=url.rstrip('/')+'/prospects/'
    build(ROOT/'prospects', url)

if __name__ == '__main__':
    main()
