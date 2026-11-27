"""Route collection/resume exercises the real bubble transition and stop API."""
import os,time,unittest,copy
os.environ['QT_QPA_PLATFORM']='offscreen'
from unittest.mock import patch
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from roaming import WalkPlan
import test_edge_dock as fixture

class AutonomousBoundaryTests(unittest.TestCase):
    @staticmethod
    def pet():
        from types import SimpleNamespace
        route=SimpleNamespace(pending_start=False,paused_until=None,queue=[])
        pet=SimpleNamespace(
            isVisible=lambda:True,dragging=False,throwing=False,walking=False,
            next_chain=0,buffer_until=0,status_hold=0,roaming=route,
            settings=dict(status_actions=False,random_interval=10,action_gap=1,no_move=False,wander_horizontal_only=True),
            random_actions=True,wandering=True,variants=[],idles=[],manifest={})
        pet.requested=[]
        def start_walk(kind=None):pet.requested.append(kind);pet.walking=True
        pet.start_walk=start_walk
        return pet
    def test_walk_uses_exact_thirty_percent_gate(self):
        from desktop import DesktopPet
        pet=self.pet()
        with patch('desktop.random.random',return_value=.299),patch('desktop.random.choices',return_value=['flight']) as choices:
            self.assertTrue(DesktopPet.autonomous_boundary(pet,10));choices.assert_called_once_with(('flight','walk','run'),weights=(27,.5,2.5))
        self.assertEqual(pet.requested,['flight'])
        for expected in ('flight','walk','run'):
            pet=self.pet()
            with patch('desktop.random.random',return_value=.299),patch('desktop.random.choices',return_value=[expected]) as pick:
                self.assertTrue(DesktopPet.autonomous_boundary(pet,10))
            pick.assert_called_once_with(('flight','walk','run'),weights=(27,.5,2.5))
            self.assertEqual(pet.requested,[expected])
        pet=self.pet()
        with patch('desktop.random.random',side_effect=[.30]) as gate,patch('desktop.random.choices',return_value=['idle']) as choices:
            self.assertFalse(DesktopPet.autonomous_boundary(pet,10));choices.assert_called_once()
            self.assertEqual(gate.call_count,1)
        self.assertFalse(pet.walking)
    def test_requested_action_weights_preserve_move_gate_and_split_remaining_categories(self):
        from desktop import MOVE_CHANCE,MOVE_KIND_WEIGHTS,RANDOM_ACTION_WEIGHTS,RANDOM_VARIANT_SHARE,random_variant_weights
        names=['龙族契约','幼龙吐息','宝藏收藏']+[f'普通动作{i}' for i in range(17)]
        weights=random_variant_weights([dict(name=name) for name in names])
        self.assertAlmostEqual(MOVE_CHANCE,.30)
        self.assertEqual(MOVE_KIND_WEIGHTS,(27,.5,2.5))
        for weight,expected in zip(MOVE_KIND_WEIGHTS,(.27,.005,.025)):
            self.assertAlmostEqual(MOVE_CHANCE*weight/sum(MOVE_KIND_WEIGHTS),expected)
        self.assertEqual(RANDOM_ACTION_WEIGHTS,(2,1,7))
        self.assertAlmostEqual(RANDOM_VARIANT_SHARE,.49)
        self.assertAlmostEqual(sum(weights),1)
        for name,expected in (('龙族契约',.0525),('幼龙吐息',.0875),('宝藏收藏',.0525)):
            index=names.index(name);self.assertAlmostEqual(RANDOM_VARIANT_SHARE*weights[index],expected)
        ordinary=RANDOM_VARIANT_SHARE*weights[names.index('普通动作0')]
        self.assertAlmostEqual(ordinary,.0175)
    def test_seeded_decisions_match_requested_probabilities(self):
        from collections import Counter
        from random import Random
        from desktop import DesktopPet
        pet=self.pet();counts=Counter();pet.walk_direction=1
        pet.manifest={'turnAnimations':[{'name':'turn'}]}
        pet.variants=[{'name':name} for name in ['幼龙吐息','龙族契约','宝藏收藏']+[f'普通动作{i}' for i in range(17)]]
        def start_walk(kind):counts[kind]+=1;pet.walking=True
        def play(item,mode):counts[mode]+=1;return True
        pet.start_walk=start_walk;pet.play=play
        pet.choose=lambda item:counts.update([item['name']])
        total=100000
        with patch('desktop.random',Random(20261121)):
            for _ in range(total):
                pet.walking=False;pet.next_chain=0
                if not DesktopPet.autonomous_boundary(pet,10):counts['idle']+=1
        expected={'flight':.27,'walk':.005,'run':.025,'idle':.14,'turn':.07,
                  '幼龙吐息':.0875,'龙族契约':.0525,'宝藏收藏':.0525}
        expected.update({f'普通动作{i}':.0175 for i in range(17)})
        self.assertEqual(sum(counts.values()),total)
        for kind,share in expected.items():
            self.assertAlmostEqual(counts[kind]/total,share,delta=.004,msg=kind)
    def test_walk_gate_is_skipped_when_roaming_is_disabled(self):
        from desktop import DesktopPet
        pet=self.pet();pet.wandering=False
        with patch('desktop.random.random') as gate,patch('desktop.random.choices',return_value=['idle']):
            self.assertFalse(DesktopPet.autonomous_boundary(pet,10));gate.assert_not_called()
    def test_settings_blocks_resume_without_starving_idle_actions(self):
        from types import SimpleNamespace
        from desktop import DesktopPet
        route=SimpleNamespace(pending_start=False,paused_until=1,queue=[(1,2)])
        pet=SimpleNamespace(
            isVisible=lambda:True,dragging=False,throwing=False,walking=False,
            next_chain=0,buffer_until=0,status_hold=0,roaming=route,
            settings=dict(status_actions=False,random_interval=10,action_gap=1),
            _materials_missing=False,settings_dialog=SimpleNamespace(isVisible=lambda:True),
            random_actions=True,wandering=True)
        pet.start_walk=lambda:DesktopPet.start_walk(pet)
        with patch('desktop.random.choices',return_value=['idle']) as pick:
            DesktopPet.autonomous_boundary(pet,10)
        pick.assert_called_once()
        self.assertEqual(route.queue,[(1,2)])
        self.assertEqual(pet.next_chain,21)

