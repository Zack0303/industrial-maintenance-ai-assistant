import unittest
from evidence_check import assess_documents
from qa import Passage


class EvidenceHintsTests(unittest.TestCase):
    def test_conflicting_explicit_equipment_ids_block_summary(self):
        p = Passage('pump.txt', 'Synthetic P-101 pump vibration.', 1)
        for question in ('What caused p-999 pump vibration?', 'P-999的泵为什么振动？'):
            with self.subTest(question=question):
                hint = assess_documents(question, [p])
                self.assertEqual(hint.code, 'equipment_mismatch')
                self.assertTrue(hint.block_generation)

    def test_mixed_sources_are_flagged_even_when_one_matches(self):
        candidates = [Passage('pump.txt', 'P-101 pump.', 1), Passage('motor.txt', 'M-202 motor.', 1)]
        self.assertEqual(assess_documents('P-101 vibration?', candidates).code, 'equipment_mismatch')

    def test_matching_or_missing_id_is_not_proof(self):
        self.assertEqual(assess_documents('P-101 vibration?', [Passage('p.txt', 'P-101 vibration.', 1)]).code, 'unverified')
        self.assertEqual(assess_documents('P-101 vibration?', [Passage('p.txt', 'Pump vibration.', 1)]).code, 'unverified')
        self.assertEqual(assess_documents('pump vibration?', [Passage('p.txt', 'P-999 pump.', 1)]).code, 'unverified')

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
