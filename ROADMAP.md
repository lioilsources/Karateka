# ROADMAP — Karateka

Vlastní 3D karate bojovka v Unreal Engine 5.9 s generovanými assety (Qwen-Image, Wan 2.2, GEM-X) na Sparku a L40S.

Rozdíl mezi plánem a skutečným stavem k **31. 12. 2026**, ověřeno proti hlavní větvi repa. Co z repa ověřit nejde, je označené „neověřeno“.

## Stav

- Stav: aktivní
- Poslední commit 2026-12-31

## Zbývá

- [x] M3: 5 z 8 úderů schváleno (front_kick, jab, side_kick, roundhouse_kick, crouch_punch), efekt zásahu a bloku.
- [ ] M3: `lunge_punch` (skutečný výpad), `low_sweep` (skutečný podmet) a `mega_sword` (místo `knife_hand`, světelný efekt kolem ruky): nové pokusy na L40S, import, schválení.
- [ ] M3: reakce z mocapu (blok, zásahy, knockdown, getup, ko); zdroj zatím není vybraný.
- [ ] M3: v podřepu se trhá oblečení (pas, rameno), opravit s další změnou `SK_Hero`.
- [ ] Siluety úderů: `SILHOUETTES FAIL` (nejhorší dvojice ~0,5 překryvu, cíl ≤ 1/3) — rozhodnutí uživatele, zda přijmout (`docs/STATUS.md`).
- [x] M4a: aréna, kamera, HUD; celý zápas od titulu po výsledek (`docs/STATUS.md`).
- [ ] M4b: zvuk, hudba z audio modelu (jen při OK licenci), zkouška gamepadu; ověření `full_match.json` (`docs/IMPLEMENTATION.md`).
- [ ] M5: druhá postava, vyvážení výher 45–55 %, balíček, zahrání (`docs/IMPLEMENTATION.md`).

## Údržba

Po milníku odškrtni hotové, doplň nové a oprav datum. Podrobnosti patří do plánů, tady je jen výtah.