class InteractionTests(unittest.TestCase):
    setUp=fixture.DockTests.setUp
    tearDown=fixture.DockTests.tearDown
    def ready(self,mode='auto'):
        p=self.p;p.apply_settings(dict(wandering=True,status_actions=False,bubble_mode=mode),save=False)
        p.bubble.set_mode(mode);fixture.settle(p)
        p.bubble._minimal_normal_open=True;p.bubble.auto_compact=False;p.bubble.redraw();fixture.settle(p)
        p.gate.state='idle';p.locomotion.cancel();return p
    def test_collects_before_moving_without_saving_capsule_preference(self):
        for mode in ('auto','mini','minimal'):
            p=self.ready(mode);r=p.roaming;r.cancel();saved=copy.deepcopy(p.settings)
            self.assertFalse(r.prepare_panel(10));self.assertTrue(r.pending_start)
            self.assertFalse(p.walking);fixture.settle(p)
            self.assertTrue(r.prepare_panel(11));self.assertTrue(p.bubble.is_compact())
            self.assertEqual(p.bubble.compact_kind(),'minimal' if mode=='minimal' else 'mini')
            self.assertEqual(p.settings,saved)
            p.bubble.evaluate_mode(now=time.monotonic()+200);self.assertTrue(p.bubble.is_compact())
    def test_interruption_keeps_current_leg_and_uses_natural_stop(self):
        p=self.ready();r=p.roaming;r.queue=[(100,200)];p.walking=True;p.walk_target=(300,400,(0,0,900,900))
        with patch.object(p,'stop_walk',wraps=p.stop_walk) as stop:
            r.interrupt(20);stop.assert_called_once_with(land=True,preserve_route=True)
        self.assertEqual(r.queue,[(300,400),(100,200)]);self.assertFalse(p.walking);self.assertEqual(r.paused_until,25)
        r.activity(23);self.assertEqual(r.paused_until,28)
        p.locomotion.cancel()
        with patch.object(p,'start_walk') as start:
            r.tick(27.99);start.assert_not_called();r.tick(28);start.assert_called_once()
    def test_landing_finishes_before_resume_even_after_five_seconds(self):
        p=self.ready();r=p.roaming;r.paused_until=10
        with patch.object(p,'start_walk') as start:
            p.locomotion.phase='exit'
            r.tick(20);start.assert_not_called()
            p.locomotion.cancel();r.tick(20);start.assert_called_once()
    def test_detached_panel_is_never_collected_or_paused_by_card_click(self):
        p=self.ready();p.settings['panel_detached']=True;r=p.roaming
        before=p.bubble.size_transition.visible_geometry()
        self.assertTrue(r.prepare_panel(10));self.assertFalse(p.bubble.is_compact())
        p.walking=True;p.walk_target=(300,400,(0,0,900,900));r.interrupt(20)
        self.assertTrue(p.walking);self.assertIsNone(r.paused_until)
        self.assertEqual(before,p.bubble.size_transition.visible_geometry());p.walking=False
    def test_real_button_events_extend_pause_without_consuming_click(self):
        p=self.ready();r=p.roaming;r.paused_until=time.monotonic()-1
        before=time.monotonic();QTest.mouseClick(p.bubble,Qt.MouseButton.LeftButton,pos=QPoint(5,5))
        self.assertGreaterEqual(r.paused_until,before+5)
    def test_timeout_cannot_park_an_interrupted_route_in_the_center(self):
        r=self.p.roaming;r.last=WalkPlan((),(100,100,500,500),fast_cross=False)
        self.assertFalse(r.may_timeout(300,300));self.assertTrue(r.may_timeout(50,300))
        self.assertGreaterEqual(r.speed(300,300,55),180)
        r.last=WalkPlan((),(100,100,500,500),mode='zone')
        self.assertEqual(r.speed(300,300,55),55)
    def test_actual_walk_waits_for_collection_and_expand_interrupts_it(self):
        p=self.ready();r=p.roaming
        with patch.object(p,'underMouse',return_value=False),patch.object(p.bubble,'underMouse',return_value=False),patch.object(p,'play',return_value=True),patch.object(p,'prepare_landing'),patch.object(r,'next',return_value=((40,500),(0,0,900,900))):
            p.start_walk();self.assertFalse(p.walking);self.assertTrue(r.pending_start)
            fixture.settle(p);r.tick(time.monotonic());self.assertTrue(p.walking)
            self.assertTrue(p.bubble.is_compact())
            p.bubble.open_normal_from_minimal();fixture.settle(p)
            with patch.object(p,'stop_walk',wraps=p.stop_walk) as stop:
                r.tick(time.monotonic());stop.assert_called_once_with(land=True,preserve_route=True)
            self.assertFalse(p.walking);self.assertIsNotNone(r.paused_until)
            # Stationary hover must not prevent the five-second resume, but
            # the reopened card must finish collecting before travel starts.
            deadline=r.paused_until
            with patch('desktop.time.monotonic',return_value=deadline):
                r.tick(deadline)
                self.assertFalse(p.walking);self.assertTrue(r.pending_start)
                self.assertTrue(p.bubble.is_compact())
                self.assertTrue(p.bubble.size_transition.running or p.bubble.size_transition.preparing)
                fixture.settle(p);r.tick(deadline)
            self.assertTrue(p.walking);self.assertTrue(p.bubble.is_compact())
            self.assertIsNone(r.paused_until)

if __name__=='__main__':unittest.main()
