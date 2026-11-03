import importlib.util
from pathlib import Path
import unittest
from workflow_graph import run_direct, run_graph

DATA = Path(__file__).resolve().parents[1] / 'data'
HAS_LANGGRAPH = importlib.util.find_spec('langgraph') is not None


class WorkflowTests(unittest.TestCase):
    @unittest.skipUnless(HAS_LANGGRAPH, 'optional LangGraph not installed')
    def test_graph_matches_direct_branches(self):
        for question, language, expected in [
            ('pump vibration', 'en', 'candidates'),
            ('compressor', 'en', 'no_evidence'),
            ('泵振动', 'zh', 'candidates'),
            ('  ', 'en', 'empty_question'),
            ('pump', 'fr', 'invalid_language'),
        ]:
            with self.subTest(question=question, language=language):
                direct = run_direct(question, language, DATA)
                graph = run_graph(question, language, DATA)
                self.assertEqual(graph, direct)
                self.assertEqual(graph['status'], expected)
                self.assertEqual(graph['review_status'], 'not_reviewed')
                if expected == 'candidates':
                    self.assertEqual(graph['passages'][0].source, 'pump.txt')

    @unittest.skipUnless(HAS_LANGGRAPH, 'optional LangGraph not installed')
    def test_retrieval_error_is_not_no_evidence(self):
        def failing(*_args):
            raise OSError('example failure')
        result = run_graph('pump', 'en', DATA, retriever=failing)
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['steps'], ['validate', 'retrieve', 'error'])
        self.assertEqual(result['passages'], [])

    @unittest.skipUnless(HAS_LANGGRAPH, 'optional LangGraph not installed')
    def test_candidate_not_mistaken_for_answer_or_review(self):
        result = run_graph('pump maintenance interval', 'en', DATA)
        self.assertEqual(result['status'], 'candidates')
        self.assertEqual(result['review_status'], 'not_reviewed')
        self.assertNotIn('maintenance interval', result['passages'][0].text.lower())


if __name__ == '__main__':
    unittest.main()
