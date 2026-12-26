"""Offline review candidate. Publishing a sitemap before approval would contradict noindex."""
import argparse,json,sys,contextlib
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from tools.build_public import build,verify,DOMAIN,canonical_page
def candidate_xml(manifest):
    root=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in sorted(set(manifest['candidate_pages'])|set(manifest.get('release_foundations',[]))):
        node=ET.SubElement(root,'url')
        ET.SubElement(node,'loc').text=canonical_page(path)
        ET.SubElement(node,'lastmod').text='2026-12-26'
    ET.indent(root)
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--candidate',action='store_true');a=ap.parse_args()
    if not a.candidate:raise SystemExit('No approved indexable pages. Use --candidate only for private review.')
    with TemporaryDirectory() as d:
        target=Path(d)/'site';m=build(target)
        with contextlib.redirect_stdout(sys.stderr):verify(target,m['approved_pages'])
        sys.stdout.buffer.write(candidate_xml(m))
