"""数学题生成必须稳定满足确认的数值和选项约束。"""

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT.parent) not in sys.path:
    sys.path.insert(0, str(ROOT.parent))

from astrbot_plugin_group_welcome.business.math_question import create_question


class MathQuestionTest(unittest.TestCase):
    """覆盖题目范围、选项唯一性和正确下标。"""

    def test_generated_questions_stay_inside_confirmed_rules(self) -> None:
        """多种随机种子下都由两个 0–100 整数生成唯一正确答案。"""

        for seed in range(300):
            item = create_question(rng=random.Random(seed), question_id=str(seed))
            self.assertIn(item.operator, ("+", "-"))
            self.assertTrue(0 <= item.left <= 100)
            self.assertTrue(0 <= item.right <= 100)
            answer = (
                item.left + item.right
                if item.operator == "+"
                else item.left - item.right
            )
            self.assertTrue(0 <= answer <= 100)
            self.assertEqual(len(item.options), 3)
            self.assertEqual(len(set(item.options)), 3)
            self.assertTrue(all(0 <= option <= 100 for option in item.options))
            self.assertEqual(item.options[item.correct_index], answer)
            self.assertEqual(item.options.count(answer), 1)


if __name__ == "__main__":
    unittest.main()
