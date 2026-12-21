"""Compatibility entry point. This release only updates the existing app."""

import runpy

if __name__ == "__main__":
    runpy.run_module("upgrade_ndr_rescue", run_name="__main__")
