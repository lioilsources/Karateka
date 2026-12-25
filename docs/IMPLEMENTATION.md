# Karateka: plán implementace

Výstup fáze 2. Session fáze 3 čte `CLAUDE.md`, sekci **Společné** a svůj milník, nic dalšího.
Položka označená *k ověření* má výchozí volbu a ověří ji uvedený milník. Ostatní je rozhodnuto.

## Společné

### Pořadí a blokace

| Milník | Závisí na | Potřebuje od uživatele |
|---|---|---|
| G0 | nic | Blender na M2, okno `qctl` na L40S, projekt `karateka` ve frontě Sparku |
| M0 | nic | instalace UE a Xcode na stroj s editorem; MacBook v síti, nebo slovo „editor na M2“ |
| M1 | část A nic, část B M0 | nic |
| M2 | M0, M1, G0 (neprošlo-li, cesta A) | okno `qctl`, **schválení vzhledu** |
| M3 | schválené M2 | delší okno `qctl` |
| M4 | M3 | poslech zvuku, zkouška gamepadu |
| M5 | M4 | okno `qctl`, zahrání balíčku |

- Krok, který čeká na uživatele: do Stavu „čeká: …“, uživateli jeden seznam kroků a vzít další krok se splněnými závislostmi. Příští session čekání nejdřív ověří.
- Nejvýš tři pokusy na jednu opravu, pak ukázky a otázka uživateli.
- Po milníku: `docs/STATUS.md` (nejvýš 10 řádků), Stav v `HANDOFF.md`, commit, push.

### Stroje a nástroje

- Claude Code běží na M2. Blender běží tamtéž bez okna (`blender -b -P <skript>`); úprava animací je skript s parametry v datech, ne ruční práce v editoru.
- `UE_HOST` *(k ověření v M0)*: MacBook, pokud projde kontrolou (Apple Silicon, aspoň 24 GB paměti a 150 GB volných), jinak M2 s UE, DDC i projektem na externím svazku.
  Na L40S Unreal nespouštět: je to sdílený sandbox s 23 GB RAM a pravidla boje se testují bez GPU (viz Architektura). Spark pro editor nepřipadá v úvahu.
- Verze UE *(k ověření v M0)*: nejnovější stabilní 5.x z Epic Launcheru, u které Epic uvádí podporu macOS 27 a Xcode 27. Když žádná: (a) povolit vyšší Xcode
  v `Engine/Config/Apple/Apple_SDK.json`, (b) starší Xcode vedle přes `xcode-select`, (c) zeptat se uživatele. Verzi zapsat do `docs/MACHINE.md` a `.uproject`.
- Místní cesty jen v `tools/local.conf` (v `.gitignore`; vzor `tools/local.conf.example`): `UE_HOST`, `UE_ROOT`, `UE_DDC`, `BLENDER`.
- Unreal jen přes `tools/ue/ue.sh <build|run|shot|botmatch|import|package|wait>`. Při `UE_HOST=macbook` obal přenese strom přes `rsync`, spustí příkaz přes SSH a stáhne
  snímky a log. Vypisuje jen chyby a posledních 20 řádků logu. Úlohy nad 10 minut pouští přes `nohup` (log a PID v `run/`); `ue.sh wait` na ně čeká jedním voláním.
- Generátory: `tools/gen/run_spark.sh <job>` (uvnitř `sparkctl exec karateka <služba ze sparkctl catalog> …`; heartbeat i `done`/`fail` obstará fronta)
  a `tools/gen/run_l40s.sh <job>` (jen v otevřeném okně `qctl`; bez okna skončí hláškou). O okno žádá uživatel L40S session. Agent `qctl` nevolá a nestartuje kontejnery.
- Úloha je `tools/gen/jobs/<job>.json` (workflow ComfyUI v API formátu a parametry); skript čeká sám a skončí jedním řádkem. `tools/gen/fetch.sh <job>` stáhne
  výsledky do `generated/<job>/` včetně `timing.json`.
- Python skripty: standardní knihovna, numpy, Pillow; venv v `run/venv`. `run/`, `dist/`, `generated/` jsou mimo git.

### Architektura

- **Jen C++ a data.** Žádná logika v Blueprintech, žádný AnimBlueprint, žádné widget blueprinty. Binární assety vznikají jen skriptem (`tools/ue/*.py` přes
  `-run=pythonscript`). Scénu staví `AKaratekaGameMode` za běhu v prázdné mapě `L_Arena`.
