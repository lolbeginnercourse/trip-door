"""Group external citations at the end of each generated page."""
import re
from html import escape, unescape
from urllib.parse import urlsplit

LINK = re.compile(r'<a\b(?P<attrs>[^>]*?\bhref="(?P<url>https?://[^"]+)"[^>]*)>(?P<label>.*?)</a>', re.S | re.I)


def collect_sources(path):
    body = path.read_text(encoding='utf-8')
    refs = {}
    def cite(match):
        url = unescape(match['url'])
        if urlsplit(url).hostname in {'mainitiworakunisuru.com','www.mainitiworakunisuru.com'}:
            return match[0]
        number, attrs, labels = refs.setdefault(url, (len(refs)+1, match['attrs'], {}))
        label = unescape(re.sub('<[^>]+>', '', match['label'])).strip()
        if label:
            labels[label] = None
        return f'<sup class="source-number" aria-label="出典{number}">[{number}]</sup>'

    body = LINK.sub(cite, body)
    search = 'id="exp100-search-form"' in body
    if not refs and not search:
        return
    section = []
    if search:
        section.append('<section id="result-sources" aria-label="検索結果の出典" hidden></section>')
    if refs:
        section.append('<section id="page-sources" style="overflow-wrap:anywhere;margin-block:2rem"><h2>出典・参考リンク</h2><ol>')
        for url, (number, attrs, labels) in refs.items():
            host = escape(urlsplit(url).hostname or '')
            label = escape(' ／ '.join(labels)) or host
            section.append(f'<li style="margin-block:.6em"><a{attrs}>{label}</a> <small>（{host}）</small></li>')
        section.append('</ol></section>')
    before, end, after = body.rpartition('</main>')
    if not end:
        raise ValueError(path)
    path.write_text(before + ''.join(section) + end + after, encoding='utf-8', newline='\n')
