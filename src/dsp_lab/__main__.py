"""Allow ``python -m dsp_lab``."""

import sys

from dsp_lab.cli import main

if __name__ == "__main__":
    sys.exit(main())
