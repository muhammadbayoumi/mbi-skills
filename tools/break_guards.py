"""Break each guard in mbi-skills on purpose and record which test catches it."""
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGET = ROOT / "skills" / "mbi-review" / "SKILL.md"
SKILLS = ROOT / "skills"
OWN = ROOT / ".claude" / "skills"

# THIS SCRIPT REWRITES THE TREE IT STANDS IN. For a moment that tree holds a skill with
# a BOM and a `skills/` with nothing in it, and in the clone the junction serves that
# moment is live in every project and under every open session. So it runs from a
# worktree or not at all.
LIVE = pathlib.Path.home() / ".claude" / "skills"
if LIVE.exists() and LIVE.resolve() == SKILLS.resolve():
    sys.exit(f"refusing to run: {LIVE} is a junction into {SKILLS}, so breaking the "
             f"guards here breaks the live skills. Run it from a worktree.")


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
TARGET.write_bytes(original.replace(b"name: mbi-review", b"name: mbi-reviewer", 1))
cases.append(("`name:` renamed to `mbi-reviewer`", *run()))
TARGET.write_bytes(original)

# 4. the glob matches nothing
shutil.move(str(SKILLS), str(ROOT / "skills-moved"))
(ROOT / "skills").mkdir()
cases.append(("every skill moved away (empty glob)", *run()))
(ROOT / "skills").rmdir()
shutil.move(str(ROOT / "skills-moved"), str(SKILLS))

# 5. this repository's own skill moved away, the second glob gone empty
shutil.move(str(OWN), str(ROOT / ".claude" / "skills-moved"))
cases.append(("this repository's own skill moved away", *run()))
shutil.move(str(ROOT / ".claude" / "skills-moved"), str(OWN))

# 6. a path inside one machine's user profile, planted where the incident was: in a
# tool, in a file no glob over extensions would find. In a skill it would not tell the
# walk over the whole repository from a walk over the Markdown. Built from pieces, so
# that this file does not carry the thing the guard refuses.
machine_path = "C:" + "\\Users\\" + "someone" + "\\Desktop\\mbi-skills"
planted = ROOT / "tools" / "planted"
planted.write_bytes(b"ROOT = " + machine_path.encode() + b"\n")
cases.append(("a path inside one machine's user profile, in a tool", *run()))
planted.unlink()

# 7. a BOM on this repository's own skill. Nothing above touches a file under
# `.claude/skills`, so without this case the guards could stop reading that glob and
# every line printed here would still say "caught".
own_target = sorted(OWN.glob("*/SKILL.md"))[0]
own_original = own_target.read_bytes()
own_target.write_bytes(b"\xef\xbb\xbf" + own_original)
cases.append(("a UTF-8 BOM on this repository's own skill", *run()))
own_target.write_bytes(own_original)

# 8. git stops ignoring the folder Claude Code syncs claude.ai skills into (#16)
gitignore = ROOT / ".gitignore"
gitignore_original = gitignore.read_bytes()
gitignore.write_bytes(b"".join(line for line in gitignore_original.splitlines(True)
                               if line.strip() != b"skills/synced/"))
cases.append(("`skills/synced/` dropped from .gitignore", *run()))
gitignore.write_bytes(gitignore_original)

# 9-11. the Arabic page (#23): a skill's section gone, a section whose skill is gone, and
# a section missing one of its three parts. Each break trips one direction of the guard.
guide = ROOT / "skills.ar.md"
guide_original = guide.read_bytes()
guide_text = guide_original.decode("utf-8")
guide.write_bytes(re.sub(r"^## `mbi-record`.*?(?=^## `)", "", guide_text,
                         count=1, flags=re.S | re.M).encode("utf-8"))
cases.append(("the `mbi-record` section dropped from skills.ar.md", *run()))
guide.write_bytes(guide_original + "\n## `retired-skill`\n\n**ماذا تفعل:** -\n"
                  "**متى تستخدم:** -\n**كيف تعرف أنها نجحت:** -\n".encode("utf-8"))
cases.append(("a section for a skill that does not exist", *run()))
guide.write_bytes(guide_text.replace("**كيف تعرف أنها نجحت:**", "**النتيجة:**", 1)
                  .encode("utf-8"))
cases.append(("a section without its how-to-tell-it-worked part", *run()))
guide.write_bytes(guide_original)

for what, code, failed in cases:
    print(f"  break: {what}")
    print(f"    exit={code}  caught by: {', '.join(failed) or 'NOTHING — THE GUARD IS BLIND'}")

code, failed = run()
print(f"\nrestored: exit={code}, failures={failed or 'none'}")
print("bytes identical to the original:",
      TARGET.read_bytes() == original and own_target.read_bytes() == own_original
      and gitignore.read_bytes() == gitignore_original and not planted.exists()
      and guide.read_bytes() == guide_original)