- **Simulace boje je čisté C++ bez UE:** `Source/Karateka/Combat/Sim/` a `Source/Karateka/AI/Bot.*`, jmenný prostor `ksim`, jen `<cstdint>`, `<array>`, `<cstring>`,
  bez haldy a bez UE include (hlídá `tools/check/no_ue_in_sim.sh`). Tytéž soubory překládá `tools/sim/Makefile` do `tools/sim/karateka_sim`: testy běží bez editoru.
- **Pevný krok 60 Hz, celá čísla** (mm, snímky), vlastní generátor náhodných čísel se seedem. Stejné vstupy dají stejný `Hash(Match)`; CLI a hra musí dát tentýž hash.
- **Simulace řídí animaci.** `AFighterActor` čte `ksim::Fighter` a nastaví klip a čas `state_frame / 60` (`AnimationSingleNode`). Žádný root motion ani anim notify.
- **Boj na jedné přímce** (osa X), bez úkroku do hloubky, bez skoků, bez zbraní a chvatů. Bojovníci stojí vždy čelem k sobě.
- `Content/Karateka/` se commituje (textury nejvýš 2K, celek do 200 MB; nad to se zeptat na Git LFS). Zdrojové `.blend` a FBX zůstávají v `generated/work/`.

```cpp
namespace ksim {
enum class EState : uint8_t { Idle, Walk, Crouch, Attack, BlockHigh, BlockLow, BlockStun, HitStun, Knockdown, GetUp, KO, Win };
enum class EPhase : uint8_t { Intro, Fight, RoundEnd, MatchEnd };
struct Input   { int8_t move; bool down, block, punch, kick; };   // move: -1 back, +1 forward, relative to facing
struct Fighter { int32_t x_mm; int8_t facing; EState state; uint16_t state_frame; int16_t health; uint8_t move_id; bool has_hit; };
struct Match   { Fighter f[2]; EPhase phase; uint32_t frame; uint16_t timer; uint8_t round, wins[2], hitstop; uint32_t rng; };
struct Event   { uint32_t frame; uint8_t type, actor, move_id; }; // Hit, Blocked, Whiff, Knockdown, KO, RoundEnd, MatchEnd
void     Init(Match&, const Rules&, uint32_t seed);
void     Step(Match&, const Input in[2], EventBuf& out);
uint32_t Hash(const Match&);
Input    BotThink(const Match&, int side, BotMemory&, const BotLevel&);
}
```

### Stavový automat boje

Pořadí v `Step`: (1) při `hitstop > 0` jen odečíst a skončit; (2) vstupy a přechody; (3) posun snímku stavu a pohyb; (4) rozestup a stěny; (5) otočení čelem (jen
`Idle`, `Walk`); (6) zásahy obou stran najednou z poloh po pohybu, výměna úderů je možná; (7) čas, kolo, zápas; (8) události.

| Stav | Vstup | Konec |
|---|---|---|
| `Idle`, `Walk`, `Crouch` | volné stavy, přepíná je směr | útok, blok, zásah |
| `Attack` | `punch` nebo `kick` a směr z volného stavu; stisk se pamatuje 6 snímků | po `startup+active+recovery` do `Idle`; nejde zrušit |
| `BlockHigh`, `BlockLow` | držené `block` (s `down` nízký) z volného stavu; bez pohybu | puštění |
| `BlockStun` | zablokovaný úder | po `blockstun` |
| `HitStun` | zásah bez povalení | po `hitstun` do `Idle` |
| `Knockdown`, pak `GetUp` | zásah s `knockdown` | 50 + 24 snímků, celou dobu nezranitelný |
| `KO`, `Win` | zdraví na nule; vítěz o 40 snímků později | konec kola |

- Výšky: `high` jde blokovat vstoje a skrčeného mine; `mid` jde blokovat vstoje a zasáhne i `BlockLow`; `low` zastaví jen `BlockLow`.
- Zdraví 100, blok zdraví nebere. Kolo 60 s (3 600 snímků), po čase vyhrává vyšší zdraví. Zápas na 2 vítězná kola, nejvýš 5 kol; nerozhodné kolo nedává bod.
- Start kola 2 000 mm od sebe, `Intro` 90 snímků. Aréna ±6 000 mm, rozestup 500 až 5 000 mm (dál nejde couvat). Chůze vpřed 40 mm za snímek, vzad 30.
- Zásah: `hitstop` 6 snímků (blok 3), odstrčení bráněného o `pushback_mm` (blok 250) během 6 snímků; u stěny se odstrčí útočník.
- Povalení je animace na zemi. Žádný let vzduchem ani zásah ležícího (poučení: tělo ve vzduchu vypadá jako hadr).
- Bot `easy|normal|hard`: zpoždění reakce 20/12/6 snímků, blok s pravděpodobností 0,2/0,5/0,8, úder volí podle vzdálenosti a stavu soupeře. `easy` prvních 180 snímků
  kola neútočí. Nepadl-li 240 snímků žádný úder, bot jde vpřed a útočí.
