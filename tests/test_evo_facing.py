from unittest import TestCase,main
from core.evo_turnback.facing import choose,empty,learn,options,sector


class FaceTests(TestCase):
    def test_orientation(self):
        travel='F'*8
        orient=travel+'R'*12
        self.assertEqual(options(orient),dict(H=orient,V=travel))
        self.assertEqual(sector('FFFFF'),None)
        self.assertEqual(sector(travel),'away')
        self.assertEqual(sector(travel+'L'*6),'away')
        self.assertEqual(sector(orient),'toward')
        self.assertEqual(sector('R'*9+orient),'toward')

    def test_revision(self):
        travel='F'*8
        rewind=travel+'L'*12
        b=empty()
        self.assertEqual(choose(b,rewind),'H')
        for _ in range(2):
            self.assertEqual(learn(b,travel,'S'),'unknown')
            self.assertEqual(learn(b,rewind,'FFFFS'),'revisit')
            self.assertEqual(learn(b,travel,'F'*32+'L'*12+'F'*38),'away')
        self.assertEqual(b,dict(toward=[2,2],away=[2,0]))
        self.assertEqual(choose(b,rewind),'V')
        self.assertEqual(choose(b,travel+'L'*3),'H')
        for _ in range(2):
            learn(b,travel,'L'*12+'FFFF')
            learn(b,rewind,'L'*12+'F'*20)
        self.assertEqual(choose(b,rewind),'H')


if __name__=='__main__':main()
