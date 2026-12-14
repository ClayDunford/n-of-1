import json
import unittest

from pipeline import verify
from scripts.analysis import evaluate, load, longitudinal, rows, ROOT, sizes, size_summary


class SubmissionTests(unittest.TestCase):
    def test_splits(self):
        train, test, prompts = [json.loads(load(f'{part}.json')) for part in ('train','test','inputs')]
        self.assertEqual((len(train),len(test)),(2000,200))
        norm=lambda r:' '.join(r['report'].lower().split())
        self.assertFalse(set(map(norm,train)) & set(map(norm,test)))
        self.assertEqual(prompts,[{k:v for k,v in r.items() if k!='answer'} for r in test])
        self.assertEqual(len({r['id'] for r in test}),200)

    def test_heldout(self):
        scores,pairs = evaluate()
        self.assertEqual(dict(pairs),{(1,1):61,(1,0):2,(0,1):93,(0,0):44})
        self.assertEqual([sum(x['exact'] for x in s.values()) for s in scores.values()],[63,154])

    def test_sizes(self):
        a={'current_size':'4 × 5 mm','previous_size':'not stated'}
        b={'current_size':'4x5 mm','previous_size':'not stated'}
        c={'current_size':'not stated','previous_size':'4x5 mm'}
        self.assertEqual(sizes([a]),sizes([b]))
        self.assertNotEqual(sizes([a]),sizes([c]))
        self.assertNotEqual(sizes([a]),sizes([a,b]))

    def test_every_scan_against_export(self):
        recorded=rows('data/synthetic/longitudinal.csv')
        truth={(r['model'],r['file']):r for r in recorded}
        recomputed=longitudinal()
        self.assertEqual(len(truth),458)
        self.assertEqual(len(recomputed),len(truth))
        for row in recomputed:
            reference=truth[row['model'],row['file']]
            for key in ('parsed','exact','expected','predicted','hits'):
                self.assertEqual(row[key],int(reference[key]))
        for model,total in [('base',64),('joint2000',123)]:
            s=size_summary([r for r in recomputed if r['model']==model and r['patient']!='SYN01'])
            self.assertEqual((s['exact'],s['n'],s['expected']),(total,128,461))

    def test_pathology(self):
        case=json.loads((ROOT/'data/public/pathology.json').read_text())
        checks=verify.verify(case['answer'],case['ocr_excerpt'])
        self.assertEqual(checks,case['checks'])
        self.assertEqual(checks['laterality'],'value_not_in_quote')