- Hraje člověk proti botovi. Dva lidé na jedné klávesnici se nedělají.

### Data úderů

`Data/moves/<move>.json` je jediný zdroj pravdy. `tools/data/build_moves.py` data ověří a vygeneruje `Source/Karateka/Combat/Sim/MoveTable.gen.h` (commituje se;
`--check` hlídá, že je aktuální). `Data/fighters/<name>.json`: zdraví, chůze, hurtboxy, seznam úderů, násobitele poškození a rychlosti.

```json
{ "id": "front_kick", "input": {"button": "kick", "dir": "neutral"}, "level": "mid",
  "startup": 10, "active": 4, "recovery": 18, "damage": 11, "hitstun": 20, "blockstun": 12,
  "knockdown": false, "pushback_mm": 150, "range_mm": 1250, "min_range_mm": 600,
  "hitbox": {"x0": 300, "x1": 1000, "z0": 800, "z1": 1300}, "strike_bone": "foot_r", "advance_mm": [],
  "source": {"path": "B", "take": 0, "start": 0, "impact": 0, "end": 0}, "polish": {"extend": true, "smooth": 1.5} }
```

| `id` | Vstup | Výška | startup/active/recovery | Poškození | hitstun/blockstun | `range_mm` | Poznámka |
|---|---|---|---|---|---|---|---|
| `jab` | P | high | 5/3/9 | 6 | 14/8 | 950 | nejrychlejší |
| `lunge_punch` | vpřed+P | mid | 11/3/18 | 12 | 20/12 | 1400 | dokročení 400 mm |
| `knife_hand` | vzad+P | high | 14/4/20 | 14 | 22/12 | 1000 | sek hranou ruky obloukem |
| `crouch_punch` | dolů+P | low | 7/3/12 | 5 | 14/8 | 900 | ze skrčení |
| `front_kick` | K | mid | 10/4/18 | 11 | 20/12 | 1250 | pilotní úder G0 a M2 |
| `side_kick` | vpřed+K | mid | 15/4/24 | 15 | 22/14 | 1500 | odstrčení 600 mm |
| `roundhouse_kick` | vzad+K | high | 16/4/26 | 18 | –/14 | 1300 | povalení |
| `low_sweep` | dolů+K | low | 13/4/26 | 9 | –/12 | 1200 | povalení |

- Hodnoty jsou výchozí; ladí je M5 přes násobitele v `Data/fighters/`, ne přepisem tabulky.
- `active` je aspoň 3 (rychlý úder musí být čitelný jako jedna silueta).
- `advance_mm` je posun kořene po snímcích (dokročení), plní ho export z Blenderu. `range_mm` = posun do prvního aktivního snímku + `hitbox.x1` + 250 (hlídá skript).
- `min_range_mm`: stojí-li soupeř při startu blíž, útočník během `startup` o rozdíl couvne, aby končetina neprolétla tělem.

### Hitboxy

- Osově zarovnané obdélníky v rovině boje (x dopředu, z nahoru, mm, souřadnice bojovníka, zrcadlí se podle `facing`). Hloubka se netestuje.
- Hurtbox: `stand` x −250..250, z 0..1750; `crouch` z 0..1150 (stavy `Crouch`, `BlockLow`); `Knockdown`, `GetUp`, `KO` žádný.
- Jeden hitbox na úder, aktivní jen ve snímcích `active`, zasáhne nejvýš jednou (`has_hit`).
- Výšku úderu určuje `level` v datech, ne poloha obdélníku. Výchozí pásma pro M1: `high` z 1300..1700, `mid` 800..1300, `low` 0..500. `high` má vždy `z0` ≥ 1200.
- Od M2 se hitbox ověřuje proti animaci: `tools/check/reach.py` změří `strike_bone` v aktivních snímcích; musí ležet v hitboxu zvětšeném o 50 mm. Výšku (`z0`, `z1`)
  lze posunout podle animace. Dosah (`x1`, `range_mm`) je záměr úderu: nesedí-li, opravuje se animace (dokročení, napnutí), ne data.
- Test dosahu (`karateka_sim --check-reach`): stojící soupeř ve vzdálenosti `range_mm − 50` je zasažen, v `range_mm + 100` ne.

### Animace a import

