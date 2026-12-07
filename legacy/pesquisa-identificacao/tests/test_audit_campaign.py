import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from audit_campaign import tetra_properties,check_claims


class CampaignAuditTests(unittest.TestCase):
    def test_tetrahedron_mass_and_parallel_axis(self):
        zero=[0,0,0];a=[1,0,0];b=[0,1,0];c=[0,0,1]
        triangles=np.array([[a,b,c],[zero,b,a],[zero,c,b],[zero,a,c]],dtype=float)
        volume,center,origin,inertia=tetra_properties(triangles)
        self.assertAlmostEqual(volume,1/6)
        np.testing.assert_allclose(center,[.25,.25,.25])
        self.assertAlmostEqual(origin[2,2],1/30)
        self.assertAlmostEqual(inertia[2,2],1/80)
        moved=tetra_properties(triangles+[2,-3,4])
        np.testing.assert_allclose(moved[3],inertia,atol=1e-12)
        np.testing.assert_allclose(moved[2],moved[3]+volume*(np.dot(moved[1],moved[1])*np.eye(3)-np.outer(moved[1],moved[1])),atol=1e-12)

    def test_explicit_csv_reference_is_not_assumed_to_be_sidecar(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'dados').mkdir();(root/'docs').mkdir()
            data=root/'dados/actual.csv';data.write_text('a\n1\n')
            metadata={'arquivo_csv':'dados/actual.csv','sha256_csv':hashlib.sha256(data.read_bytes()).hexdigest()}
            (root/'docs/proveniencia.json').write_text(json.dumps(metadata))
            checks=check_claims(root)
            self.assertEqual(len(checks),1)
            self.assertEqual(checks[0]['status'],'igual')
