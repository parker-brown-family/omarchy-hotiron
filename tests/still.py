"""Imported by every test here before Hotiron is: nothing a test does may reach the person's desktop.
On 2026-12-22 a test that sent notes opened a real agent in Terminal Delight, for the second time. A test that
wants a Terminal Delight names a stand-in of its own."""
import os

os.environ["HOTIRON_DELIGHT"] = "/nowhere/terminal-delight-in-tests"
os.environ["XDG_CONFIG_HOME"] = "/nowhere/settings-in-tests"  # and nobody's own settings decide what a test sees
# And nobody's own stack is written to. A test names a folder of its own; one that forgets fails here, instead of putting
# its pages on the person's list (28 December: four of them, from a review's script).
os.environ["XDG_STATE_HOME"] = "/nowhere/state-in-tests"
os.environ.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
