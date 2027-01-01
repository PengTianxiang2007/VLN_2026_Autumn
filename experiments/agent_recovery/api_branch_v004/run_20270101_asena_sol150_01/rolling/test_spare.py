"""CPU-only. Never launch a child, query hardware or acquire a real GPU lock."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import spare


def card(index,**kw):
    return dict(dict(uuid=f'GPU-{index}',used=20,free=47000,busy=0,pids={},process_list=True),**kw)


def process(pid):
    p = Mock(pid=pid)
    p.poll.return_value = None
    return p


class Admission(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory()))
        self.services = root/'services'
        stack.enter_context(patch.object(spare,'SERVICES',self.services))
        self.scan = stack.enter_context(patch.object(spare,'devices'))
        self.scan.return_value = {i:card(i) for i in range(8)}
        self.spawn = stack.enter_context(patch.object(spare,'spawn',side_effect=[process(i+50) for i in range(12)]))
        self.ram = stack.enter_context(patch.object(spare,'enough_ram',return_value=True))
        self.s = stack.enter_context(spare.Spares(root))

    def test_reject_busy_hidden_occupied_unstable_and_insufficient(self):
        for changes in [dict(used=1360),dict(busy=6),dict(busy=None),dict(pids={42:100}),
                        dict(process_list=False),dict(free=17999),dict(uuid='another')]:
            with self.subTest(case=changes):
                self.assertIsNone(spare.choose({4:card(4)},{4:card(4,**changes)},set(),['nav','mdw']))
        self.assertIsNone(spare.choose({4:card(4)},{4:card(4)},{4},['nav']))
        self.ram.return_value = False
        self.s.tick(set())
        self.s.tick(set())
        self.spawn.assert_not_called()

    def test_one_nav_then_reader_and_avoid_duplicate_loading(self):
        excluded = {1,2,3,5,6,7}
        self.s.tick(excluded)
        self.spawn.assert_not_called()
        self.s.tick(excluded)
        self.assertEqual(self.spawn.call_args.args[2:4],('nav',0))
        self.s.tick(excluded)
        self.assertEqual(self.spawn.call_args.args[2:4],('mdw',4))
        self.s.tick(excluded)
        self.assertEqual(self.spawn.call_count,2)
        procs = list(self.s._processes.values())
        self.s.close()
        for p in procs:
            p.terminate.assert_called_once()
        self.assertFalse(self.s.pending)

    def test_ready_consumes_request_and_endpoint_loss_is_fatal(self):
        self.s.tick(set(),True,False)
        self.s.tick(set(),True,False)
        tag, = self.s.pending
        d = self.s.pending[tag]
        folder = self.services/tag
        folder.mkdir(parents=True)
        spare.save(folder/'ready.json',dict(d,tag=tag,nav_pid=d['pid']))
        self.scan.return_value[0] = card(0,pids={d['pid']:27000})
        with patch.object(spare.broker,'connect') as connect, patch.object(Path,'is_socket',return_value=True):
            navs,readers = self.s.tick(set(),True,False)
            self.assertEqual(list(navs),[tag])
            self.assertFalse(readers)
            self.assertEqual(self.spawn.call_count,1)
            connect.assert_called_once()
            self.scan.return_value[0] = card(0)
            with self.assertRaisesRegex(RuntimeError,'residency lost'):
                self.s.tick(set(),False,False)

    def test_retry_only_admission_races(self):
        self.s.tick(set(),True,False)
        self.s.tick(set(),True,False)
        tag, = self.s.pending
        self.s._processes[tag].poll.return_value = 75
        self.s.tick(set(),True,False)
        self.assertFalse(self.s.pending)
        self.s.tick(set(),True,False)
        tag, = self.s.pending
        self.s._processes[tag].poll.return_value = 1
        with self.assertRaisesRegex(RuntimeError,'exited 1'):
            self.s.tick(set())

    def test_mdw_checks_again_with_exclusive_reservation_held(self):
        events = []
        @contextmanager
        def reserve(*args):
            events.append(('lock',args))
            try:
                yield
            finally:
                events.append('unlock')
        self.scan.return_value = {0:card(0,used=1024)}
        with patch.object(spare.reservation,'reserve',reserve):
            with self.assertRaises(BlockingIOError):
                with spare.checked_reservation('mdw',0,'GPU-0'):
                    with spare.reservation.reserve(0,36500):
                        self.fail('must not load on a changed card')
            self.assertIs(spare.reservation.reserve,reserve)
        self.assertEqual(events,[('lock',(0,36500)),'unlock'])


if __name__=='__main__':
    unittest.main()
