"""DPI refresh targets only this window and preserves deliberate scale policy."""
import copy
import os
import unittest
from unittest.mock import Mock, patch

from desktop import DesktopPet
from native_coordinates import refresh_window_dpi


class NativeDpiRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            'QT_SCREEN_SCALE_FACTORS': '', 'QT_DEVICE_PIXEL_RATIO': '',
            'QT_FONT_DPI': '', 'QT_ENABLE_HIGHDPI_SCALING': '1',
            'QT_SCALE_FACTOR_ROUNDING_POLICY': 'PassThrough', 'QT_SCALE_FACTOR': '1',
        }))
        self.api = Mock()
        self.api.GetDpiForWindow.return_value = 192
        self.api.GetWindowDpiAwarenessContext.return_value = 42
        self.api.GetAwarenessFromDpiAwarenessContext.return_value = 2

    def test_matching_native_and_qt_dpi_sends_no_notification(self):
        self.assertFalse(refresh_window_dpi(71, 2, self.api))
        self.api.SendMessageW.assert_not_called()

    def test_desync_refreshes_only_the_supplied_window_without_pointer_parameters(self):
        self.assertTrue(refresh_window_dpi(71, 1, self.api))
        self.api.GetDpiForWindow.assert_called_once_with(71)
        self.api.GetWindowDpiAwarenessContext.assert_called_once_with(71)
        self.api.SendMessageW.assert_called_once_with(71, 0x001A, 0, 0)
        self.api.SetWindowPos.assert_not_called()
        self.api.SetThreadDpiAwarenessContext.assert_not_called()

    def test_missing_native_dpi_does_not_guess_a_scale(self):
        self.api.GetDpiForWindow.return_value = 0
        self.assertFalse(refresh_window_dpi(71, 1, self.api))
        self.api.SendMessageW.assert_not_called()

    def test_missing_or_non_per_monitor_context_is_not_reinterpreted(self):
        for context, awareness in ((0, 2), (42, 0), (42, 1), (42, -1)):
            with self.subTest(context=context, awareness=awareness):
                self.api.GetWindowDpiAwarenessContext.return_value = context
                self.api.GetAwarenessFromDpiAwarenessContext.return_value = awareness
                self.assertFalse(refresh_window_dpi(71, 1, self.api))
        self.api.SendMessageW.assert_not_called()

    def test_explicit_environment_scale_and_rounding_are_preserved(self):
        policies = (
            ('QT_SCALE_FACTOR', '1.5'), ('QT_SCALE_FACTOR', 'invalid'),
            ('QT_SCREEN_SCALE_FACTORS', 'DISPLAY1=1.5'),
            ('QT_DEVICE_PIXEL_RATIO', '1'), ('QT_FONT_DPI', '120'),
            ('QT_ENABLE_HIGHDPI_SCALING', '0'),
            ('QT_SCALE_FACTOR_ROUNDING_POLICY', 'Round'),
            ('QT_SCALE_FACTOR_ROUNDING_POLICY', 'Floor'),
        )
        for key, value in policies:
            with self.subTest(policy=key, value=value), patch.dict(os.environ, {key: value}):
                self.assertFalse(refresh_window_dpi(71, 1, self.api))
        self.api.SendMessageW.assert_not_called()

    def test_unit_scale_and_passthrough_allow_recovery(self):
        with patch.dict(os.environ, {'QT_SCALE_FACTOR': '1.0',
                                    'QT_SCALE_FACTOR_ROUNDING_POLICY': 'passthrough'}):
            self.assertTrue(refresh_window_dpi(71, 1, self.api))
        self.api.SendMessageW.assert_called_once_with(71, 0x001A, 0, 0)

    def test_invalid_qt_metrics_do_not_generate_a_refresh_storm(self):
        for ratio in (0, -1, float('inf'), float('nan'), None, 'invalid'):
            with self.subTest(ratio=ratio):
                self.assertFalse(refresh_window_dpi(71, ratio, self.api))
        self.api.SendMessageW.assert_not_called()


class RefreshOwner:
    request_native_dpi_refresh = DesktopPet.request_native_dpi_refresh

    def __init__(self):
        self.isVisible = Mock(return_value=True)
        self.dragging = False
        self.winId = Mock(return_value=71)
        self.devicePixelRatioF = Mock(return_value=1)
        self.request_display_reflow = Mock()
        self.request_decode_sync = Mock()
        self.settings = dict(scale=.67, move_speed=67, random_interval=6,
                             wander_zone=[.87, 0, 1, .98])


class DesktopDpiRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('desktop.sys.platform', 'win32'))
        self.enterContext(patch('desktop.QApplication.platformName', return_value='windows'))
        self.clock = self.enterContext(patch('desktop.time.monotonic', return_value=100))
        self.queued = []
        self.schedule = self.enterContext(patch('desktop.QTimer.singleShot',
            side_effect=lambda delay, owner, callback: self.queued.append(callback)))
        self.refresh = self.enterContext(patch('native_coordinates.refresh_window_dpi', return_value=True))
        self.owner = RefreshOwner()

    def test_native_notification_is_deferred_off_the_current_layout_stack(self):
        self.owner.request_native_dpi_refresh()
        self.refresh.assert_not_called()
        self.schedule.assert_called_once()
        self.assertEqual(self.schedule.call_args.args[:2], (0, self.owner))
        self.queued.pop()()
        self.refresh.assert_called_once_with(71, 1)
        self.owner.request_display_reflow.assert_called_once_with()
        self.owner.request_decode_sync.assert_called_once_with()

    def test_repeated_requests_coalesce_and_resume_after_cooldown(self):
        self.owner.request_native_dpi_refresh()
        self.owner.request_native_dpi_refresh()
        self.assertEqual(len(self.queued), 1)
        self.queued.pop()()
        self.clock.return_value = 101
        self.owner.request_native_dpi_refresh()
        self.assertFalse(self.queued)
        self.clock.return_value = 102.1
        self.owner.request_native_dpi_refresh()
        self.assertEqual(len(self.queued), 1)

    def test_synchronous_native_events_cannot_reenter_layout_recovery(self):
        def native_events(*unused):
            self.assertTrue(self.owner._native_dpi_refreshing)
            self.clock.return_value = 200
            self.owner.request_native_dpi_refresh()
            DesktopPet.ensure_on_screen(self.owner)
            return True
        self.refresh.side_effect = native_events
        self.owner.request_native_dpi_refresh()
        self.queued.pop()()
        self.assertFalse(self.queued)
        self.assertFalse(self.owner._native_dpi_refreshing)
        self.refresh.assert_called_once()

    def test_refresh_does_not_modify_saved_user_parameters(self):
        before = copy.deepcopy(self.owner.settings)
        self.owner.request_native_dpi_refresh()
        self.queued.pop()()
        self.assertEqual(self.owner.settings, before)

    def test_no_metric_change_does_not_start_reflow_or_redecode(self):
        self.refresh.return_value = False
        self.owner.request_native_dpi_refresh()
        self.queued.pop()()
        self.owner.request_display_reflow.assert_not_called()
        self.owner.request_decode_sync.assert_not_called()

    def test_native_failure_releases_reentrancy_guard_and_can_retry(self):
        self.refresh.side_effect = OSError('native fixture failure')
        self.owner.request_native_dpi_refresh()
        with self.assertRaisesRegex(OSError, 'native fixture failure'):
            self.queued.pop()()
        self.assertFalse(self.owner._native_dpi_refreshing)
        self.clock.return_value = 103
        self.refresh.side_effect = None
        self.owner.request_native_dpi_refresh()
        self.queued.pop()()
        self.assertEqual(self.refresh.call_count, 2)

    def test_hidden_or_dragged_window_does_not_schedule_native_work(self):
        self.owner.isVisible.return_value = False
        self.owner.request_native_dpi_refresh()
        self.owner.isVisible.return_value = True
        self.owner.dragging = True
        self.owner.request_native_dpi_refresh()
        self.assertFalse(self.queued)

    def test_deferred_request_rechecks_visibility_and_drag_state(self):
        self.owner.request_native_dpi_refresh()
        self.owner.dragging = True
        self.queued.pop()()
        self.refresh.assert_not_called()
        self.clock.return_value = 103
        self.owner.dragging = False
        self.owner.request_native_dpi_refresh()
        self.owner.isVisible.return_value = False
        self.queued.pop()()
        self.refresh.assert_not_called()

    def test_other_platforms_do_not_schedule_windows_messages(self):
        with patch('desktop.sys.platform', 'linux'):
            self.owner.request_native_dpi_refresh()
        with patch('desktop.QApplication.platformName', return_value='offscreen'):
            self.owner.request_native_dpi_refresh()
        self.assertFalse(self.queued)

    def test_periodic_diagnostics_enters_dpi_recovery_before_snapshot_collection(self):
        class SnapshotBoundary(Exception):
            pass
        self.owner.request_native_dpi_refresh = Mock(side_effect=SnapshotBoundary)
        with self.assertRaises(SnapshotBoundary):
            DesktopPet.record_state(self.owner)
        self.owner.request_native_dpi_refresh.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
