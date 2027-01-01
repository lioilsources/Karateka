# Assety: zdroje a licence

Každý model, rig a animace, které se podílí na hře. Ověřeno 25. 12. 2026 z oficiálních stránek (odkazy níže).
„k ověření“ = před použitím ve hře ještě zkontrolovat primární zdroj.

## Modely (generátory)

| Model | K čemu | Licence | Komerční / EU | Stav |
|---|---|---|---|---|
| Qwen-Image (`qwen_image_fp8_e4m3fn`, Comfy-Org repack) | klíčové pózy, koncepty, textury | Apache 2.0 | ano / bez omezení | OK |
| Qwen2.5-VL-7B (`qwen_2.5_vl_7b_fp8_scaled`) | textový enkodér Qwen-Image | Apache 2.0 | ano / bez omezení | OK |
| Qwen-Image VAE | dekodér Qwen-Image | Apache 2.0 | ano | OK |
| Wan 2.2 I2V A14B (fp8, high + low noise) | video pohybu (L40S) | Apache 2.0 | ano / bez omezení | OK; jména souborů na L40S k ověření |
| umT5-XXL (`umt5_xxl_fp8_e4m3fn_scaled`), Wan 2.1 VAE | enkodér a VAE Wan | Apache 2.0 | ano | OK |
| GEM-X, kód (NVlabs/gem-x) | video → pohyb kostry | Apache 2.0; části `LicenseRef-OpenMDW-1.1` | ano | OK |
| GEM-X, váhy (nvidia/GEM-X) | dtto | NVIDIA Open Model License | ano („commercial or non-commercial use“), deployment „Global“ | OK; text NVIDIA OML přečíst před vydáním (k ověření) |
| SOMA-X 0.3.3 (model těla GEM-X: `py-soma-x` + assety `SOMA_neutral.npz`, `SOMA_template_rig.usda`, `SOMA_procedural_transforms.json`, `correctives_model.pt` z huggingface.co/nvidia/SOMA-X) | geometrie a kostra 77 kloubů | Apache 2.0 (kód i assety; karta: „ready for commercial use“, deployment Global; tvar z komerčně licencovaných skenů SizeUSA/TripleGangers) | ano | OK, ověřeno 27. 12. na L40S: jen nativní identita SOMA-shape (128 koef.), `smplx`/MANO/MHR nenainstalované ani stažené; SMPL je jen volitelný backend, nepoužívat |
| EgoHand-v1 (ruce v GEM-X) | pózy rukou | vlastní podmínky na kartě modelu | k ověření | pro kop nepotřebujeme, nestahovat |
| GEM-SMPL (NVlabs/GENMO) | alternativa se SMPL | kód podle třetí strany NVIDIA noncommercial, SMPL nekomerční | **ne** | nepoužívat |
| TRELLIS.2-4B (microsoft, ComfyUI-Trellis2 na Sparku; část vah z TRELLIS-image-large) | síť herní postavy z konceptu | MIT (váhy i kód) | ano / bez omezení | OK, ověřeno 27. 12. na kartě HF |
| DINOv3 ViT-L/16 (facebook/dinov3-vitl16-pretrain-lvd1689m) | obrazový enkodér TRELLIS.2 | DINOv3 License (Meta, vlastní; komerční užití dovoluje) | ano | text licence přečíst před vydáním (k ověření) |
| rembg + U²-Net (`u2net`) | odstranění pozadí v `Trellis2PreProcessImage` | MIT (rembg), Apache 2.0 (U²-Net) | ano | OK; vestavěný BiRefNet/RMBG-2.0 (CC BY-NC) node nepoužívá, nepoužívat |
| FLUX.1-dev | jen interní srovnání | FLUX.1-dev Non-Commercial | **ne do hry** | nepoužívat pro assety |

Shrnutí: řetězec Qwen-Image → Wan 2.2 → GEM-X (SOMA) je pro hru použitelný. Riziko je jen v modelu těla:
nesmí se přes SOMA vtáhnout SMPL/SMPL-X (licence MPI jen nekomerční).

Zdroje: github.com/QwenLM/Qwen-Image, github.com/Wan-Video/Wan2.2, github.com/NVlabs/gem-x,
huggingface.co/nvidia/GEM-X, huggingface.co/nvidia/SOMA-X.

## Vygenerované assety

| Asset | Generátor | Kde | Do hry |
|---|---|---|---|
| G0 postoj a klíčová póza `front_kick` (neutrální herec pohybu) | Qwen-Image, Spark | `generated/g0/` (mimo git) | ne, jen podklad pro video |
| Koncept herní postavy (4 kandidáti, vybrán `m2_hero_concept_00`) | Qwen-Image, Spark (`m2_hero_concept`) | `generated/m2_hero/` | jen podklad pro síť; vzhled schvaluje uživatel |
| Síť herní postavy `SK_Hero` (textura 2048, ≤ 30k trojúhelníků po `fit_rig.py`) | TRELLIS.2, Spark (`m2_hero_mesh`) + Blender | `generated/m2_hero/`, `generated/work/hero/` | ano, po schválení vzhledu |
| Kostra `SK_Hero` (`Data/rig/skeleton.json`, 25 kostí) | vlastní (M2) | repo | ano |
| Animace `AS_Hero_FrontKick` (pokus `t1`, 32 snímků @ 60 fps) | Wan 2.2 + GEM-X (L40S), `retarget`/`polish`/`retime` v Blenderu | `generated/work/front_kick/` → `Content/Karateka/Animations/Hero/FrontKick/` | ano, po schválení archu a smyčky |
| `SK_Hero` v UE (síť, kostra, materiál, textura) | `tools/ue/import_assets.py` z `SK_Hero.fbx` | `Content/Karateka/Characters/Hero/` | ano, po schválení |
| Animace 7 úderů M3 (`AS_Hero_<Move>`, pokusy v `Data/moves/*.json` → `source`) a reakce (retarget) | Wan 2.2 + GEM-X (L40S), `retarget`/`polish`/`retime` | `generated/work/<move>/` | ano, po schválení archu |
| Pozadí dojo `T_DojoBackdrop` (`m4_backdrop_03`) a podlaha `T_DojoFloor` (`m4_floor_01`, otočená a tlumená) | Qwen-Image, Spark (`m4_backdrop`, `m4_floor`), výběr `tools/gen/pick_dojo.sh` | `generated/m4_dojo/` → `Content/Karateka/Arenas/Dojo/` | ano, po schválení vzhledu |
| Rekvizity `SM_Drum`, `SM_Lantern`, `SM_Rack`, `SM_Bonsai` (≤ 20k trojúhelníků, textura 1024) | Qwen-Image (`m4_prop_*`) → TRELLIS.2 (`m4_mesh_*`), Spark; `tools/blender/convert_prop.py` | dtto | ano, po schválení vzhledu |
| Materiály `M_HitEffect` (zásah, kryt) a `M_Glow` (světlo mega meče) | vlastní, `tools/ue/make_fx.py` (bez textur) | `Content/Karateka/Effects/` | ano |