- **Kostra `SK_Hero`** v `Data/rig/skeleton.json` (jména, rodiče, klidová póza, meze kloubů ve stupních). 25 kostí, jména jako UE Mannequin: `root`, `pelvis`,
  `spine_01..03`, `neck_01`, `head` a po stranách (`_l`, `_r`) `clavicle, upperarm, lowerarm, hand, fingers, thigh, calf, foot, ball`. Po M2 se kostra nemění.
- Postava 1 750 mm, A-póza, čelem k +X, jednotky cm.
- **Herec pohybu není herní postava.** Video pro skeleton hraje neutrální figura: přiléhavé oblečení, kontrastní končetiny, prosté pozadí, celé tělo v záběru, statická
  kamera z boku. Herní postava vzniká zvlášť (koncept Qwen-Image, síť Trellis2).
- **Cesta B:** obrázek postoje a klíčové pózy (Qwen-Image, Spark), 6× Wan 2.2 i2v z obrázku postoje (klip tak začíná v postoji; 81 snímků, 16 fps, 832×480; L40S),
  převod videa i klíčové pózy na skeleton (L40S). `tools/check/rank_takes.py` vyřadí pokusy bez skeletonu a s klouby mimo meze, v každém najde snímek nejbližší
  klíčové póze (`impact`) a zbytek složí do jednoho archu.
- **Cesta A:** volně licencovaný mocap (kandidát: databáze CMU, licenci ověřit), dál stejné skripty.
- **Úprava, `tools/blender/`:** `retarget.py` (zdroj na `SK_Hero`); `polish.py` (v `impact` přitáhnout `strike_bone` přes IK do středu hitboxu a napnout končetinu aspoň
  na 170°, prolnout ±4 snímky, vyhladit třes mimo zásah, ukotvit stojnou nohu na z = 0, oříznout do mezí); `retime.py` (úsek `start..impact..end` převzorkovat na
  `startup + active + recovery` snímků při 60 fps, `impact` drží celé `active`, první a poslední snímek je póza `guard`); `export_fbx.py` (posun kořene vyjmout do
  `advance_mm`, klip zůstane na místě).
- **Import:** `tools/ue/import_assets.py` (`AssetImportTask`; síť jednou, každý klip zvlášť na kostru `SK_Hero`), názvy `AS_Hero_<Move>`. Osy a měřítko exportu ověřit v
  M2 jedním snímkem (postava stojí, čelem k +X, 175 cm) a zamknout ve skriptu *(k ověření: Interchange, nebo starší FBX import)*.
- Přechody: tvrdý střih, každý klip začíná a končí v `guard` (hlídá `tools/check/boundary.py`). Prolnutí 4 snímků vlastním `UAnimInstance` jen když střih ruší (M3).

### Kamera

- Pohled z boku kolmo na přímku boje, svět stojí. Cíl je střed mezi bojovníky ve výšce 100 cm, kamera ve výšce 110 cm, vodorovný FOV 35°.
- Vzdálenost `clamp(1.2 × (rozestup/2 + 150) / tan(FOV/2), 650, 1550)` cm, tedy o pětinu dál než těsný záběr. Dojíždí `FInterpTo` rychlostí 4, nikdy neskočí.
- Pás mezi kamerou a přímkou boje je prázdný (nic nad 30 cm). Hra počítá snímky, kdy paprsek z kamery k hlavě nebo chodidlu něco zasáhne (`occluded_frames`); musí být 0.
- Konec zápasu: kamera dojede na vítěze (celá postava, natočená 45° ke kameře). Poražený zůstane ležet.

## G0: obrázek, video a skeleton z vlastních strojů

- **Cíl:** jednou projít cestu B pro `front_kick` a změřit čas jednoho pokusu. Bez UE.
- **Závislosti:** žádné. Uživatel: Blender na M2 (cesta do `tools/local.conf`), okno `qctl` asi na 2 hodiny; nezná-li fronta Sparku projekt `karateka`, zavede ho.
- **Soubory:** `tools/gen/{run_spark.sh,run_l40s.sh,fetch.sh,comfy_job.py}`, `tools/gen/jobs/g0_{stance,keypose,video,skeleton}.json`, `tools/blender/import_motion.py`,
  `tools/check/{g0_report.py,contact_sheet.py}`, `tools/local.conf.example`, `.gitignore`, `docs/ASSETS.md`.
