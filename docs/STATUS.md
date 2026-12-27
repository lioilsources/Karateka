# Stav

- **G0, Spark hotový (25. 12.):** Qwen-Image fp8 přes `sparkctl exec` (`tools/gen/run_spark.sh g0_stance g0_keypose`), 1328×1328, 20 kroků; **237 s výpočtu na 2 obrázky** (s frontou a načtením 376–389 s). Výsledky `generated/g0/`, arch `g0_sheet.png`.
- Arch: obě pózy čtou jako přední kop. Vady: kop doleva, postoj doprava (v M2 zrcadlit/seed), rukávy a nohavice nedodrženy. Start snímek videa `g0_stance_start.png` (832×480).
- Licence v `docs/ASSETS.md`: Qwen-Image, Wan 2.2, GEM-X kód Apache 2.0, váhy GEM-X NVIDIA Open Model License (komerčně ano); tělo SOMA, ne SMPL.
- G0 připraveno, nespuštěno: `run_l40s.sh`, úlohy `g0_video`, `g0_skeleton`, `fetch.sh`, `gem_to_npz.py`, `import_motion.py`, `g0_report.py`. Čeká na Blender na M2 a okno `qctl`; čas pokusu a volba 6/3/cesta A chybí.
- **M1 část A hotová (27. 12.):** simulace `ksim` (`Source/Karateka/Combat/Sim/`, `AI/Bot.*`), data `Data/moves/*.json` → `MoveTable.gen.h`, CLI `tools/sim/karateka_sim`. `make -C tools/sim test`: 41 testů OK, `--check-reach` 8/8, 100 zápasů `hard,hard` 47:53, 0 remíz, 0 porušení, všech 8 úderů zasáhlo, hash stejný ve dvou bězích. Část B (UE) čeká na M0.
- Rozhodnutí M1: `--balance p,q` = procenta poškození stran; `advance_mm` jsou posuny po snímcích, `range_mm` počítá dokročení včetně 1. aktivního snímku; `min_range_mm` údery 500, kopy 600; `speed_pct` v `hero.json` zatím nepoužitý; blok i `BlockStun` drží výšku bloku.
