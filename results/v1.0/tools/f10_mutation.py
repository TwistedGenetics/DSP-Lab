"""F-V1-10 mutation check: does the 'no version line' control remove the line? Old form (raw bytes) vs corrected form (LF)."""
import importlib.util, re, sys
from pathlib import Path
root = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("iso", next((root / "scripts/m2_4").glob("*isol*.py")))
I = importlib.util.module_from_spec(spec); spec.loader.exec_module(I)
text = (root / I.VERSION_FILE).read_bytes()
crlf = b"\r\n" in text
old = I.VERSION_LINE.sub(b"", text)
new = I.VERSION_LINE.sub(b"", text.replace(b"\r\n", b"\n"))
def refused(b):
    try: I.version_normalised(b); return False
    except ValueError: return True
print(f"checkout={'CRLF' if crlf else 'LF'} old_form_line_removed={not I.VERSION_LINE.search(old.replace(b'\r\n', b'\n'))} "
      f"old_form_refused={refused(old)} corrected_form_line_removed={not I.VERSION_LINE.search(new)} corrected_form_refused={refused(new)}")