- **Kroky:**
  1. Licence před stažením čehokoli: Qwen-Image, Wan 2.2, GEM-X a jeho model těla (pozor na nekomerční modely těla typu SMPL), i pro EU. Zapsat do `docs/ASSETS.md`.
  2. Spark: obrázek postoje a klíčové pózy herce pohybu (`run_spark.sh`). Jde hned, i bez okna na L40S.
  3. L40S v okně: 2 pokusy videa (Wan 2.2 i2v), instalace převodu videa na skeleton (GEM-X) jen do vlastního adresáře `karateka` na `/srv`, výstupy do
     `/cold/karateka/`. Nic cizího neměnit.
  4. M2: `import_motion.py` udělá z výstupu armaturu v `.blend`, vypíše počet kloubů a snímků a vykreslí arch tyčové figury.
- **Rozhraní:** `comfy_job.py <job.json>` pošle workflow, čeká, uloží výstupy a `timing.json`. Mezikrok je BVH nebo `.npz` s rotacemi kloubů po snímcích a `fps`;
  do Blenderu ho převede `blender -b -P tools/blender/import_motion.py -- <in> --out <blend> --sheet <png>`.
- **Ověření:** `python3 tools/check/g0_report.py generated/g0` vypíše `G0 OK keypose=1 videos=2 joints=N frames=F attempt_s=T`.
- **Hotovo když:** skeleton se otevře v Blenderu a arch tyčové figury ukazuje kop; čas pokusu (video a skeleton) je v `docs/STATUS.md`, licence v `docs/ASSETS.md`. Do
  STATUS zapsat rozhodnutí: pokus do 15 minut znamená 6 pokusů na úder, 15 až 30 minut 3 pokusy, víc nebo licence nedovolující použití ve hře znamená cestu A.
- **Když neprojde:** GEM-X nejde na tři pokusy → jeden náhradní otevřený model video→pohyb vybraný podle licence. Nejde-li ani ten, G0 je „neprošlo“ a M2 jde cestou A.

## M0: prázdný projekt, build a snímek z příkazové řádky

- **Cíl:** agent sám přeloží hru, spustí ji a dostane obrázek.
- **Závislosti:** žádné. Uživatel: UE z Epic Launcheru (na M2 na externí svazek), Xcode s přijatou licencí; zapnout MacBook s aliasem `macbook`, nebo říct „editor na M2“.
- **Kroky:**
  1. Kontrola MacBooku (čip, paměť, místo, macOS, Xcode) do `docs/MACHINE.md`; zvolit `UE_HOST` a verzi UE.
  2. Není-li UE nainstalovaný: poslat uživateli přesný seznam instalací, Stav „čeká: instalace UE“ a skončit.
  3. Kostra projektu, `ue.sh`, mapa, snímek.
- **Soubory:** `Karateka.uproject` (zapnuté `PythonScriptPlugin` a `EditorScriptingUtilities`), `Source/Karateka.Target.cs`, `Source/KaratekaEditor.Target.cs`,
  `Source/Karateka/{Karateka.Build.cs,Karateka.h,Karateka.cpp}`, `Source/Karateka/Combat/KaratekaGameMode.*`, `Source/Karateka/Dev/ShotSubsystem.*`,
  `Config/Default{Engine,Game,Input}.ini`, `Content/Karateka/Arenas/L_Arena.umap` (vytvoří `tools/ue/make_map.py`), `tools/ue/ue.sh`, `tools/check/shot_stats.py`,
  `tools/local.conf.example`, `.gitignore`.
- **Rozhraní:**
  - `ue.sh build`; `ue.sh shot <name> [--frame N]`; `ue.sh run [--script <json>] [--bots a,b] [--shots f1,f2,…]`.
  - Hra čte přepínače `-Shot=<name> -ShotFrames=<csv> -Script=<json> -Bots=<a,b> -Seed=<n> -SimSteps=<n> -Matches=<n>`. `UShotSubsystem` uloží
    `Saved/Shots/<name>_<frame>.png` a po posledním snímku hru ukončí.
  - Vstupní skript je seznam `{frame, side, input}`; stejný formát čte hra i CLI.
  - `GameMode` postaví podlahu, světlo, kameru a dva kvádry 50×50×175 cm (modrý a červený) 2 m od sebe.
- **Ověření:** `tools/ue/ue.sh build && tools/ue/ue.sh shot m0 && python3 tools/check/shot_stats.py Saved/Shots/m0_*.png` vypíše `SHOT OK 1280x720 blue=1 red=1`.
- **Hotovo když:** příkaz projde z čistého klonu, příkazy v `CLAUDE.md` jsou opravené podle skutečnosti (bez `TODO ověřit`) a verze UE je v `docs/MACHINE.md`.
- **Rizika:** hra s oknem přes SSH chce na MacBooku přihlášenou grafickou relaci; nejde-li to na tři pokusy, `UE_HOST=m2`. První build a shadery trvají desítky minut.

## M1: pravidla boje na dvou kvádrech

