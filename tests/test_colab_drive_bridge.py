import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BRIDGE=ROOT/"tools"/"colab_drive_bridge.py"
KB=ROOT/"tools"/"auren_kb.py"

class ColabDriveBridgeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=Path(tempfile.mkdtemp())
  self.db=self.tmp/"work"/"auren.sqlite"
  self.drive=self.tmp/"drive"
  subprocess.run([sys.executable,str(KB),"init","--db",str(self.db)],check=True,capture_output=True,text=True)
 def run_bridge(self,*args,ok=True):
  p=subprocess.run([sys.executable,str(BRIDGE),*map(str,args)],capture_output=True,text=True)
  if ok: self.assertEqual(p.returncode,0,p.stderr)
  else: self.assertNotEqual(p.returncode,0)
  return p
 def test_backup_restore_round_trip(self):
  result=json.loads(self.run_bridge("backup","--db",self.db,"--drive-root",self.drive).stdout)
  self.assertEqual(result["status"],"BACKUP_READBACK_VERIFIED")
  restored=self.tmp/"restore"/"auren.sqlite"
  result2=json.loads(self.run_bridge("restore","--db",restored,"--drive-root",self.drive).stdout)
  self.assertEqual(result2["status"],"RESTORED_AND_VERIFIED")
  self.assertTrue(restored.is_file())
 def test_restore_refuses_overwrite(self):
  self.run_bridge("backup","--db",self.db,"--drive-root",self.drive)
  self.run_bridge("restore","--db",self.db,"--drive-root",self.drive,ok=False)
 def test_restore_fails_closed_on_tampered_latest_snapshot(self):
  self.run_bridge("backup","--db",self.db,"--drive-root",self.drive)
  snap=next((self.drive/"snapshots").iterdir())
  with (snap/"auren.sqlite").open("ab") as f: f.write(b"tamper")
  target=self.tmp/"restore"/"auren.sqlite"
  p=self.run_bridge("restore","--db",target,"--drive-root",self.drive,ok=False)
  self.assertFalse(target.exists())
  self.assertIn("hash mismatch",p.stderr)
 def test_no_snapshot_is_not_misreported_as_success(self):
  result=json.loads(self.run_bridge("restore","--db",self.tmp/"restore.sqlite","--drive-root",self.drive).stdout)
  self.assertEqual(result["status"],"NO_SNAPSHOT")

if __name__=="__main__": unittest.main()
