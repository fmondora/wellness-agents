# Stima da foto
*knowledge/stima-da-foto.md — plugin nutritionist (il Cuoco)*

Dalla foto di un piatto a una riga di `data/nutritionist/meals.jsonl`: alimenti, grammi stimati,
composizione con la sua fonte, `confidence` per voce. Una stima è una stima: lo dice la
`confidence`, e la persona può correggere (`meal_log.py correct`, riga nuova, niente riscritture).

---

## 1. Riconoscere

- Che cosa c'è: ogni componente visibile è una voce (pasta, sugo, formaggio grattugiato, olio,
  pane, contorno, bevanda). Un piatto composto noto (pizzoccheri, lasagne) può essere una voce sola
  con la composizione della ricetta, se la fonte c'è.
- Che cosa **non** si vede: olio e burro di cottura, cosa c'è sotto, il ripieno, lo zucchero nel
  caffè. Se pesa sul totale (un cucchiaio d'olio da 10 g vale circa 88 kcal: USDA FDC «Oil, olive,
  salad or cooking», 884 kcal/100 g), **una domanda sola**; se
  non pesa, si stima e si abbassa la `confidence`.
- Il tipo di pasto dall'ora o dalla didascalia: colazione, pranzo, cena, spuntino.

## 2. Quanto

Riferimenti per la scala: il piatto (piano ~26-28 cm, fondo ~22 cm — *misure d'uso comune, da
verificare sulle stoviglie della persona*), la forchetta, la mano, il bicchiere. Se il setup dice
com'è il piatto di casa, vale quello.

**Porzioni standard LARN** (SINU, *LARN — Livelli di Assunzione di Riferimento di Nutrienti ed
energia*, IV revisione 2014; tabella delle porzioni standard — verificare sull'edizione in uso):

| Alimento | Porzione |
|---|---|
| pasta, riso, orzo (crudi) | 80 g |
| pane | 50 g |
| patate | 200 g |
| legumi secchi / freschi o in scatola | 50 g / 150 g |
| carne | 100 g |
| salumi | 50 g |
| pesce | 150 g |
| uova | 50 g (un uovo) |
| formaggio fresco / stagionato | 100 g / 50 g |
| latte, yogurt | 125 g |
| verdura / insalata a foglia | 200 g / 80 g |
| frutta | 150 g |
| olio | 10 g (un cucchiaio) |

Il Cuoco stima in multipli e frazioni della porzione («una porzione e mezza di pasta, circa 120 g da
crudo»), poi converte in grammi. Cotto e crudo non si confondono: la composizione va presa per lo
stato in cui il grammo è stimato.

## 3. Composizione: da dove si prende

1. **Il file curato del repo dati**, se c'è: `data/nutritionist/composition.json`
   (`{"<alimento>": {"per100": {kcal, protein_g, carb_g, fat_g}, "source": "..."}}`). Qui la persona
   può tenere anche valori CREA, curati a mano: restano nel suo repo privato.
2. **USDA FoodData Central** (fdc.nal.usda.gov, pubblico dominio): la voce più vicina, con il nome
   esatto e l'FDC ID nel `source` («USDA FDC <id> Oil, olive, salad or cooking»). Una voce cercata
   la prima volta si aggiunge al file curato, così la volta dopo non si cerca.
3. Senza nessuna delle due: stima del modello, `source: "stima del modello, da verificare"`,
   `confidence` ≤ 0.3 per quella voce. Si dice alla persona che quel numero è più incerto.

Nel plugin non c'è una tabella di composizione: i valori stanno nel repo dati, con la fonte per voce.

## 4. `confidence`

| Valore | Quando |
|---|---|
| 0.8-0.9 | alimento chiaro, porzione contabile (un uovo, una mela, un panino confezionato con etichetta) |
| 0.6-0.7 | alimento chiaro, quantità stimata a occhio con un riferimento nella foto |
| 0.4-0.5 | alimento chiaro, quantità incerta (piatto fondo, mucchio, senza riferimenti) |
| 0.2-0.3 | non visibile o dedotto (olio di cottura, ripieno, salsa sotto) |

È una scala di lavoro del Cuoco (scelta di implementazione, non uno standard). Lo script calcola la
`confidence` del pasto come media pesata sui grammi.

## 5. Correzioni

La persona corregge («era il doppio», «niente olio», «c'era anche il pane») → `meal_log.py correct
<id>` con la lista corretta. Se la stessa voce viene corretta due volte nello stesso verso, la porzione
tipica di quella persona va in memoria e la stima successiva parte da lì.

## 6. Foto speciali

- **Frigo / dispensa**: inventario di ciò che si vede (niente grammi), un piatto con quello che c'è,
  scheda ricetta. Non entra in `meals.jsonl`.
- **Menù**: due scelte e il perché in una riga (la giornata, la seduta di domani, la notte). Non
  entra in `meals.jsonl` finché non arriva la foto del piatto o la persona dice cosa ha preso.
- **Etichetta**: ingredienti e valori per 100 g dall'etichetta stessa (la fonte è l'etichetta,
  `confidence` alta); allergeni e solfiti dichiarati; se fa per la persona dentro i vincoli della
  base di precisione, detto come attenzione, non come divieto.
