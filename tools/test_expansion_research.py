import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.expansion_research import load,validate,stats,path,HUB
from tools.build_public import build,verify
class ExpansionResearchTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=load();cls.sources=validate(cls.d);cls.stores={s['store_id']:s for s in cls.d['stores']}
  cls.tmp=TemporaryDirectory();cls.out=Path(cls.tmp.name)/'site'
  cls.manifest=build(cls.out,include_expansion=True)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_cohort_scope(self):
  self.assertEqual(len(self.stores),93)
  self.assertEqual(len(list(self.out.rglob('*.html'))),437)
  self.assertEqual(self.manifest['expansion_research_stats'],stats(self.d))
  self.assertFalse(self.manifest['approved_pages'])
  self.assertNotIn(HUB,self.manifest['candidate_pages'])
  self.assertIn(HUB,(self.out/'index.html').read_text())
  verify(self.out)
 def test_nonoffering_and_scope(self):
  self.assertEqual(self.stores['minit:normal']['services']['shoe_waterproof']['listing']['status'],'利用不可')
  s=self.stores['minit:2007']
  self.assertEqual(s['services']['suitcase_wheel']['conditions']['fee']['scope'],'chain_policy_for_listed_service')
  self.assertEqual(s['services']['suitcase_specialist']['listing']['status'],'掲載確認')
  self.assertEqual(self.stores['kitamura:4125']['services'].get('self_photo_studio'),None)
  self.assertEqual(self.stores['kinkos:n001']['services']['heat_transfer_self']['price_examples'][0]['yen'],1650)
  self.assertEqual(self.stores['kinkos:n001']['services']['heat_transfer_staff']['price_examples'][0]['yen'],1980)
 def test_linked_individual_pages(self):
  for s in self.stores.values():
   p=self.out/path(s);self.assertTrue(p.is_file())
   self.assertIn('noindex,follow',p.read_text())
  self.assertFalse((self.out/'data/expansion-research-20261227.json.gz').exists())
