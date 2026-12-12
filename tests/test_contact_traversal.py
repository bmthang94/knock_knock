"""Execute production traversal methods without importing the game runtime."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import os
import sys
core = os.environ.get('ONE_DRAGON_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac')
sys.path.insert(0, str(Path(core) / 'src'))
sys.path.insert(0, str(Path.cwd()))
from knock_knock_mac.app import KnockKnockApp
ns = {'Traversal': KnockKnockApp}


def row(name, y, available=True):
    return SimpleNamespace(name=name, center=SimpleNamespace(y=y), available=available, status='online')


class TraversalTest(unittest.TestCase):
    def make(self, pages):
        app = object.__new__(ns['Traversal'])
        app.ctx = SimpleNamespace(run_context=SimpleNamespace(is_context_running=True))
        app._homing_steps = 0
        app._trust_profile = None
        app.round_wait = lambda *a, **k: 'paused'
        app.round_fail = lambda *a, **k: 'failed'
        app.config = SimpleNamespace(max_invite_attempts=20, daily_invite_limit=20)
        app.invite_attempts = app.invite_done = 0
        app._need_scroll_top = False
        app.scanned_names = set()
        app.page = 0
        app.moves = []
        app.screenshot = lambda: None
        app._is_on_contact_list = lambda s: True
        app._read_remain = lambda s: 3
        app._read_agent_rows = lambda s: pages[app.page]
        def scroll(direction, wait=0):
            app.moves.append(direction)
            app.page = min(len(pages)-1, max(0, app.page + direction))
            return True
        app._scroll_list = scroll
        app._click = lambda *a, **k: None
        app._back_to_contact_list = lambda: True
        app.round_success = lambda *a, **k: k.get('status', 'success')
        app.round_retry = lambda *a, **k: 'retry'
        app.remain_before = 3
        return app

    def test_overlap_success_skip_busy_and_end(self):
        app = self.make([[row('A',10), row('busy',30,False), row('B',50)], [row('B',10),row('C',30)], [row('C',10),row('D',30)]])
        selected = []
        for finish in ('skip_and_next', 'verify_done', 'skip_and_next', 'verify_done'):
            self.assertEqual(app.pick_agent(), '已选中')
            selected.append(app.current_agent)
            getattr(app, finish)()
            self.assertFalse(app._need_scroll_top)
        self.assertEqual(selected, ['A','B','C','D'])
        self.assertEqual(app.pick_agent(), '没有可邀约')
        self.assertTrue(all(move == 1 for move in app.moves))

    def test_viewport_reset_after_return(self):
        app = self.make([[row('A',10)], [row('A',5),row('B',30)], [row('B',5),row('C',30)]])
        selected = []
        for _ in range(3):
            self.assertEqual(app.pick_agent(), '已选中')
            selected.append(app.current_agent)
            app.page = 0  # Returning to contacts may reset the actual viewport.
        self.assertEqual(selected, ['A','B','C'])

    def test_one_stationary_wheel_is_not_bottom(self):
        app = self.make([[row('busy',10,False)], [row('A',10)]])
        original = app._scroll_list
        calls = []
        def scroll(direction, wait=0):
            calls.append(direction)
            if len(calls) > 1:
                original(direction, wait)
            return True
        app._scroll_list = scroll
        self.assertEqual(app.pick_agent(), '已选中')
        self.assertEqual(app.current_agent, 'A')

    def test_page_budget_retries_instead_of_finishing(self):
        app = self.make([[row(str(i),10,False)] for i in range(20)])
        self.assertEqual(app.pick_agent(), 'retry')
        self.assertEqual(app.page, 15)

    def test_notification_summary(self):
        app = self.make([[row('A',10)]])
        app.trust_full_count = 2
        summary = app._summary_text(SimpleNamespace(success=False, status='停止；细节'))
        self.assertIn('0/20', summary)
        self.assertIn('2', summary)
        self.assertIn('停止', summary)
        self.assertNotIn('细节', summary)

    def test_unreadable_after_scroll_retries(self):
        app = self.make([[row('busy',10,False)], []])
        self.assertEqual(app.pick_agent(), 'retry')

    def test_homing_observed_and_bounded(self):
        app = self.make([[row('A',10)], [row('B',10)]])
        app.page = 1
        self.assertTrue(app._scroll_list_to_top())
        self.assertEqual(app.moves, [-1,-1,-1])
        app = self.make([[]])
        self.assertFalse(app._scroll_list_to_top())
        self.assertEqual(app.moves, [])

    def test_production_adapter_mapping_and_cancel(self):
        app = self.make([[row('A',10)]])
        calls = []
        app.ctx.controller = SimpleNamespace(scroll=lambda amount, point: calls.append(amount))
        for platform, expected in [('darwin', [-0.2, 0.2]), ('win32', [1, -1])]:
            calls.clear()
            with patch('knock_knock_mac.app.sys.platform', platform):
                self.assertTrue(KnockKnockApp._scroll_list(app, 1))
                self.assertTrue(KnockKnockApp._scroll_list(app, -1))
            self.assertEqual(calls, expected)
        app.ctx.run_context.is_context_running = False
        calls.clear()
        self.assertFalse(KnockKnockApp._scroll_list(app, 1, wait=10))
        self.assertEqual(calls, [])
        self.assertEqual(app.pick_agent(), 'paused')

    def test_homing_budget_persists_across_ocr_retries(self):
        app = self.make([[row('A',10)]])
        observations = iter([[row('A',10)], []] * 151)
        app._read_agent_rows = lambda s: next(observations)
        for _ in range(151):
            self.assertFalse(app._scroll_list_to_top())
        self.assertEqual(len(app.moves), 150)
        app._need_scroll_top = True
        self.assertEqual(app.pick_agent(), 'failed')

    def test_cancel_during_scroll_wait(self):
        app = self.make([[row('A',10)]])
        calls = []
        def scroll(amount, point):
            calls.append(amount)
            app.ctx.run_context.is_context_running = False
        app.ctx.controller = SimpleNamespace(scroll=scroll)
        self.assertFalse(KnockKnockApp._scroll_list(app, 1, wait=10))
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
