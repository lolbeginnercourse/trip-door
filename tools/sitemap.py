"""Offline candidate only. Never publish the output before editorial approval."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys

base = 'https://mainitiworakunisuru.com/'
topics = ['embroidery', 'laminate', 'photo', 'randoseru', 'tshirt', 'wood']
approved_scope = {'index.html', 'method.html', 'status.html', 'research.html',
                  'knowledge.html', 'photo-report.html', 'embroidery-report.html',
                  'laminate-report.html', *(f'topics/{topic}.html' for topic in topics)}
root = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
titles = set()
for path in sorted(approved_scope):
    html = Path(path).read_text()
    title = html.split('<title>')[1].split('</title>')[0]
    assert title.strip() and title not in titles and '<h1' in html and '<main' in html
    titles.add(title)
    ET.SubElement(ET.SubElement(root, 'url'), 'loc').text = base + ('' if path == 'index.html' else path)
ET.indent(root)
ET.ElementTree(root).write(sys.stdout.buffer, encoding='utf-8', xml_declaration=True)
