"""Scoring and evidence queries for the notebook. All inputs are local."""
import csv
import json
import re
from collections import Counter
from pathlib import Path

from pipeline.benchmark import score, counts

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / 'data/synthetic'


def rows(name):
    with (ROOT/name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load(name):
    return (SYN / name).read_text(encoding='utf-8')


def evaluate(prediction_dir=None):
    refs = json.loads(load('test.json'))
    reference = {r['id']: r for r in refs}
    scores, exact = {}, {}
    for name in ('base','joint2000'):
        file = (Path(prediction_dir)/name/'predictions.json' if prediction_dir
                else SYN/(name+'.json'))
        predictions = json.loads(file.read_text())
        if any(p['model'] != name for p in predictions):
            raise ValueError('Wrong model label')
        scores[name] = score(refs,predictions)['metrics']
        exact[name] = {p['id']:counts(reference[p['id']], p)['exact'] for p in predictions}
    pairs = Counter((exact['base'][k], exact['joint2000'][k]) for k in reference)
    return scores, pairs


def sizes(items):
    """Pair units and dimensions with their temporal role, retaining multiplicity."""
    def normalize(value):
        return re.sub(r'\s+', '', re.sub(r'\bby\b','x',value.casefold().replace('×','x')))
    return Counter((role,normalize(r[role])) for r in items
                   for role in ('current_size','previous_size')
                   if r[role].strip().casefold() not in ('','not stated'))


def longitudinal():
    """Replay size scoring using just the size fields, without clinical narratives."""
    result = []
    for file, record in json.loads(load('sizes.json')).items():
        expected = sizes(record['reference'])
        for model in ('base','joint2000'):
            prediction = record[model]
            observed = sizes(prediction or [])
            result.append(dict(model=model,file=file,patient=file.split('_')[0],
                               parsed=prediction is not None,
                               exact=prediction is not None and expected==observed,
                               expected=sum(expected.values()), predicted=sum(observed.values()),
                               hits=sum((expected & observed).values())))
    return result


def size_summary(records):
    totals = {field:sum(r[field] for r in records) for field in
              ('parsed','exact','expected','predicted','hits')}
    totals['n'] = len(records)
    totals['f1'] = 2*totals['hits']/(totals['expected']+totals['predicted'])
    return totals


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--predictions', type=Path)
    scores,pairs = evaluate(parser.parse_args().predictions)
    for model, result in scores.items():
        print(model, sum(v['exact'] for v in result.values()), 'of 200 exact')
    print('Paired matches (base, tuned)', sorted(pairs.items()))
