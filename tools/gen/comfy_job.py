#!/usr/bin/env python3
"""Submit a ComfyUI API-format workflow, wait for it, save outputs and timing.json.

Usage: comfy_job.py <job.json> --url http://host:8188 --out generated/<group> [--input-dir DIR]

Job file:
  {"name": "...", "group": "g0", "params": {"seed": 1, ...},
   "upload": {"<placeholder>": "relative/path.png"},   # optional, uploaded to ComfyUI input/
   "workflow": {<API format>}}
String values "{param}" in the workflow are replaced by params (whole-string match keeps type).
Prints exactly one line at the end: OK/FAIL <name> files=N seconds=S.
"""
import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid

MESH_EXT = (".glb", ".gltf", ".obj", ".ply", ".stl")


def http(url, data=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def substitute(node, params):
    if isinstance(node, dict):
        return {k: substitute(v, params) for k, v in node.items()}
    if isinstance(node, list):
        return [substitute(v, params) for v in node]
    if isinstance(node, str) and node.startswith("{") and node.endswith("}") and node[1:-1] in params:
        return params[node[1:-1]]
    if isinstance(node, str):
        for k, v in params.items():
            node = node.replace("{" + k + "}", str(v))
    return node


def upload(url, path):
    boundary = uuid.uuid4().hex
    name = os.path.basename(path)
    ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        payload = f.read()
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n").encode() + payload + \
        f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{boundary}--\r\n".encode()
    res = json.loads(http(url + "/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}))
    return res["name"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--take", type=int, default=0, help="internal: take index (seed + take)")
    ap.add_argument("job")
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--input-dir", default=".")
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args()

    job = json.load(open(a.job))
    params = dict(job.get("params", {}))
    takes = int(params.get("takes", 1))
    if takes > 1 and "--take" not in sys.argv:
        rc = 0
        for i in range(takes):
            rc |= os.spawnv(os.P_WAIT, sys.executable, [sys.executable] + sys.argv + ["--take", str(i)])
        sys.exit(1 if rc else 0)
    name = job["name"] + (f"_t{a.take}" if takes > 1 else "")
    if "seed" in params:
        params["seed"] = int(params["seed"]) + a.take
    params["name"] = name
    url = a.url.rstrip("/")
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    try:
        for key, rel in job.get("upload", {}).items():
            params[key] = upload(url, os.path.join(a.input_dir, rel))
        wf = substitute(job["workflow"], params)
        client = uuid.uuid4().hex
        res = json.loads(http(url + "/prompt", json.dumps({"prompt": wf, "client_id": client}).encode(),
                              {"Content-Type": "application/json"}))
        pid = res["prompt_id"]
        hist = None
        while time.time() - t0 < a.timeout:
            h = json.loads(http(f"{url}/history/{pid}"))
            if pid in h and h[pid].get("status", {}).get("completed") is not None:
                if h[pid]["status"].get("status_str") in ("success", "error") or h[pid].get("outputs"):
                    hist = h[pid]
                    break
            time.sleep(3)
        if hist is None:
            raise RuntimeError("timeout")
        if hist["status"].get("status_str") == "error":
            msgs = [m for m in hist["status"].get("messages", []) if m[0] == "execution_error"]
            raise RuntimeError(json.dumps(msgs)[:400])
        files = []
        entries = []
        for node_out in hist.get("outputs", {}).values():
            for kind, lst in node_out.items():  # images, gifs, videos, 3d meshes ... any {filename, type} entry
                for f in lst if isinstance(lst, list) else []:
                    if isinstance(f, dict) and f.get("filename") and f.get("type", "output") == "output":
                        entries.append(f)
                    elif isinstance(f, str) and os.path.splitext(f)[1].lower() in MESH_EXT:
                        rel = f.replace("\\", "/").split("/output/")[-1]  # absolute path -> relative to output/
                        sub, fn = os.path.split(rel)
                        entries.append({"filename": fn, "subfolder": sub, "type": "output"})
        for f in entries:
            q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": "output"})
            dst = os.path.join(a.out, f"{name}_{len(files):02d}{os.path.splitext(f['filename'])[1]}")
            with open(dst, "wb") as fh:
                fh.write(http(f"{url}/view?{q}", timeout=600))
            files.append(os.path.basename(dst))
        ts = {m[0]: m[1].get("timestamp") for m in hist["status"].get("messages", []) if isinstance(m[1], dict)}
        gpu_s = None
        if ts.get("execution_start") and ts.get("execution_success"):
            gpu_s = round((ts["execution_success"] - ts["execution_start"]) / 1000.0, 1)
        wall = round(time.time() - t0, 1)
        timing_path = os.path.join(a.out, "timing.json")
        timing = json.load(open(timing_path)) if os.path.exists(timing_path) else {}
        timing[name] = {"wall_s": wall, "exec_s": gpu_s, "files": files, "params": params,
                        "finished": time.strftime("%Y-%m-%dT%H:%M:%S")}
        json.dump(timing, open(timing_path, "w"), indent=1)
        print(f"OK {name} files={len(files)} seconds={wall} exec_s={gpu_s}")
    except Exception as e:  # one line, caller decides
        print(f"FAIL {name} seconds={round(time.time() - t0, 1)} error={e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