- **Cíl:** úplná pravidla (pohyb, blok, zásah, kolo, zápas) a boti; nejdřív bez UE, pak na kvádrech ve hře.
- **Závislosti:** část A žádné, část B M0. Není-li M0 hotové, udělej jen A, do Stavu napiš „část A hotová“ a skonči.
- **Soubory A:** `Source/Karateka/Combat/Sim/{Types.h,Sim.h,Sim.cpp,MoveTable.h,MoveTable.gen.h,Rng.h}`, `Source/Karateka/AI/{Bot.h,Bot.cpp}`, `Data/moves/*.json` (8
  úderů z tabulky, pásmové hitboxy), `Data/fighters/hero.json`, `tools/data/build_moves.py`, `tools/sim/{Makefile,main.cpp,tests.cpp}`, `tools/check/no_ue_in_sim.sh`.
- **Soubory B:** `Source/Karateka/Combat/{FightDirector.*,FighterActor.*}`, `Source/Karateka/Dev/DebugHud.*`, `Config/DefaultInput.ini`.
- **Rozhraní:**
  - `karateka_sim --matches N --bots a,b --seed S [--script f.json] [--check-reach] [--balance a,b] --json` vypíše výhry, remízy, průměrnou délku, použití a úspěšnost
    úderů, hash každého zápasu a počet porušených invariant.
  - Invarianty hlídá `Step` v CLI i ve hře: zdraví 0..100, rozestup 500..5 000 mm, poloha v aréně, zápas skončí do 5 kol, žádný stav netrvá déle než jeho strop.
  - `AFightDirector` drží `ksim::Match`, krokuje 60 Hz (v testu `SimSteps` kroků na tick), sbírá vstupy hráče a botů a rozesílá `OnSimEvent(const ksim::Event&)`
    (bojovníci, efekty, zvuk, HUD, kamera).
  - `ue.sh botmatch N` spustí hru bez vykreslování (`-nullrhi -Bots=hard,hard -Matches=N -SimSteps=600`) a zapíše `Saved/botmatch.json`.
  - Ovládání: klávesnice `A`/`D` chůze, `S` dolů, `J` úder, `K` kop, `L` blok; gamepad levá páčka, `X`, `A`, `RB`.
- **Jednotkové testy (nejméně):** každá výška proti stoji, skrčení a oběma blokům; výměna úderů; odstrčení u stěny; povalený je nezranitelný; konec kola časem;
  nerozhodné kolo; paměť stisku; dva běhy se stejným seedem dají stejný hash.
- **Ověření:** `make -C tools/sim test` (testy, `--check-reach`, 100 zápasů `hard,hard`, 0 porušení) a `tools/ue/ue.sh botmatch 100` (tytéž zápasy ve hře; hash každého
  sedí s CLI) a `tools/ue/ue.sh run --bots normal,normal --shots 120,300,600,900` s kontaktním archem.
- **Hotovo když:** příkazy projdou, 100 zápasů je bez pádu a bez porušení invariant, každý z 8 úderů aspoň jednou zasáhl, arch ukazuje pohyb kvádrů a ukazatele zdraví.

## M2: jeden rig a jeden úder (schvaluje uživatel)

- **Cíl:** herní postava na kostře `SK_Hero` a `front_kick` celým postupem až do hry.
- **Závislosti:** M0, M1, G0 (neprošlo-li, cesta A). Uživatel: okno `qctl` asi na 3 hodiny a na konci schválení.
- **Kroky:**
  1. `Data/rig/skeleton.json`: 25 kostí, klidová póza, meze kloubů.
  2. Postava: koncept z Qwen-Image (karatista zepředu v A-póze, nohy od sebe, paže od těla, světlé gi, tmavý pásek a vlasy, zřetelný kontrast s kůží, prosté pozadí),
     síť z Trellis2 (obojí Spark), pak `fit_rig.py`: výška 175 cm, nejvýš 30 tisíc trojúhelníků, klouby podle `Data/rig/hero_fit.json`, automatické váhy. Záloha: voxel
     remesh před váhami; druhá záloha: tuhé segmenty připojené ke kostem.
  3. `front_kick` cestou B: 6 pokusů, `rank_takes.py`, výběr z jednoho archu, pak `retarget.py`, `polish.py`, `retime.py`, `export_fbx.py` a `ue.sh import`.
     Póza `guard` je upravený první snímek vybraného pokusu.
  4. `AFighterActor` vykreslí `SK_Hero` místo kvádru a řídí klip časem ze simulace.
