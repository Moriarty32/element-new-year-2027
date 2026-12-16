#!/usr/bin/env python3
"""Check deliverable contracts without claiming an actual email-client render."""
from pathlib import Path
from html.parser import HTMLParser
from email import policy
from email.parser import BytesParser
import json
import re

ROOT = Path(__file__).resolve().parents[1]

class Document(HTMLParser):
    def __init__(self, value):
        super().__init__(convert_charrefs=True)
        self.images, self.links, self.tables, self.tags = [], [], [], []
        self.feed(value)
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.tags.append(tag)
        if tag == 'img': self.images.append(d)
        if tag == 'a': self.links.append(d)
        if tag == 'table': self.tables.append(d)

email_html = (ROOT / 'email.html').read_text()
doc = Document(email_html)
assert len(doc.images) == 2
assert all(i.get('alt') and i.get('width') and i.get('height') for i in doc.images)
assert all(i['src'].startswith('https://') for i in doc.images)
assert all(t.get('role') == 'presentation' for t in doc.tables)
assert all(a.get('href', '').startswith('https://') for a in doc.links)
assert not any(t in doc.tags for t in ['script', 'iframe', 'link'])
assert not re.search(r'\{\{|\}\}|background-image|font-face|calc\(', email_html)
assert '2026' not in email_html
assert 'prefers-color-scheme: dark' not in email_html
assert len(email_html.encode()) < 100_000
assert '<!--[if mso]>' in email_html and 'width="600"' in email_html

message = BytesParser(policy=policy.default).parsebytes((ROOT / 'element-prospects-2027.eml').read_bytes())
assert message.get_content_type() == 'multipart/alternative'
assert message['X-Unsent'] == '1'
assert not message.get('To') and not message.get('From')
assert message.get_body(preferencelist=('plain',)).get_content().replace('\r\n', '\n').strip() == (ROOT / 'email.txt').read_text().strip()
cid_html = message.get_body(preferencelist=('html',)).get_content()
cid_references = set(re.findall(r'src="cid:([^"]+)"', cid_html))
cid_parts = {part['Content-ID'].strip('<>'): part for part in message.walk() if part['Content-ID']}
assert cid_references == set(cid_parts) and len(cid_parts) == 2
for cid, part in cid_parts.items():
    assert part.get_content_disposition() == 'inline'
    assert part.get_payload(decode=True) == (ROOT / 'assets' / cid.split('@')[0]).read_bytes()

for path in ['index.html']:
    page = Document((ROOT / path).read_text())
    for attrs in page.images + page.links:
        url = attrs.get('src', attrs.get('href', ''))
        if not url.startswith(('https://', '#')) and url != 'validation.json':
            assert (ROOT / url).is_file(), (path, url)

def luminance(color):
    channels = [int(color[n:n+2], 16) / 255 for n in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(a * b for a, b in zip(linear, [.2126, .7152, .0722]))
def contrast(a, b):
    values = sorted([luminance(a), luminance(b)])
    return round((values[1] + .05) / (values[0] + .05), 2)

ratios = {label: contrast(color, '#e6eff9') for label, color in {
    'body_text': '#304e64', 'headings': '#17364b', 'year_large_text': '#087cab', 'small_label': '#4b6476'
}.items()}
assert ratios['body_text'] >= 4.5 and ratios['headings'] >= 4.5
assert ratios['small_label'] >= 4.5 and ratios['year_large_text'] >= 3
results = {
    'file_validation': 'passed',
    'email_html_bytes': len(email_html.encode()),
    'hero_jpeg_bytes': (ROOT / 'assets/hero-2027.jpg').stat().st_size,
    'images_have_alt_and_dimensions': True,
    'email_image_urls_absolute_https': True,
    'local_links_and_assets_exist': True,
    'all_layout_tables_presentational': True,
    'no_javascript_external_fonts_or_css_background_images': True,
    'no_unresolved_template_variables': True,
    'eml_plain_html_and_two_matching_inline_cid_parts': True,
    'eml_sender_and_recipients_not_set': True,
    'contrast_on_card_background': ratios,
    'email_clients_tested': [],
    'limitation': 'Browser and source checks do not replace a real send through the selected email platform.'
}
browser = ROOT / 'output/playwright/browser-validation.json'
if browser.exists():
    results['chromium_browser_checks'] = json.loads(browser.read_text())
(ROOT / 'validation.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(results, ensure_ascii=False, indent=2))
