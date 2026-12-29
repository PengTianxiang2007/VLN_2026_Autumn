import unittest
from core.evo_turnback.language import empty, choose, update, select, readout


class TestSuffix(unittest.TestCase):
    def test_raw(self):
        raw="At a door... MOVE!  Then wait. "
        self.assertEqual(readout(raw,"recovering: move then"),dict(
            word=3,words=6,group="large",suffix="MOVE!  Then wait. "))
        self.assertEqual(readout(raw,"a door")['group'],"small")
        for source, reply in [(raw,"At a"),(raw,""),(raw,"[STOP]"),(raw,"new door"),
                              ("go then go faster","go")]:
            x=readout(source,reply)
            self.assertIsNone(x['group'])
            self.assertEqual(x['suffix'],source)
            self.assertEqual(select(empty(),None,'first',1),'full')

    def test_feedback(self):
        bank=empty()
        self.assertEqual(choose(bank,'small'),'full')
        self.assertEqual(select(bank,'large','first',0),'full')
        self.assertEqual(select(bank,'large','first',1),'cut')
        a=update(bank,[('small','full',0)]*2+[('small','cut',1)]+[(None,'full',1)]*15)
        self.assertEqual(bank,empty())
        self.assertEqual(choose(a,'small'),'full')
        b=update(a,[('small','cut',1)])
        self.assertEqual(select(b,'small','second',0),'cut')
        self.assertEqual(select(b,'small','second',2),'full')
        self.assertEqual(select(b,'large','second',2),'cut')
        self.assertEqual(select(b,'large'),'full')
        self.assertEqual(choose(b,'pooled'),'cut')
        c=update(b,[('small','full',1),('small','cut',0)]*2)
        self.assertEqual(select(c,'small'),'full')
        with self.assertRaises(AssertionError):update(b,[(None,'cut',0)])


if __name__=='__main__':unittest.main()