- **Soubory:** `Data/rig/{skeleton.json,hero_fit.json}`, `tools/gen/jobs/m2_*.json`,
  `tools/blender/{fit_rig.py,retarget.py,polish.py,retime.py,export_fbx.py,render_silhouette.py}`,
  `tools/check/{joints.py,reach.py,boundary.py,rank_takes.py,move_check.sh}`, `tools/ue/{import_assets.py,make_materials.py}`, `Data/moves/front_kick.json` (doplněné
  `source`, `polish`, `advance_mm`, hitbox podle animace), `Source/Karateka/Combat/FighterActor.*`, `Content/Karateka/{Characters,Animations}/Hero/`,
  `Data/scripts/front_kick_demo.json`, `docs/ASSETS.md`.
- **Rozhraní:** skripty Blenderu se volají `blender -b -P tools/blender/<x>.py -- --move <move> [--take N]`, čtou a zapisují `Data/moves/<move>.json`, pracují v
  `generated/work/<move>/`. `move_check.sh <move>` spustí `joints.py`, `reach.py`, `boundary.py` a snímky ze hry a vypíše jeden řádek.
- **Ověření:** `tools/check/move_check.sh front_kick` vypíše `front_kick OK joints=0 reach=ok boundary=ok sheet=generated/review/front_kick/sheet.png`. Arch: 8 snímků
  kopu ve hře z boku proti soupeři ve vzdálenosti `range_mm`, černá silueta v `impact`, obličej ze vzdálenosti boje.
- **Hotovo když:** kontrola projde (žádný kloub mimo meze, noha v hitboxu, soupeř zasažen), `ue.sh botmatch 100` stále projde a **uživatel schválí** arch a smyčku
  `generated/review/front_kick/loop.gif`. Do té doby Stav „čeká: schválení“. Po třech neúspěšných pokusech o vzhled stop, ukázky uživateli, na M3 nepokračovat.

## M3: osm úderů, reakce na zásah, blok, pád

- **Cíl:** zbylých 7 úderů, pohybové a reakční klipy a zásah jako událost.
- **Závislosti:** schválené M2. Uživatel: okno `qctl` na délku podle času z G0 (7 úderů × počet pokusů).
- **Klipy:** 7 zbylých úderů z tabulky a `walk_fwd, walk_back, crouch, block_high, block_low, hit_high, hit_mid, hit_low, knockdown, getup, ko, win`.
  Běžné pohyby (chůze, zásahy, pád, vstávání) nejdřív cestou A, cestou B jen kde mocap chybí.
- **Dávka:** klíčové pózy 7 úderů v jedné úloze na Sparku, videa a skeletony v jedné úloze na L40S (`tools/gen/jobs/m3_*.json`); jeden kontaktní arch na úder.
- **Zásah jako událost:** `hitstop` je v simulaci; zasažený přehraje `hit_<level>` od snímku 0; efekt je jeden čtverec s vlastním materiálem, nejvýš 40 cm a 8 snímků,
  aby nezakryl, kdo dostal ránu. Zvuk až v M4.
- **Blok musí být čitelný:** siluety `block_high` a `block_low` se od `guard` liší (stejná metrika jako u úderů, práh 0,5).
- **Silueta (upřesnění kritéria z `CLAUDE.md`):** `render_silhouette.py` vykreslí pózu v `impact` z boku ortograficky, 256 px na 2,5 m, zarovnanou na `root`. Od každé
  siluety se odečte jádro společné všem osmi; IoU zbytků každé dvojice smí být nejvýš 1/3. Skript vypíše matici, nejhorší dvojici a pro srovnání i IoU bez odečtení.
- **Soubory:** `Data/moves/*.json`, `tools/gen/jobs/m3_*.json`, `tools/check/{silhouettes.py,all_moves.sh}`, `Source/Karateka/Combat/{FighterActor.*,HitEffect.*}`,
  `Source/Karateka/Combat/FighterAnimInstance.*` (jen bude-li třeba prolnutí), `Content/Karateka/Animations/Hero/`, `Data/scripts/*_demo.json`.
- **Ověření:** `tools/check/all_moves.sh` vypíše tabulku 8 řádků (`joints`, `reach`, `boundary`, `min_range`), matici siluet a `SILHOUETTES OK worst=<a>/<b> 0.xx`; arch
  `generated/review/m3/all_moves.png` (8 siluet, 8 zásahů ve hře, každý úder zblízka na `min_range_mm`). K tomu `tools/ue/ue.sh botmatch 100`.
- **Hotovo když:** všech 8 úderů projde kontrolou a zasáhne, siluety splní práh, žádný úder na nejmenší vzdálenosti neprochází tělem soupeře a 100 zápasů proběhne bez
  pádu. Úder, který cestou B nevyjde na tři pokusy, jde cestou A; nevyjde-li ani ta, nahradit ho jiným úderem stejné výšky a zapsat to do STATUS.

