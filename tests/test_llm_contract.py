"""Exercise the optional API contract with a fake transport; no network call."""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch
from llm import generate
from qa import Passage


class LLMContractTests(unittest.TestCase):
    def test_payload_and_response_are_exercised_offline(self):
        body = {'choices': [{'message': {'content': 'Fictional vibration [pump.txt]'}}]}
        evidence = [Passage('pump.txt', 'Fictional pump vibration.', 1)]
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(body).encode())) as send:
            result = generate('泵振动', evidence, 'example-key', language='zh')
        self.assertEqual(result, 'Fictional vibration [pump.txt]')
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, 'https://api.openai.com/v1/chat/completions')
        self.assertIn('Respond in Chinese', payload['messages'][1]['content'])
        self.assertIn('[pump.txt] Fictional pump vibration.', payload['messages'][1]['content'])
        self.assertEqual(send.call_args.kwargs['timeout'], 30)

    def test_network_failure_is_translated(self):
        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError('offline')):
            with self.assertRaises(RuntimeError):
                generate('pump', [Passage('p.txt', 'text', 1)], 'example-key')

if __name__ == '__main__':
    unittest.main()
