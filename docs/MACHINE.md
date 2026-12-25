# Stroje

Ověřeno 25. 12. 2026 (fáze 1). Claude Code běží na **M2** (rozhodnutí uživatele 25. 12.),
ne na MacBooku, jak počítal HANDOFF. Stroje ovládá přes SSH aliasy `spark`, `tcloud` (L40S) a `macbook`.

## M2 (Mac mini, řídicí stroj)

| Údaj | Hodnota |
|---|---|
| Čip, paměť | Apple M2, 16 GB |
| macOS | 27.2.1 |
| Xcode | 27.2 (27B52) |
| Volné místo | systémový disk jen 12 GB; externí svazek 1,4 TB (repo, budoucí UE projekt) |
| Unreal Engine | **není nainstalovaný** |
| Blender | **není nainstalovaný** |

- 16 GB a malý systémový disk na Unreal Editor nestačí pohodlně. UE i DDC instalovat na externí svazek.
- Na M2 se nespouští iOS simulátor (pravidlo uživatele).

## MacBook

- 25. 12. **nedostupný přes SSH** (timeout na kabelu i Wi-Fi). Čip, paměť, macOS, UE ani Blender neověřeny.
- TODO ověřit: spustit kontrolu znovu, až bude MacBook v síti. Podle HANDOFF je určený pro Unreal Editor, Blender a hraní.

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
- GEM-X (video → skeleton) nikde nainstalovaný není. Blender na L40S není.

## Co má uživatel doinstalovat

1. Unreal Engine 5 (Epic Launcher) na stroj, kde poběží editor. Verzi vybrat podle kompatibility s macOS 27 a Xcode 27 (TODO ověřit u Epicu).
2. Blender (aktuální LTS) na Mac s editorem.
3. Zapnout MacBook v síti, aby šla dokončit jeho kontrola.
