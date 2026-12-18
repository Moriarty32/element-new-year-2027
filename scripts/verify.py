#!/usr/bin/env python3
"""Check deliverable contracts without claiming an actual email-client render."""
from pathlib import Path
from html.parser import HTMLParser
from email import policy
from email.parser import BytesParser
import json
import re
import zipfile
import html
import base64

ROOT = Path(__file__).resolve().parents[1]

class Document(HTMLParser):
    def __init__(self, value):
        super().__init__(convert_charrefs=True)
        self.images, self.links, self.tables, self.tags = [], [], [], []
        self.backgrounds = []
        self.feed(value)
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.tags.append(tag)
        if 'background' in d: self.backgrounds.append(d['background'])
        if tag == 'img': self.images.append(d)
        if tag == 'a': self.links.append(d)
        if tag == 'table': self.tables.append(d)

def luminance(color):
    channels = [int(color[n:n+2], 16) / 255 for n in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(a * b for a, b in zip(linear, [.2126, .7152, .0722]))
def contrast(a, b):
    values = sorted([luminance(a), luminance(b)])
    return round((values[1] + .05) / (values[0] + .05), 2)

def normalize(text):
    return ' '.join(text.split())

def verify(folder):
    config = json.loads((folder/'campaign.json').read_text())
    base = config['preview_url']
    prefix = 'element-2027' if folder == ROOT else 'element-prospects-2027'
    copy = (folder/'email.txt').read_text()
    expected = normalize(copy.split('Дорогие коллеги!')[1].split('https://')[0])
    email_html = (folder/'email.html').read_text()
    assert len(email_html.encode()) < 100_000
    assert config['preheader'] in email_html
    assert ('Приглашаем вас к сотрудничеству!' in copy) == (folder != ROOT)
    assert ('Спасибо за ваше доверие' in copy) == (folder == ROOT)
    message = BytesParser(policy=policy.default).parsebytes((folder/f'{prefix}.eml').read_bytes())
    assert message.get_content_type() == 'multipart/alternative'
    assert message['Subject'] == config['subject'] and message['X-Unsent'] == '1'
    assert not message.get('To') and not message.get('From')
    assert message.get_body(('plain',)).get_content().replace('\r\n','\n').strip() == copy.strip()
    cid_html = message.get_body(('html',)).get_content()
    parts = {p['Content-ID'].strip('<>'):p for p in message.walk() if p['Content-ID']}
    assert len(parts) == 3
    images = ['element-globe-2027.jpg', 'logo-ink.png', 'navy-fir.jpg']
    for mode, source in [('https',email_html),('cid',cid_html),('local',(folder/'index.html').read_text()),
                         ('data',(folder/'preview-offline.html').read_text())]:
        doc = Document(source)
        assert not re.search(r'\{\{|font-face|calc\(',source)
        assert '<!--[if mso]>' in source and 'width="640"' in source
        assert all(t.get('role')=='presentation' for t in doc.tables)
        assert {'script','iframe','link'}.isdisjoint(doc.tags)
        assert [a['href'] for a in doc.links] == ['https://element.ru/'] + ([base] if mode in ('https','cid') else [])
        # A single aria-hidden separator sits between the body and sign-off.
        visible = normalize(html.unescape(re.sub('<[^>]*>', ' ',source)).replace('✷︎', ' '))
        assert 'В будущее — вместе!' in visible
        assert visible.split('Дорогие коллеги! ')[1].split(' Открыть открытку в браузере')[0] == expected
        assert 'color:#e7c85a;' in source and 'color:#0d2b42;' in source
        assert 'bgcolor="#03253f"' in source and 'height="106"' in source
        assert len(doc.images) == 3
        assert doc.images[0]['width']=='640' and doc.images[0]['height']=='360'
        assert 'Москва' in doc.images[0]['alt'] and config['hero_size']=='1284×722'
        assert doc.images[1]['alt']=='ELEMENT GROUP' and '2027' in doc.images[0]['alt']
        assert doc.images[2]['alt']=='' and doc.images[2]['role']=='presentation'
        assert not doc.backgrounds and 'paper-' not in source and 'bgcolor="#0d2b42"' in source
        assert all(img['width'] and img['height'] for img in doc.images)
        for src,name in zip([img['src'] for img in doc.images],images):
            asset = 'assets/'+name
            content = (folder/asset).read_bytes()
            assert content == (ROOT/asset).read_bytes()
            if mode=='https': assert src == base+asset
            if mode=='local': assert src == asset
            if mode=='data': assert base64.b64decode(src.split(',',1)[1]) == content
            if mode=='cid':
                assert src == f'cid:{name}@{prefix}'
                part = parts[src[4:]]
                assert part.get_content_disposition()=='inline' and part.get_payload(decode=True)==content

    with zipfile.ZipFile(folder/f'{prefix}-email.zip') as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {'index.html','email.html','email.txt','preview-offline.html',
                                    'campaign.json','README.md',prefix+'.eml', *('assets/'+i for i in images)}
        for path in z.namelist():
            assert z.read(path) == (folder/path).read_bytes()
    ratios = {key:contrast(color,'#ffffff') for key,color in {
        'body':'#242f39','title':'#0d2b42','greeting':'#72550a','wish':'#785a0d','emphasis':'#80610c'}.items()}
    ratios['signature'] = contrast('#f6f7fb','#03253f')
    ratios['ending'] = contrast('#e7c85a','#03253f')
    ratios['browser_link'] = contrast('#f0d978','#0d2b42')
    assert min(ratios.values()) >= 4.5
    results = dict(file_validation='passed',email_html_bytes=len(email_html.encode()),
                   images_bytes=sum((folder/'assets'/i).stat().st_size for i in images),
                   approved_text_matches_all_versions=True, eml_inline_images=len(parts),
                   zip_verified=True, contrast_ratios=ratios, email_clients_tested=[])
    browser = folder/'output/playwright/browser-validation.json'
    if browser.exists() and browser.stat().st_mtime >= max((folder/'index.html').stat().st_mtime, (ROOT/'templates/card.html').stat().st_mtime):
        checks = json.loads(browser.read_text())
        assert [c['width'] for c in checks]==[320,375,390,640,1280]
        for c in checks:
            assert c['width']==c['scrollWidth'] and c['card']==min(c['width'],640)
            assert c['images']==[[1284,722],[480,238],[1280,212]]
        results['chromium_browser_checks']=checks
    (folder/'validation.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print(prefix, 'OK', len(results.get('chromium_browser_checks',[])), 'browser sizes',ratios)

def main(prospects_only=False):
    if not prospects_only:
        verify(ROOT)
    verify(ROOT/'prospects')

if __name__ == '__main__':
    main()
