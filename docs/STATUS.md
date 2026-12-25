# Stav

- **G0, část Spark hotová (25. 12.):** Qwen-Image fp8 na Sparku přes `sparkctl exec` (úloha `tools/gen/run_spark.sh g0_stance g0_keypose`), 1328×1328, 20 kroků, 2 obrázky na pózu.
  Čas: **237 s výpočtu na dávku 2 obrázků** (≈ 2 min / obrázek), s frontou a načtením modelu 376–389 s. Výsledky `generated/g0/`, arch `g0_sheet.png`.
- Ověřeno pohledem na arch: obě klíčové pózy čtou jako přední kop (noha vodorovně v břiše, stojná noha na zemi). Vady: kop míří doleva, postoj doprava (pro M2 zrcadlit nebo dát seed);
  rukávy a nohavice prompt nedodržel (končetiny zakryté). Start snímek videa `g0_stance_start.png` (832×480) připraven.
- Licence v `docs/ASSETS.md`: Qwen-Image, Wan 2.2, GEM-X kód Apache 2.0; váhy GEM-X NVIDIA Open Model License (komerčně ano). Model těla SOMA, ne SMPL.
- Připraveno, nespuštěno: `run_l40s.sh` + úlohy `g0_video` (Wan 2.2 i2v, 2 pokusy) a `g0_skeleton` (GEM-X), `fetch.sh`, `l40s/gem_to_npz.py`, `tools/blender/import_motion.py`, `tools/check/g0_report.py`.
- Nehotovo: kroky 3–4 (video, skeleton, Blender). Čeká na Blender na M2 a okno `qctl` na L40S. Čas pokusu a rozhodnutí 6/3 pokusy/cesta A proto zatím chybí.
