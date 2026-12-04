# Run from the repository root: python3 -m unittest discover -s site/functions -p 'test_*.py'   (standard library only; nothing touches AWS)
import json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent
FN = ROOT / 'hello-world'
sys.path.insert(0, str(FN))
import handler
import importlib.util
spec = importlib.util.spec_from_file_location('render', ROOT / 'render.py'); render = importlib.util.module_from_spec(spec); spec.loader.exec_module(render)

class Handler(unittest.TestCase):
    def test_default(self): self.assertEqual(handler.run({}, None)['message'], 'hello world!')
    def test_name(self): self.assertEqual(handler.run({'name': 'Dinis'}, None)['message'], 'hello Dinis!')
    def test_name_capped(self): self.assertEqual(len(handler.run({'name': 'x' * 500}, None)['message']), len('hello !') + 64)
    def test_bad_event(self): self.assertEqual(handler.run('nonsense', None)['message'], 'hello world!')

class Template(unittest.TestCase):
    def setUp(self):
        self.t = render.render(FN)
        self.r = self.t['Resources']
    def test_only_three_resources(self): self.assertEqual(sorted(self.r), ['Function', 'LogGroup', 'Role'])
    def test_no_function_url(self): self.assertFalse(any(v['Type'] == 'AWS::Lambda::Url' for v in self.r.values()))
    def test_role_trust_lambda_this_account(self):
        st = self.r['Role']['Properties']['AssumeRolePolicyDocument']['Statement']
        self.assertEqual(len(st), 1); self.assertEqual(st[0]['Principal'], {'Service': 'lambda.amazonaws.com'})
        self.assertIn('aws:SourceAccount', st[0]['Condition']['StringEquals'])
    def test_role_has_boundary(self): self.assertEqual(self.r['Role']['Properties']['PermissionsBoundary'], {'Ref': 'PermissionsBoundaryArn'})
    def test_role_logs_only_own_group(self):
        pols = self.r['Role']['Properties']['Policies']; self.assertEqual(len(pols), 1)
        st = pols[0]['PolicyDocument']['Statement']; self.assertEqual(len(st), 1)
        self.assertEqual(st[0]['Action'], ['logs:CreateLogStream', 'logs:PutLogEvents'])
        self.assertNotIn('*', json.dumps(st[0]['Resource']))
    def test_every_resource_tagged(self):
        for name, res in self.r.items():
            keys = {t['Key'] for t in res['Properties']['Tags']}
            for k in ['sws:function', 'sws:cell', 'sws:version', 'sws:stage', 'sws:commit', 'sws:plan', 'sws:owner']:
                self.assertIn(k, keys, f'{name} lacks {k}')
    def test_inline_code_is_the_handler(self):
        self.assertEqual(self.r['Function']['Properties']['Code']['ZipFile'], (FN / 'handler.py').read_text())
    def test_committed_template_is_current(self):
        self.assertEqual(json.loads((FN / 'template.json').read_text()), self.t,
                         'function/template.json is stale: python3 site/functions/render.py site/functions/hello-world > site/functions/hello-world/template.json')

class Limits(unittest.TestCase):
    def test_long_function_name_refused(self):
        import json, tempfile, shutil
        d = pathlib.Path(tempfile.mkdtemp())
        spec = json.loads((FN / 'function.json').read_text()); spec['name'] = 'x' * 40
        (d / 'function.json').write_text(json.dumps(spec)); shutil.copy(FN / 'handler.py', d / 'handler.py')
        with self.assertRaises(SystemExit): render.render(d)
    def test_hello_world_role_name_fits(self):
        self.assertLessEqual(len('sws-fn-hello-world-prod-' + render.LONGEST_REGION), render.ROLE_NAME_LIMIT)

if __name__ == '__main__': unittest.main()
