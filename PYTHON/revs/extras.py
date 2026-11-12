"""
Changes made after release 1.00 that alter how the game behaves.

Each is a switch, off by default, so tools/verify.py and tools/native_check.py
still prove the exact 1.00 behaviour; main.py turns them on for play.
"""

# RETURN does what SPACE does at the "press SPACE" prompts and in the menus
# (WaitForSpaceReturn, GetMenuOption). Where a prompt gives RETURN its own
# meaning (bit 7 of A in WaitForSpaceReturn) it keeps it, and typed input
# still ends with RETURN.
RETURN_AS_SPACE = False
