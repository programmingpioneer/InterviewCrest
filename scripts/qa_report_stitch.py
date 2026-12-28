"""IC-19 report QA now uses automatic reference checks instead of obsolete manual rating controls."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("qa_automatic_report.py")),run_name="__main__")
