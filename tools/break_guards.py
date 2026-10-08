"""Break each guard in mbi-skills on purpose and record which test catches it."""
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(r"C:\Users\sapac\Desktop\Claude\mbi-skills")
TARGET = ROOT / "skills" / "review" / "SKILL.md"
SKILLS = ROOT / "skills"


def run():
    r = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q", "-p", "no:warnings",
                        "--tb=no"], cwd=ROOT, capture_output=True, text=True)
    failed = [l.split("::")[-1].split(" ")[0] for l in r.stdout.splitlines()
              if l.startswith("FAILED")]
    return r.returncode, failed


original = TARGET.read_bytes()

cases = []

# 1. a BOM before the front matter
TARGET.write_bytes(b"\xef\xbb\xbf" + original)
cases.append(("a UTF-8 BOM before `---`", *run()))
TARGET.write_bytes(original)

# 2. a file:line citation
TARGET.write_bytes(original.replace(b"# Review", b"# Review\n\nSee scrapex/settings.py:84.", 1))
cases.append(("a `file:line` citation", *run()))
TARGET.write_bytes(original)

# 3. a name that does not match the directory
TARGET.write_bytes(original.replace(b"name: review", b"name: reviewer", 1))
cases.append(("`name:` renamed to `reviewer`", *run()))
TARGET.write_bytes(original)

# 4. the glob matches nothing
shutil.move(str(SKILLS), str(ROOT / "skills-moved"))
(ROOT / "skills").mkdir()
cases.append(("every skill moved away (empty glob)", *run()))
(ROOT / "skills").rmdir()
shutil.move(str(ROOT / "skills-moved"), str(SKILLS))

for what, code, failed in cases:
    print(f"  break: {what}")
    print(f"    exit={code}  caught by: {', '.join(failed) or 'NOTHING — THE GUARD IS BLIND'}")

code, failed = run()
print(f"\nrestored: exit={code}, failures={failed or 'none'}")
print("bytes identical to the original:", TARGET.read_bytes() == original)
