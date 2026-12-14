import json
import unittest

from generation.prepare import HERE, audit, validate_row, overlap
from training.targets import supervised_pair, answer_text


class GenerationTests(unittest.TestCase):
    def test_training_replay(self):
        self.assertEqual([len(rows) for rows in audit()], [2000, 40, 192, 200])

    def test_invented_quote(self):
        row = json.loads((HERE / 'batches.jsonl').read_text().splitlines()[10])
        row['answer']['findings'][0]['evidence_quote'] = 'Unsupported quote.'
        with self.assertRaisesRegex(ValueError, 'unsupported'):
            validate_row(row, row['task'], row['id'])

    def test_number_substitution(self):
        text = 'Single left temporal lesion now measures {} mm on imaging.'
        with self.assertRaisesRegex(ValueError, 'near-duplicate'):
            overlap({'train':[dict(id='a',report=text.format(5))],
                     'test':[dict(id='b',report=text.format(9))]})

    def test_target(self):
        self.assertEqual(answer_text({'answer':{'findings':[]}}), '{"findings":[]}')
        self.assertEqual(supervised_pair([1,2,3],[4,5]), ([1,2,3,4,5],[-100,-100,-100,4,5]))
