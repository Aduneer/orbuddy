"""Buddy's ears: NVIDIA's Parakeet TDT 0.6B v2 (CC BY 4.0, English only), as ONNX files, on the processor.

Runs in its own environment (Set up puts it in ~/.buddy/parakeet), because onnxruntime has no
build for the Python Buddy itself may run on. brain/hearing.py starts it and talks to it over
its stdin and stdout, so there is no port. In: a uint32, how many samples, then that many
float32 at 16 kHz mono. Out: a line of JSON, {"text": ...} or {"error": ...}; the first line is
{"ready": seconds}. It ends when its stdin closes, so with the program that started it.
"""

import argparse
import json
import os
import struct
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--threads", type=int, default=8)
args = ap.parse_args()

out = os.fdopen(os.dup(1), "w", encoding="ascii", newline="\n")
os.dup2(2, 1)                          # whatever a library prints goes to the log, not in between the answers


def say(**d):
    out.write(json.dumps(d) + "\n")
    out.flush()


t0 = time.monotonic()
import numpy as np  # noqa: E402
import onnx_asr  # noqa: E402
import onnxruntime as ort  # noqa: E402

so = ort.SessionOptions()
so.intra_op_num_threads, so.inter_op_num_threads = args.threads, 1
# Its threads otherwise keep spinning between passes, on the cores llama-server and the voice use.
so.add_session_config_entry("session.intra_op.allow_spinning", "0")
so.enable_cpu_mem_arena = False      # it never gave back what a long dictation took: 2.2 GB instead of 0.75
model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", args.dir, quantization="int8",
                            sess_options=so, providers=["CPUExecutionProvider"])
model.recognize(np.zeros(16000, np.float32), sample_rate=16000)      # the first pass is slow: not on you
say(ready=round(time.monotonic() - t0, 1))

while len(head := sys.stdin.buffer.read(4)) == 4:
    size = struct.unpack("<I", head)[0] * 4
    data = sys.stdin.buffer.read(size)
    if len(data) < size:
        break
    try:
        say(text=str(model.recognize(np.frombuffer(data, "<f4"), sample_rate=16000)).strip())
    except Exception as e:
        say(error=f"{type(e).__name__}: {e}"[:300])
