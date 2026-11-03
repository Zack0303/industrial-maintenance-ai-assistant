import unittest
from evidence_check import assess_documents
from qa import Passage


class EvidenceHintsTests(unittest.TestCase):
    def test_no_documents_cannot_generate(self):
        self.assertEqual(assess_documents('pump vibration', []).code, 'no_documents')
        self.assertTrue(assess_documents('pump vibration', []).block_generation)

    def test_missing_interval_clue_blocks_generation_in_both_languages(self):
        examples = [
            ('What is the pump maintenance interval?', 'Pump vibration: a fictional record.'),
            ('泵的维修周期是多久？', '模拟泵振动记录，供工程师审核。'),
        ]
        for question, text in examples:
            with self.subTest(question=question):
                hint = assess_documents(question, [Passage('pump.txt', text, 1)])
                self.assertEqual(hint.code, 'interval_clue_missing')
                self.assertTrue(hint.block_generation)

    def test_clue_is_not_a_sufficiency_or_truth_verdict(self):
        # A phrase can occur in misleading or explicitly negative text.
        p = Passage('pump.txt', 'Maintenance interval is unknown; never assume every 6 months.', 1)
        hint = assess_documents('pump maintenance interval?', [p])
        self.assertEqual(hint.code, 'unverified')
        self.assertFalse(hint.block_generation)

    def test_unsupported_paraphrase_is_not_claimed_as_supported(self):
        # This rule does not understand all wording and deliberately makes no success claim.
        p = Passage('motor.txt', 'Motor temperature was elevated.', 1)
        hint = assess_documents('What is the motor lubricant capacity?', [p])
        self.assertEqual(hint.code, 'unverified')


if __name__ == '__main__':
    unittest.main()
