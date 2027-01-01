# Příkazy a prostředí (přesunuto z CLAUDE.md)

Ověřeno v M0 na MacBooku. Unreal jen přes `tools/ue/ue.sh`, spouštět přímo na MacBooku.

```bash
tools/ue/ue.sh build                 # KaratekaEditor (Build.sh), chybí-li L_Arena, vytvoří ji (make_map.py)
tools/ue/ue.sh shot m0 [--frame N]   # hra bez okna (-AgentMode), snímek Saved/Shots/m0_N.png, pak konec
python3 tools/check/shot_stats.py Saved/Shots/m0_*.png   # SHOT OK 1280x720 blue=1 red=1
tools/ue/ue.sh botmatch 100         # 100 zápasů hard,hard bez vykreslení; Saved/botmatch.json == karateka_sim
tools/ue/ue.sh run --bots normal,normal --shots 120,300,600   # hra s boty, snímky Saved/Shots/run_N.png
tools/ue/ue.sh run --bots normal,hard --shots auto   # celý zápas s obrazovkami, arch generated/review/m4/match.png, MATCH OK
tools/ue/ue.sh arena                # generated/work/dojo -> Content/Karateka/Arenas/Dojo (make_arena.py)
tools/ue/ue.sh import <úder...>     # jen vybrané klipy, bez meshe
tools/ue/ue.sh bg <příkaz> ; tools/ue/ue.sh wait <příkaz>   # dlouhé běhy přes nohup, log run/bg-<příkaz>.log
make -C tools/sim test               # simulace a testy bez UE (sdílí AI/Runner.* s hrou)
tools/check/move_check.sh front_kick # klouby, dosah, hranice klipu (+ arch ze hry); postup úderu v docs/STATUS.md
```

- Strom enginu je sdílený s jinými projekty: `ue.sh` čeká, dokud běží cizí UBT/UAT/editor; cizí procesy nikdy nezabíjet.
  Logy UE v `run/ue-<příkaz>.log`; `ue.sh` vypíše jen chyby a posledních 20 řádků.
- `UE_ROOT`, `BLENDER` a další místní cesty jen v `tools/local.conf` (do repa nepatří).

## Stroje

| Stroj | Role |
|---|---|
| M2 | Claude Code, git, řízení strojů přes SSH, Blender bez okna (rig, úprava animací) |
| MacBook | Unreal Editor (UE 5.9), Blender, hraní a kontrola; M1 Pro, 32 GB |
| Spark (`spark`) | klíčové pózy (Qwen-Image), 3D (Trellis2), modely nad 48 GB, zvuk |
| L40S (`tcloud`) | video (Wan 2.2) a převod videa na skeleton |

- **Spark je sdílený:** GPU jen přes frontu `sparkctl` (`lease` / `exec` / `window`, heartbeat, `done` / `fail`).
  Nikdy ručně nestartovat kontejnery ani modely.
- **L40S je sdílený sandbox:** GPU okna jen přes jeho dispečer `qctl`, o okno se žádá L40S session. Výstupy do `/cold/karateka/`.
- Spark je ARM64: co na něm neběží, patří na L40S; neportovat. Adresy, uživatelé ani klíče do repa nepatří (veřejné repo).

Detail a stav strojů: `docs/MACHINE.md`.
