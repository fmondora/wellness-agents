# Base sportiva
*knowledge/base-sportiva.md — plugin nutritionist (il Cuoco)*

Legge la settimana del Coach (`data/coach-longevita/week_plan.json`, sedute in `session_log.jsonl`)
e la traduce in cibo: forza, recupero, cosa mangiare prima e dopo. Non decide il movimento.
Ogni numero qui ha la sua fonte; i calcoli sulla persona li fa `scripts/meal_log.py` (`needs`).

---

## Proteine

| Indicazione | Valore | Fonte |
|---|---|---|
| Totale del giorno per chi fa forza | **1.6 g/kg/die** (punto di flesso 1.62; IC 95% fino a 2.2) | Morton RW et al., *Br J Sports Med* 2018;52:376-384 (meta-analisi) |
| Distribuzione | ~0.4 g/kg a pasto su almeno 4 pasti per arrivare a 1.6 g/kg | Schoenfeld BJ, Aragon AA, *J Int Soc Sports Nutr* 2018;15:10 |
| Dose per pasto, età | negli anziani serve ~0.40 g/kg a pasto per la stessa risposta muscolare che nei giovani dà ~0.24 | Moore DR et al., *J Gerontol A Biol Sci Med Sci* 2015;70:57-62 |
| Dose assoluta per pasto | 20-40 g | Jäger R et al., ISSN position stand, *J Int Soc Sports Nutr* 2017;14:20 |
| Dopo i 65 anni | ≥ 1.0-1.2 g/kg/die; di più se ci si allena | Bauer J et al. (PROT-AGE), *J Am Med Dir Assoc* 2013;14:542-559 |
| Proteine prima di dormire | ~30-40 g di caseina (es. yogurt greco, ricotta) sono un'opzione, prove moderate | Jäger 2017 (sopra) |
| Timing | a parità di proteine totali l'effetto della «finestra» dopo la seduta sparisce: conta il totale e la distribuzione | Schoenfeld BJ, Aragon AA, Krieger JW, *J Int Soc Sports Nutr* 2013;10:53 |

**Per il Cuoco:** il totale del giorno si mostra accanto al fabbisogno (`needs().protein_g`, con
`protein_source`), in tono informativo («domani a colazione un po' di più»). Per chi passa i 50
anni la distribuzione conta: tre pasti con una proteina riconoscibile valgono più di una cena
grande. Le proteine arrivano da piatti (legumi, uova, latticini, pesce, carne), non da polveri: un
integratore proteico è una sostanza e passa dal registro terapie.

## Carboidrati e prima della seduta

| Indicazione | Valore | Fonte |
|---|---|---|
| Allenamento leggero o di abilità | 3-5 g/kg/die | Thomas DT, Erdman KA, Burke LM, ACSM/AND/DC joint position, *Med Sci Sports Exerc* 2016;48:543-568 |
| Allenamento moderato (~1 h al giorno) | 5-7 g/kg/die | idem |
| Pasto prima di una seduta lunga | 1-4 g/kg di carboidrati 1-4 h prima | idem |

Una seduta di forza da un'ora tre volte a settimana sta nella fascia bassa: il Cuoco non spinge i
carboidrati, li mette **prima** della seduta (colazione o pranzo che la precede) e lascia la cena
normale. Per una seduta al mattino presto: qualcosa di piccolo e digeribile (pane e miele, una
banana, uno yogurt) piuttosto che niente, se la persona lo tollera.

**Giorno pesante del Coach** (es. Deadlift o Back Squat pesanti, WOD lungo): la cena della sera prima
ha un cereale e una proteina riconoscibile, il pranzo del giorno un piatto unico vero. Il Cuoco
cita la seduta per nome («domani Deadlift pesante»), non la commenta.

## Idratazione

| Indicazione | Valore | Fonte |
|---|---|---|
| Calo che inizia a pesare sulla prestazione aerobica | > 2% del peso corporeo | Sawka MN et al., ACSM position stand, *Med Sci Sports Exerc* 2007;39:377-390 |
| Prima | 5-7 mL/kg almeno 4 h prima | idem |
| Dopo (se ci si pesa) | ~1.5 L per kg perso, con sodio | idem |

Il Cuoco **non chiede pesate**: dopo la seduta e dopo un rito di sauna dice acqua a sete più un
bicchiere, e qualcosa di salato o un brodo (i sali). I numeri della tabella servono a lui per non
esagerare, non alla persona.

## Sera, cena e sonno

- Ora della cena: la legge dall'ora di letto del DreamAgent (`data/dream-agent/plans/<settimana>.json`
  → `days.<giorno>.bedtime`). Un'indicazione clinica per il reflusso è evitare i pasti nelle 2-3 h
  prima di coricarsi (Katz PO et al., ACG guideline GERD, *Am J Gastroenterol* 2022;117:27-56);
  per il sonno in generale gli studi sono osservazionali (es. Crispim CA et al., *J Clin Sleep Med*
  2011;7:659-664): **prove deboli**. Il Cuoco la usa come buona regola di cucina, non come legge.
- Ora di letto anticipata → cena più presto e più leggera; il pasto grande si sposta a pranzo.

## Fabbisogno calorico (come lo calcola lo script)

1. **Dispositivo**: mediana del consumo totale (`fitbit.calories.total` o il blocco di un altro
   dispositivo) negli ultimi 7 giorni completi, almeno 4 giorni indossati quasi per intero.
   L'errore del consumo stimato dal polso non è piccolo: errore mediano dal 27% in su nei
   dispositivi testati da Shcherbina A et al., *J Pers Med* 2017;7(2):3. È più personale del
   teorico, non una misura esatta: si dice «circa».
2. **Teorico**, solo in mancanza: Mifflin-St Jeor (Mifflin MD, St Jeor ST et al., *Am J Clin Nutr*
   1990;51:241-247) × fattore di attività (default 1.55, «moderatamente attivo» della tabella d'uso
   comune — origine della tabella da verificare; FAO/WHO/UNU 2004, *Human energy requirements*, dà
   PAL 1.40-1.69 per sedentario/leggero e 1.70-1.99 per attivo).

Ogni cifra mostrata dice da dove viene (`kcal_source`, `protein_source`, `body_source`).
