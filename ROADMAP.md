# ROADMAP — Karateka

Vlastní 3D karate bojovka v Unreal Engine 5.9 s generovanými assety (Qwen-Image, Wan 2.2, GEM-X) na Sparku a L40S.

Rozdíl mezi plánem a skutečným stavem k **31. 12. 2026**, ověřeno proti hlavní větvi repa. Co z repa ověřit nejde, je označené „neověřeno“.

## Stav

- Stav: aktivní
- Poslední commit 2026-12-31

## Zbývá

- [ ] M3 (osm úderů + reakce): 3 úderů schváleno (jab, side_kick, roundhouse_kick); `crouch_punch` čeká na nové schválení po zavřené pěsti a nápřahu; zbývá importovat a schválit zbylé údery (front_kick je z M2), reakce (blok, zásahy, knockdown, ko).
- [ ] Siluety úderů: `SILHOUETTES FAIL` (nejhorší dvojice ~0,5 překryvu, cíl ≤ 1/3) — rozhodnutí uživatele, zda přijmout (`docs/STATUS.md`).
- [ ] M4: aréna, kamera, HUD, zvuk, hudba z audio modelu (jen při OK licenci); ověření `full_match.json` (`docs/IMPLEMENTATION.md`).
- [ ] M5: druhá postava, vyvážení výher 45–55 %, balíček, zahrání (`docs/IMPLEMENTATION.md`).
- [ ] Známá vada: lunge_punch nemá výpad (nohy kloužou); side_kick vizuálně končí před soupeřem (`docs/STATUS.md`).

## Údržba

Po milníku odškrtni hotové, doplň nové a oprav datum. Podrobnosti patří do plánů, tady je jen výtah.
