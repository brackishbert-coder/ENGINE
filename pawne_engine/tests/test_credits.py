import unittest
from pawne_engine.director.credits import credit_lines, append_credits, DEFAULT_CREDITS
from doodle_director.doodle_director import Director

class CreditsTest(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(credit_lines(), list(DEFAULT_CREDITS))
    def test_extra_credit_additive(self):
        self.assertEqual(credit_lines(["Guest Artist"])[-1], "Guest Artist")
        self.assertEqual(credit_lines(), [])
    def test_no_lines_no_card(self):
        d=Director('Credits Test',seed=3); d.hold(1000); append_credits(d)
        self.assertEqual(len(d.specs),1)
    def test_card_is_final_and_eleven_seconds(self):
        d=Director('Credits Test',seed=3)
        d.hold(1000)
        append_credits(d,["Guest Artist"])
        self.assertEqual(d.specs[-1][1],11000)
        self.assertEqual(d.specs[-1][0]['card'],credit_lines(["Guest Artist"]))
        self.assertEqual(sum(ms for _,ms in d.specs),12000)
    def test_card_renders(self):
        d=Director('Credits Test',seed=3)
        append_credits(d,['Guest Artist'])
        im=d.render(d.specs[-1][0],check=False)
        self.assertGreater(im.width,100)
    def test_invalid_credit(self):
        with self.assertRaises(ValueError): credit_lines(['line one\nline two'])

if __name__=='__main__':unittest.main()
