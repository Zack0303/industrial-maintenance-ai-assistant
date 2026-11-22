from pathlib import Path
import unittest
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[2]

class MLViewerTests(unittest.TestCase):
    def test_all_saved_experiments_render_without_model_execution(self):
        app=AppTest.from_file(str(ROOT/'evaluation/ml/app.py'),default_timeout=15).run()
        for option in ('第一轮：全部特征','第二轮：验证集选特征','第三轮：逐信号与配对对照','第四轮：按工况建模'):
            with self.subTest(option=option):
                app.selectbox[0].select(option).run()
                self.assertFalse(app.exception)
