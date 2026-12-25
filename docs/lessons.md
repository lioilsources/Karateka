# Poučení z cizího projektu (Grinmoon)

Shrnuto vlastními slovy z reportu, který je jen lokálně v `reference/` (necommitovat).
Grinmoon je hotová 3D bojovka ve stylu kresby od 54 agentů za jednu noc. Bereme jen postup, ne assety.

## 12 chyb z prvního hratelného buildu a jak se opravily

Build 1 hrál nezávislý agent jako nový hráč. V Build 2 bylo 11 chyb pryč a 1 zlepšená.

1. **Kop končí ve vzduchu před soupeřem.** Úder má dokročit, aby noha dosáhla. Dosah měřit skriptem.
2. **Zbraň prolétá soupeřem na krátkou vzdálenost.** Zblízka jiná, kratší varianta úderu.
3. **Úkrok do hloubky trhne celou scénou.** Svět stojí, kamera dojede plynule.
4. **Ruce nedrží zbraň v okamžiku zásahu.** Kontrolovat úchop v klíčovém snímku.
5. **Aréna zakrývá bojovníky.** Co stojí mezi kamerou a bojovníky, zprůhlednit nebo skrýt.
6. **Chvat se soupeře nedotkne.** Chvat musí mít skutečný kontakt v animaci i v kolizi.
7. **Blok vypadá jako postoj.** Každá postava má vlastní čitelný blok.
8. **Obličej působí jako lebka.** Obličej překreslit a kontrolovat na vzdálenost boje.
9. **Stopa zbraně vypadá jako rovné prkno.** Stopa sleduje oblouk pohybu.
10. **Popisky kláves malé a hráč dostane ránu hned.** Větší ovládací prvky a na nejnižší obtížnosti pár sekund klidu.
11. **Barva oblečení splývá s kůží.** Kontrast oblečení a kůže.
12. **Vítěz je schovaný.** Vítěz celý v záběru, otočený ke kameře.

## Co zůstalo špatně i ve finále

- Asi 15 % rychlých úderů není čitelných jako jedna silueta zblízka.
- Zásah vypadá hůř než úder; tělo ve vzduchu někdy letí jako hadrová panenka a visí déle, než dovolí tíha.
- Efekt zásahu nebo široká postava na chvíli zakryje, kdo dostal ránu.
- Dvě štíhlé postavy blízko sebe splynou v jednu hromadu.
- Ne všechny postavy mají stejný počet vstupů a vítězných animací; poražený se otáčí zády.
- Krátké zamrznutí úvodní obrazovky a čekání před prvním zápasem.
- Lehký bot proti hráči, který jen ustupuje, útočí příliš málo.
- Skoro všechno testovaly programy; zvuk, gamepad a hra dvou lidí neověřeny. Výkon na cílovém stroji neměřen.

## Postup, který fungoval

- **Úder:** nejdřív obrázek klíčové pózy, pak video, které tou pózou projde v plné rychlosti (6 pokusů, vybrat nejlepší),
  převod videa na skeleton, ruční doladění v Blenderu (napnuté paže, větší zbraň), import do hry.
- Měřit klouby v každém klipu: dříve tisíce překročení mezí, na konci žádný zlomený kloub.
- Silueta: všechny údery jedné postavy v okamžiku zásahu vedle sebe jako černé tvary; žádné dvě stejné.
- Vision model jako hodnotitel pomáhá, ale není neomylný (14 z 18 správně). Rozhoduje měření a člověk.
- Bot proti botovi celé noci, sčítat chyby a pády. Vyrovnanost postav kolem 50 % výher.
- Zásah je událost: krátké zastavení obrazu, ohnutí zasaženého kolem úderu, efekt, zvuk.
- Kamera o 15–20 % dál, než se zdá; svět stojí, kamera dojíždí.

## Pořadí prací

1. Pravidla boje na kvádrech, ještě bez postav (pohyb, blok, zásah, kolo).
2. Jedna postava v projektu se zástupnou zbraní; první pohyby (postoj, chůze, úkrok, úder).
3. Styl a obličeje; potom aréna.
4. Zásahy, efekty, obrazovky, zvuk.
5. Údery přes postup obrázek → video → skeleton → Blender, kontrola siluet a kloubů.
6. Cizí tester hraje build a píše chyby; opravit; opakovat.

## Kolik to stálo

14,26 mld. tokenů, z toho 97,6 % opakované čtení z cache. 91,9 h pronajatých GPU. My generujeme jen lokálně a zdarma,
proto rozsah 1 postava, 1 aréna, 8 úderů.