## M4: aréna, kamera, HUD, zvuk

- **Cíl:** celý zápas od úvodní obrazovky po vítěze.
- **Závislosti:** M3. Uživatel: poslechnout zvuk a zkusit gamepad; program to neověří.
- **Aréna:** podlaha, pozadí (obraz z Qwen-Image na ploše za arénou) a 3 až 5 rekvizit z Trellis2 jen za přímkou boje. Staví ji `GameMode` z `Data/arenas/dojo.json`.
- **Kamera:** `Source/Karateka/Camera/FightCamera.*` podle sekce Kamera, včetně záběru vítěze.
- **HUD ve Slate:** `Source/Karateka/UI/{SFightHud,STitleScreen,SResultScreen}.*`: dva ukazatele zdraví, body kol, čas, hlášky `ROUND n`, `FIGHT`, `KO` a vítěz; legenda
  kláves vysoká aspoň 4 % obrazu; volba obtížnosti. Tok: titul, zápas, výsledek, odveta.
- **Zvuk:** efekty (švih, tři zásahy, blok, pád, gong) syntetizuje `tools/gen/sfx_synth.py` (numpy, bez GPU a bez cizích licencí) do WAV; přehrává je
  `Source/Karateka/Combat/FightAudio.*` podle `ksim::Event`. Hudba: jedna smyčka z audio modelu na Sparku přes `run_spark.sh`, jen projde-li licence; jinak bez hudby.
- **Soubory:** výše uvedené a `Data/arenas/dojo.json`, `tools/gen/jobs/m4_*.json`, `Content/Karateka/{Arenas/Dojo,Audio,UI}/`, `Data/scripts/full_match.json`.
- **Ověření:** `tools/ue/ue.sh run --script Data/scripts/full_match.json --shots auto` zapíše `Saved/report.json` s `MatchEnd`, `occluded_frames=0` a `sounds_played>0`
  a složí arch 8 snímků (titul, start kola, zásah, blok, povalení, KO, vítěz, výsledek). K tomu `tools/ue/ue.sh botmatch 100`.
- **Hotovo když:** příkazy projdou, bojovníci jsou na archu celí a nezakrytí, vítěz celý v záběru čelem ke kameře, legenda čitelná v 1280×720, uživatel potvrdí zvuk.

## M5: druhá postava, vyvážení, balíček

- **Cíl:** druhá postava, výhry obou 45 až 55 %, spustitelná hra pro Mac.
- **Závislosti:** M4. Uživatel: okno `qctl` a zahrání balíčku.
- **Druhá postava:** jiná síť a proporce na téže kostře (sdílí klipy), vlastní `Data/fighters/<name>.json` a 2 vlastní údery místo dvou z osmi (celý postup, siluety
  proti jejím ostatním úderům). Odlišit šířkou ramen a kontrastní barvou gi, aby dvě postavy vedle sebe nesplývaly.
- **Vyvážení:** `karateka_sim --balance hero,<name> --matches 2000 --bots hard,hard`, strany se střídají. Mimo rozmezí upravuje `tools/sim/tune.py` násobitele v
  `Data/fighters/` (nejvýš 3 kola), ne snímky jednotlivých úderů.
- **Balíček:** `ue.sh package` (BuildCookRun, Mac, Shipping) do `dist/`; balíček spustit se `-Script` a snímkem.
  Název hry v balíčku potvrdí uživatel: „Karateka“ je i název cizí hry, pracovní název repa se bez jeho slova nepřebírá.
- **Soubory:** `Data/fighters/<name>.json`, `Data/moves/<nové>.json`, `Content/Karateka/Characters/<Name>/`, `tools/sim/tune.py`, `tools/ue/ue.sh`, výběr postavy v
  `STitleScreen`, `README.md` (česky: ovládání, spuštění, licence assetů).
- **Ověření:** `tools/sim/karateka_sim --balance hero,<name> --matches 2000 --json` dá `winrate` obou mezi 0,45 a 0,55; `tools/check/all_moves.sh --fighter <name>`;
  `tools/ue/ue.sh package && tools/ue/ue.sh shot packaged --packaged`.
- **Hotovo když:** vyvážení je v rozmezí, balíček se spustí a odehraje zápas, `docs/ASSETS.md` má zdroj a licenci všeho v balíčku a uživatel balíček zahrál. Jeho
  připomínky jdou do `docs/STATUS.md` jako seznam pro další kolo.
