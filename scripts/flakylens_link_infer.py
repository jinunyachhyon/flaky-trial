#!/usr/bin/env python3
"""Run the shipped FlakyLens models on our linking input (Colab, inside the unpacked image).

Usage (Colab):
  !cd /app/src && PATH=/opt/conda/envs/flakylens/bin:$PATH python /content/flakylens_link_infer.py /content/flakylens-linking-input.csv /content/flakylens-linking-preds.csv

Mirrors Testing_per_project.py inference: codebert_model_define(), BERT_Arch(auto_model, 6),
batch_encode_plus(max_length=512, pad_to_max_length=True, truncation=True), one test per batch, eval mode.
Primary model = project group 4: marine-api is in group 4's TEST set (unseen in training);
commons-jxpath is not in the FlakyLens dataset at all, so it is unseen by every model.
"""
import importlib
import os
import sys

import pandas as pd
import torch

sys.path.insert(0, "/app/src")
os.chdir("/app/src")

define = None
for mod in ["utils", "codebert_model", "Testing_per_project", "Bert_train_per_project"]:
    try:
        m = importlib.import_module(mod)
    except Exception as e:  # noqa: BLE001 - report and keep looking
        print(f"import {mod} failed: {e}")
        continue
    if hasattr(m, "codebert_model_define"):
        define = m.codebert_model_define
        print(f"using codebert_model_define from {mod}")
        break
if define is None:
    sys.exit("codebert_model_define not found; check the module names in /app/src")

from codebert_model import BERT_Arch  # noqa: E402

LABELS = ["async wait", "concurrency", "time", "unordered collections", "test order dependency", "non-flaky"]
inp, outp = sys.argv[1], sys.argv[2]
df = pd.read_csv(inp)
dev = "cuda" if torch.cuda.is_available() else "cpu"
model_name, tokenizer, auto_model = define()
print("base model:", model_name, "device:", dev)

for g in [1, 2, 3, 4]:
    model = BERT_Arch(auto_model, 6)
    state = torch.load(f"/app/models/per_project_model_weights_on__dataset_project_group_{g}.pt", map_location=dev)
    model.load_state_dict(state)
    model.to(dev).eval()
    preds, pnf = [], []
    with torch.no_grad():
        for code in df["full_code"].astype(str):
            t = tokenizer.batch_encode_plus([code], max_length=512, pad_to_max_length=True, truncation=True)
            ids = torch.tensor(t["input_ids"]).to(dev).long()
            mask = torch.tensor(t["attention_mask"]).to(dev).long()
            prob = model(ids, mask).exp().cpu().numpy()[0]
            preds.append(LABELS[int(prob.argmax())])
            pnf.append(round(float(prob[5]), 4))
    df[f"pred_g{g}"] = preds
    df[f"p_nonflaky_g{g}"] = pnf
    print(f"group {g} done")

df.drop(columns=["full_code"]).to_csv(outp, index=False)
print(f"\nwrote {outp}\n\n=== Primary model (group 4): predicted label counts ===")
print(df.groupby(["project", "tool_label", "variant"])["pred_g4"].value_counts().unstack(fill_value=0).to_string())
piv = df.pivot_table(index=["project", "test_name"], columns="variant", values="pred_g4", aggfunc="first")
flips = (piv["indented"] != piv["dedented"]).sum()
print(f"\nTests whose group-4 prediction changes with indentation only: {flips} / {len(piv)}")
for g in [1, 2, 3, 4]:
    p = df.pivot_table(index=["project", "test_name"], columns="variant", values=f"pred_g{g}", aggfunc="first")
    print(f"  group {g}: {(p['indented'] != p['dedented']).sum()} / {len(p)} flip")
