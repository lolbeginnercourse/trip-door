import gzip,json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.purpose_artifact import (
    PURPOSE_JSON,PURPOSE_GZIP,gzip_bytes,purpose_bytes,
    read_purpose,save_purpose,verify_purpose,
)

class PurposeArtifactTests(unittest.TestCase):
    def test_lossless_deterministic_and_clean_checkout(self):
        raw='{"schema":"purpose-analysis-1","value":"木材・料金","empty":[],"unknown":null}\n'.encode()
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data').mkdir()
            self.assertEqual(gzip_bytes(raw),gzip_bytes(raw))
            save_purpose(raw,root)
            self.assertEqual((root/PURPOSE_JSON).read_bytes(),raw)
            self.assertEqual(gzip.decompress((root/PURPOSE_GZIP).read_bytes()),raw)
            (root/PURPOSE_JSON).unlink()
            self.assertEqual(purpose_bytes(root),raw)
            self.assertEqual(read_purpose(root),json.loads(raw))
            verify_purpose(raw,root)
            with self.assertRaises(ValueError):verify_purpose(raw+b' ',root)
            (root/PURPOSE_JSON).write_bytes(b'{}')
            self.assertEqual(purpose_bytes(root),raw)
            with self.assertRaises(ValueError):verify_purpose(raw,root)
            (root/PURPOSE_GZIP).write_bytes(b'not gzip')
            with self.assertRaises(OSError):purpose_bytes(root)

if __name__=='__main__':unittest.main()
