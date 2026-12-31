# Výroba úderu, kritéria a úspora tokenů (přesunuto z CLAUDE.md)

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

## Cíl a rozsah (původní znění)

- 1 vlastní postava proti své kopii, 1 aréna, 8 úderů. Druhá postava až v M5.
- Generování jen lokálně a zdarma (Spark, L40S). Žádné placené API ani pronajaté GPU, ani jako záloha.
- Generovaná grafika (obrázky, textury): Qwen-Image. FLUX.1-dev jen na interní srovnání, kvůli licenci ne do hry.
