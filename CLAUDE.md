# Karateka

Vlastní 3D karate bojovka v Unreal Engine. Postup výroby převzatý z cizího projektu (viz `docs/lessons.md`),
postavy, aréna i assety vlastní. Vstupní dokument a stav kroků: `HANDOFF.md`, podrobný stav `docs/STATUS.md`.

## Cíl a rozsah (rozhodnutí uživatele)
- 1 vlastní postava proti své kopii, 1 aréna, 8 úderů. Druhá postava až v M5.
- Generování jen lokálně a zdarma (Spark, L40S). Žádné placené API ani pronajaté GPU, ani jako záloha.
- Šetřit tokeny; má to přednost před rozsahem (pravidla: `docs/vyroba-uderu.md`).
- Generovaná grafika: Qwen-Image. FLUX.1-dev jen na interní srovnání, kvůli licenci ne do hry.
- Jazyk: kód a identifikátory anglicky, dokumenty a PR česky, commity anglicky.

## Stroje
M2 = Claude Code, git, SSH, Blender bez okna. MacBook = Unreal Editor (UE 5.9), hraní a kontrola.
Spark (`spark`) = klíčové pózy, 3D, zvuk. L40S (`tcloud`) = video a skeleton. Detail: `docs/MACHINE.md`.
- **Spark je sdílený:** GPU jen přes frontu `sparkctl` (`lease` / `exec` / `window`). Nikdy ručně nestartovat kontejnery ani modely.
- **L40S je sdílený sandbox:** GPU okna jen přes `qctl`, o okno se žádá L40S session. Výstupy do `/cold/karateka/`.
- Spark je ARM64: co na něm neběží, patří na L40S; neportovat. Adresy, uživatelé ani klíče do repa nepatří.

## Build a test
Unreal jen přes `tools/ue/ue.sh`, spouštět přímo na MacBooku (další příkazy a pasti: `docs/prikazy.md`):
```bash
tools/ue/ue.sh build                 # KaratekaEditor, chybí-li L_Arena, vytvoří ji (make_map.py)
tools/ue/ue.sh shot m0 [--frame N]   # snímek Saved/Shots/m0_N.png, pak konec
python3 tools/check/shot_stats.py Saved/Shots/m0_*.png   # SHOT OK 1280x720 blue=1 red=1
tools/ue/ue.sh botmatch 100          # 100 zápasů bez vykreslení; Saved/botmatch.json == karateka_sim
make -C tools/sim test               # simulace a testy bez UE (sdílí AI/Runner.* s hrou)
tools/check/move_check.sh front_kick # klouby, dosah, hranice klipu
```
- Strom enginu je sdílený s jinými projekty: `ue.sh` čeká na cizí UBT/UAT/editor; cizí procesy nikdy nezabíjet.
- `UE_ROOT`, `BLENDER` a další místní cesty jen v `tools/local.conf` (do repa nepatří).

## Mapa
```
Karateka.uproject
Source/Karateka/        C++: Combat/ (stavový automat, hitboxy, Sim/), AI/ (bot), Dev/ (HUD, snímky)
Content/Karateka/       Characters/<Name>/, Animations/<Name>/<Move>/, Arenas/, Audio/, UI/
Data/moves/<move>.json  data úderů: snímky startup/active/recovery, poškození, dosah, hitbox
Data/{rig,fighters,scripts}/  rig a kostra, bojovníci, skripty zápasů
tools/{gen,check,blender,ue,sim,data}/  generátory, měření, Blender, UE, simulace
generated/              výsledky generátorů (mimo git, stahovat přes rsync)
docs/                   MACHINE, lessons, IMPLEMENTATION, ASSETS, STATUS
```
Pojmenování: assety `<Typ>_<Postava>_<Pohyb>` (např. `AS_Hero_FrontKick`), úder v datech `snake_case` (`front_kick`).

## Invarianty
- Úder se vyrábí: klíčová póza (Spark) → video a skeleton (L40S, 6 pokusů) → Blender → kontrola snímky; záloha mocap. Postup: `docs/vyroba-uderu.md`.
- Zdroj a licenci každého modelu, rigu a animace zapsat do `docs/ASSETS.md`; před stažením vah ověřit licenci (i pro EU).
- Měřitelná kritéria (zásah, klouby v mezích, siluety, bot proti botovi 100 zápasů) ověřuje skript; model posuzuje jen vzhled.
- Klipy úderů se commitují až po schválení vzhledu uživatelem.

## Kam dál
`HANDOFF.md` (stav kroků, další krok), `docs/STATUS.md`, `docs/IMPLEMENTATION.md` (plán M0–M5), `docs/prikazy.md`, `docs/vyroba-uderu.md`.
