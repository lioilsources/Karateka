# Karateka

Vlastní 3D karate bojovka v Unreal Engine. Postup výroby převzatý z cizího projektu (viz `docs/lessons.md`),
postavy, aréna i assety vlastní. Vstupní dokument a stav kroků: `HANDOFF.md`.

## Cíl a rozsah (rozhodnutí uživatele)

- 1 vlastní postava proti své kopii, 1 aréna, 8 úderů. Druhá postava až v M5.
- Generování jen lokálně a zdarma (Spark, L40S). Žádné placené API ani pronajaté GPU, ani jako záloha.
- Šetřit tokeny; má to přednost před rozsahem.
- Generovaná grafika (obrázky, textury): Qwen-Image. FLUX.1-dev jen na interní srovnání, kvůli licenci ne do hry.
- Jazyk: kód a identifikátory anglicky, dokumenty a PR česky, commity anglicky.

## Prostředí

Detail a stav strojů: `docs/MACHINE.md`.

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

Příkazy (ověřeno v M0 na MacBooku; Unreal jen přes `tools/ue/ue.sh`, spouštět přímo na MacBooku):

```bash
tools/ue/ue.sh build                 # KaratekaEditor (Build.sh), chybí-li L_Arena, vytvoří ji (make_map.py)
tools/ue/ue.sh shot m0 [--frame N]   # hra bez okna (-AgentMode), snímek Saved/Shots/m0_N.png, pak konec
python3 tools/check/shot_stats.py Saved/Shots/m0_*.png   # SHOT OK 1280x720 blue=1 red=1
tools/ue/ue.sh botmatch 100         # 100 zápasů hard,hard bez vykreslení; Saved/botmatch.json == karateka_sim
tools/ue/ue.sh run --bots normal,normal --shots 120,300,600   # hra s boty, snímky Saved/Shots/run_N.png
tools/ue/ue.sh bg <příkaz> ; tools/ue/ue.sh wait <příkaz>   # dlouhé běhy přes nohup, log run/bg-<příkaz>.log
make -C tools/sim test               # simulace a testy bez UE (sdílí AI/Runner.* s hrou)
tools/check/move_check.sh front_kick # klouby, dosah, hranice klipu (+ arch ze hry); postup úderu v docs/STATUS.md
```

- Strom enginu je sdílený s jinými projekty: `ue.sh` čeká, dokud běží cizí UBT/UAT/editor; cizí procesy nikdy nezabíjet.
  Logy UE v `run/ue-<příkaz>.log`; `ue.sh` vypíše jen chyby a posledních 20 řádků.
- `UE_ROOT`, `BLENDER` a další místní cesty jen v `tools/local.conf` (do repa nepatří).

## Struktura projektu

```
Karateka.uproject
Source/Karateka/        C++: Combat/ (stavový automat, hitboxy), AI/ (bot), Camera/, UI/
Content/Karateka/       Characters/<Name>/, Animations/<Name>/<Move>/, Arenas/<Name>/, Audio/, UI/
Data/moves/<move>.json  data úderů: snímky startup/active/recovery, poškození, dosah, hitbox
tools/gen/              dávkové úlohy pro generátory (Spark, L40S) a jejich spouštěče
tools/check/            skripty měření: klouby, dosah, siluety, bot proti botovi
generated/              výsledky generátorů (mimo git, stahovat přes rsync)
docs/                   MACHINE, lessons, IMPLEMENTATION, ASSETS, STATUS
```

Pojmenování: assety `<Typ>_<Postava>_<Pohyb>` (např. `AS_Hero_FrontKick`), úder v datech `snake_case` (`front_kick`).

## Výroba úderu

1. **Klíčová póza:** obrázek okamžiku zásahu (Qwen-Image na Sparku), čitelný jako černá silueta.
2. **Pohyb, cesta B (výchozí):** 6 pokusů videa, které pózou projde v plné rychlosti (Wan 2.2 na L40S), převod na skeleton.
   Skriptem vyřadit pokusy bez skeletonu nebo s klouby mimo meze; model vybírá ze zbytku na jednom kontaktním archu.
3. **Cesta A (záloha):** volně licencovaný mocap, přenos na rig. Když G0 neprojde nebo úder cestou B nevyjde na tři pokusy.
4. **Úprava v Blenderu:** napnout končetiny v klíčovém snímku, srovnat s pózou, vyčistit skoky.
5. **Kontrola po snímcích:** import do hry, snímky úderu do jednoho kontaktního archu v malém rozlišení.
6. Zdroj a licenci každého modelu, rigu a animace zapsat do `docs/ASSETS.md`. Před stažením vah ověřit licenci (i pro EU).

## Měřitelná kritéria

- **Úder zasáhne:** hitbox v aktivních snímcích protne hurtbox soupeře na výchozí vzdálenosti (test skriptem).
- **Klouby v mezích:** žádný kloub v žádném snímku mimo anatomické meze rigu (`tools/check/`).
- **Siluety se liší:** siluety 8 úderů v okamžiku zásahu se po dvojicích nepřekrývají víc než z třetiny.
- **Stabilita:** bot proti botovi 100 zápasů bez pádu hry; po M5 výhry obou postav 45–55 %.
- Model posuzuje jen vzhled. Co jde změřit, měří skript.

## Úspora tokenů

- Jeden milník = jedna session, jeden agent (subagent jen na hledání). Stav patří do `docs/STATUS.md` a `HANDOFF.md`.
- Logy UE filtrovat na chyby a posledních pár řádků. Snímky skládat do jednoho kontaktního archu.
- Generátory dávkově skripty z `tools/gen/` (skript skončí jednou zprávou). Opravy nejvýš třikrát, pak se zeptat uživatele.
