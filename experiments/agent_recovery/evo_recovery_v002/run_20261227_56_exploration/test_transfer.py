import unittest
from transfer import choose,action,fixed

def commit(whole):
    return dict(prefix='x',t=1,b=0 if whole else None,whole=whole,
                pending=['forward'],policy='y',plan=action(whole,60))


class Reuse(unittest.TestCase):
    def test_untouched(self):
        self.assertEqual(choose(None,15),dict(plan='A',source='live'))
        self.assertEqual(choose(commit(''),45),dict(plan='D',source='live'))

    def test_bearing(self):
        c=commit('FFFFFF'+'L'*12)
        for angle,source in [(60,'live'),(0,'initial'),(90,'ninety'),(180,'arrival'),(30,'fresh')]:
            self.assertEqual(choose(c,angle)['source'],source)
        self.assertEqual(choose(commit('FFFFFFLL'),90)['source'],'live')

    def test_unique_source(self):
        for n in range(1,13):
            for turns in range(17):
                w='F'*n+'L'*turns
                arms={'live':60,**fixed.CONTROLS}
                for angle in range(0,181,15):
                    plan=action(w,angle)
                    expected=next((a for a,d in arms.items() if action(w,d)==plan),'fresh')
                    self.assertEqual(choose(commit(w),angle),dict(source=expected,plan=plan))

    def test_only_precommit(self):
        with self.assertRaises(AssertionError):choose(dict(commit('FF'),success=1),0)


if __name__=='__main__':unittest.main()
