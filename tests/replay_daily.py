"""Offline replay of a local shop-to-guide trace. No window, keyboard or mouse imports."""
from pathlib import Path
import sys
import cv2 as cv
import numpy as np
from time import monotonic
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from plans import Plan


def replay(folder):
    # One screenshot per step, repeated to test the stability gates.
    # Each saved image must produce its corresponding action before advancing.
    steps=[(3,(380,999)),(7,(1024,978)),(11,"ESC"),(12,"ESC"),(13,"ESC"),(15,"F1"),(16,(488,883))]
    frames=[cv.imdecode(np.frombuffer((folder/f"{n:03d}.jpg").read_bytes(),np.uint8),1) for n,_ in steps]
    actions=[]
    trace=[]
    iterations=0
    def capture():
        nonlocal iterations
        iterations+=1
        if iterations>50:
            raise AssertionError(f"Stalled after {actions}")
        return frames[min(len(actions),len(frames)-1)]
    def act(action):
        expected=steps[len(actions)][1]
        if expected!=action:
            raise AssertionError(f"Expected {expected}, got {action}")
        actions.append(action)
    plan=Plan(income=True,mission_points=True,travel=False,enter=False,rewards=False)
    start=monotonic()
    with patch("income.detector",side_effect=AssertionError("unexpected full-screen OCR")):
        outcome=run_route(capture,act,trace.append,False,clock=lambda:iterations*.75,plan=plan)
    assert len(actions)==len(steps) and outcome=="待接管", (actions,trace)
    assert any("78,158" in line for line in trace),trace
    assert any("不重复领取" in line for line in trace),trace
    print(f"Offline replay: {iterations} frames in {monotonic()-start:.2f}s",actions)
    print(*trace,sep="\n")


if __name__=="__main__":
    replay(Path(sys.argv[1]))
