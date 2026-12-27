# Stroje

Ověřeno 25. 12. 2026 (fáze 1), MacBook 27. 12. (M0). Řídí M2 přes SSH aliasy `spark`, `tcloud` (L40S) a `macbook`;
Unreal kroky dělá session přímo na MacBooku. Uživatel nemusí nic doinstalovat (stav 27. 12.).

## M2 (Mac mini, řídicí stroj)

| Údaj | Hodnota |
|---|---|
| Čip, paměť | Apple M2, 16 GB |
| macOS, Xcode | 27.2.1, Xcode 27.2 (27B52) |
| Volné místo | systémový disk jen 12 GB; externí svazek 1,4 TB (repo, budoucí UE projekt) |
| Unreal Engine, Blender | Unreal **není** (běží na MacBooku); Blender 5.3.1, bez okna (`BLENDER` v `tools/local.conf`) |

- Na M2 se nespouští iOS simulátor (pravidlo uživatele).

## MacBook (`UE_HOST`, ověřeno 27. 12. v M0)

| Údaj | Hodnota |
|---|---|
| Čip, paměť | Apple M1 Pro, 32 GB |
| macOS, Xcode | 27.2.1, Xcode 27.3 (27C47) |
| Volné místo | systémový disk 57 GB; svazek s enginem 239 GB |
| Unreal Engine | **5.9.0** (CL 61469031), Launcher build na externím svazku, cesta `UE_ROOT` v `tools/local.conf` |
| Blender | 5.3.1 |

- Projekt leží na vnitřním disku. Hra spuštěná z externího USB svazku visí (zkušenost jiného projektu na stejném stroji).
- UE 5.9 s Xcode 27.3 na macOS 27 build i hru zvládá (M0). Strom enginu sdílí víc projektů: `ue.sh` čeká, dokud běží cizí proces enginu.
  Snímky bez okna: hra s `-AgentMode` renderuje na Metalu mimo obrazovku.

## DGX Spark (`spark`)

| Údaj | Hodnota |
|---|---|
| OS, architektura | Ubuntu 24.04.4, **aarch64**, 20 jader |
| Paměť | 121 GB sdílené CPU/GPU |
| GPU | NVIDIA GB10, ovladač 595.84 |
| Volné místo | 1,3 TB |
| Docker | 29.2.1, runtime `nvidia` |

- Sdílí ho víc projektů. **GPU jen přes frontu `sparkctl`** (lease / exec / window), nikdy ruční start kontejnerů.
- ComfyUI s modely: Qwen-Image (fp8), Wan 2.2 (t2v, i2v, ti2v 5B, animate, fun control/vace/camera, vše 14B fp8), FLUX (jen interní srovnání).
- 3D: Trellis2 v ComfyUI funguje. Hunyuan3D na aarch64 nejde.
- Blender na Sparku není.

## L40S (`tcloud`)

| Údaj | Hodnota |
|---|---|
| OS, architektura | Ubuntu 24.04, **x86_64**, 8 vCPU |
| Paměť | 23 GB RAM, GPU 46 GB VRAM |
| GPU | NVIDIA L40S, ovladač 595.112.07 |
| Volné místo | `/` 178 GB, `/srv` 113 GB (cache), `/cold` 158 GB (výstupy) |
| Docker | 29.9.2, runtime `nvidia` |

- Sdílený sandbox jiného projektu. GPU okna jen přes jeho dispečer `qctl` (žádá se L40S session), výstupy do `/cold/karateka/`.
- Přístup jen přes VPN.
- ComfyUI s modely: Wan 2.2 t2v a i2v 14B fp8, Qwen-Image a Qwen-Image-Edit 2509 (fp8), FLUX.
- GEM-X je od G0 ve vlastním adresáři `karateka` na `/srv` (viz `L40S_SRV`). Blender na L40S není.
