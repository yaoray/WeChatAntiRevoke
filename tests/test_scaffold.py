import unittest


class ScaffoldTest(unittest.TestCase):
    def test_package_imports(self):
        import wechat_probe

        self.assertTrue(wechat_probe.__doc__)
