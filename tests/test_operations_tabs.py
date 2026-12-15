import unittest

from component.operations_tabs import OperationsTabs


class OperationsTabsTests(unittest.TestCase):
    def test_reopening_activates_without_duplicate(self):
        tabs = OperationsTabs()
        tabs.open(1)
        tabs.open(2)
        tabs.open(1)
        self.assertEqual(tabs.open_ids, [1, 2])
        self.assertEqual(tabs.active_id, 1)

    def test_closing_inactive_preserves_active(self):
        tabs = OperationsTabs()
        tabs.open(1)
        tabs.open(2)
        tabs.close(1)
        self.assertEqual(tabs.open_ids, [2])
        self.assertEqual(tabs.active_id, 2)

    def test_closing_active_selects_left_neighbor(self):
        tabs = OperationsTabs()
        for tool_id in [1, 2, 3]:
            tabs.open(tool_id)
        tabs.open(2)
        tabs.close(2)
        self.assertEqual(tabs.open_ids, [1, 3])
        self.assertEqual(tabs.active_id, 1)

    def test_closing_first_selects_next(self):
        tabs = OperationsTabs()
        tabs.open(1)
        tabs.open(2)
        tabs.open(1)
        tabs.close(1)
        self.assertEqual(tabs.active_id, 2)

    def test_close_all_and_reopen(self):
        tabs = OperationsTabs()
        tabs.open(1)
        tabs.close(1)
        self.assertEqual(tabs.open_ids, [])
        self.assertIsNone(tabs.active_id)
        tabs.close(99)
        self.assertIsNone(tabs.active_id)
        tabs.open(2)
        self.assertEqual(tabs.open_ids, [2])
        self.assertEqual(tabs.active_id, 2)

    def test_page_instances_are_independent(self):
        first, second = OperationsTabs(), OperationsTabs()
        first.open(1)
        self.assertEqual(second.open_ids, [])
        self.assertIsNone(second.active_id)
