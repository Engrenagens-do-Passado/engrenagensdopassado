"""Validate the development ELF and PS-X EXE with the SDK layout checks and an explicit 8 MiB ceiling."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("ps1_layout", "scripts/check-retail-memory.py")
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)
layout.RAM_TOP = 0x80800000
report = layout.validate_files(Path("out/helengine_ps1.elf"), Path("out/helengine_ps1.ps-exe"))
report["profile"] = "development-8MiB"
print(json.dumps(report, sort_keys=True))
