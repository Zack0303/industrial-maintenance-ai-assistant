import unittest
from citation_check import check_citations
from qa import Passage


class CitationCheckTests(unittest.TestCase):
    def setUp(self):
        self.sources = [Passage('pump.txt', 'Synthetic pump vibration record.', 1)]

    def test_known_citation_does_not_mean_claim_is_true(self):
        result = check_citations('The pump is guaranteed safe [pump.txt].', self.sources)
        self.assertEqual(result.status, 'known_sources_only')
        self.assertEqual(result.cited, ('pump.txt',))

    def test_missing_and_unknown_citations(self):
        self.assertEqual(check_citations('A possible issue.', self.sources).status, 'missing')
        result = check_citations('A claim [pump.txt] and [fake.txt].', self.sources)
        self.assertEqual(result.status, 'unknown_source')
        self.assertEqual(result.unknown, ('fake.txt',))

    def test_duplicates_and_other_brackets(self):
        result = check_citations('[pump.txt] [pump.txt] [P-101]', self.sources)
        self.assertEqual(result.cited, ('pump.txt',))
        self.assertEqual(result.status, 'known_sources_only')

if __name__ == '__main__':
    unittest.main()
