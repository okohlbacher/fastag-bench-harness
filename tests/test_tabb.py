import gzip
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools import tabb_pepxml as parser


class ReferenceTests(unittest.TestCase):
    def test_ties_and_running_minimum(self):
        for order in itertools.permutations([0, 0, 1]):
            rows = [dict(expect=1, decoy=x) for x in order]
            rows.extend([dict(expect=2, decoy=0), dict(expect=3, decoy=1)])
            parser.qvalues(rows)
            self.assertEqual([x['q'] for x in rows], [1/3]*4 + [2/3])

    def test_threshold(self):
        rows = [dict(expect=0, decoy=0) for _ in range(99)]
        rows += [dict(expect=1, decoy=1), dict(expect=1, decoy=0)]
        parser.qvalues(rows)
        self.assertEqual(rows[-1]['q'], .01)
        self.assertEqual(rows[-2]['q'], .01)

    def test_missing_evidence(self):
        rows = [dict(expect=0, decoy=0)]
        parser.qvalues(rows)
        self.assertEqual(rows[0]['q'], 1)
        for value in (float('nan'), float('inf'), -1):
            with self.assertRaises(ValueError):
                parser.qvalues([dict(expect=value, decoy=0)])

    def test_archive(self):
        def hit(i, protein):
            return (f'<spectrum_query start_scan="{i}" assumed_charge="2"><search_result>'
                    f'<search_hit hit_rank="1" peptide="ABC" protein="{protein}">'
                    f'<search_score name="expect" value="{i}"/></search_hit>'
                    '</search_result></spectrum_query>')
        with tempfile.TemporaryDirectory() as d:
            z, out = Path(d)/'data.zip', Path(d)/'out'
            def execute(names, protein='rev_X', scan=2):
                with zipfile.ZipFile(z, 'w') as f:
                    for n in names:
                        f.writestr(n+'.pepXML',f'<root xmlns="{parser.NS[1:-1]}">'+
                                   hit(1,'X')+hit(scan,protein)+'</root>')
                return subprocess.run([sys.executable,'-I',parser.__file__,str(z),str(out),
                                       '--procs','2','--strip=-FT'],capture_output=True)
            for args in [(['a','a-FT'],),(['a'],'DECOY_X'),(['a'],'rev_X',1),(['../a'],)]:
                self.assertNotEqual(execute(*args).returncode,0)
                self.assertFalse(out.exists())
            result=execute(['a-FT','b'])
            self.assertEqual(result.returncode,0,result.stderr)
            with gzip.open(out/'a.psms.tsv.gz','rt') as f:
                self.assertEqual(len(f.readlines()),3)
            self.assertNotEqual(execute(['b']).returncode,0)
            self.assertTrue((out/'summary.tsv').exists())
