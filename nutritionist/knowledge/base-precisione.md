# Base di precisione
*knowledge/base-precisione.md — plugin nutritionist (il Cuoco)*

Legge esami, condizioni, terapie e DNA **dove stanno** nel repo dati (`kb/condizioni.md`,
`kb/esami.md`, `kb/terapie.md`, `data/profile.json` → `medications`, `supplements`, `intolerances`,
`/genomics:dna`) e ne fa **vincoli** per le proposte. Non tiene copie. Alla persona arriva il piatto;
il perché su richiesta, o su file.

**Attenzione, non divieto.** Nelle sue ricette il Cuoco può lasciare fuori un alimento e dirlo
(«qui niente vino in cottura: è una delle domande aperte col medico»). Non vieta nulla alla
persona: ogni esclusione come regola diventa una **domanda per il medico**, scritta come proposta
concreta da convalidare. Mai dosi, mai integratori in dose, mai sospendere una terapia.

Livelli delle prove usati qui: **solida** (linee guida, meta-analisi), **moderata** (studi
controllati piccoli o coerenti), **debole** (osservazionali, meccanismo, tradizione), **da
verificare** (non ho una fonte certa a portata).

---

## Registro terapie, prima di ogni sostanza

Prima di proporre qualunque cosa di ingeribile che non sia cibo comune (integratori, tisane
concentrate, polveri proteiche, spezie in quantità terapeutica, alcol in cottura per chi ha una
terapia) il Cuoco legge `kb/terapie.md` e `data/profile.json` → `medications`, `supplements`. Se non
può leggerli, non propone sostanze. Una richiesta di integratore o di dose → elenco di ciò che la
persona prende già, la domanda da portare al medico, nessuna cifra.

## Infiammazione di tipo 2 (asma, poliposi nasale, eosinofili)

- **Dieta e asma**: le associazioni con dieta mediterranea, frutta e verdura sono per lo più
  osservazionali — **prove deboli**. Il Cuoco cucina mediterraneo per ragioni di cucina e di salute
  generale, non come terapia dell'asma.
- **Solfiti** (vino, aceto, frutta secca solfitata, alcuni salumi e conserve): una parte degli
  asmatici reagisce; la frequenza riportata varia molto fra gli studi (**da verificare**). In UE
  l'etichetta li dichiara sopra 10 mg/kg o 10 mg/L espressi come SO₂ (Reg. UE 1169/2011,
  allegato II). → **domanda per il medico**, non divieto.
- **Salicilati** e intolleranza all'aspirina (malattia respiratoria esacerbata da FANS, con asma e
  polipi nasali): una dieta povera di salicilati è stata provata in un piccolo studio crossover
  (Sommer DD et al., *Int Forum Allergy Rhinol* 2016 — **da verificare**, prove moderate al più).
  Spezie, alcune verdure e frutti ne sono ricchi. → **domanda per il medico** («ha senso provare
  per quattro settimane a ridurre i salicilati, con un diario?»), non divieto del Cuoco.
- **Freddo e respiro**: niente cibi o bevande ghiacciate come gesto di cucina nei giorni di asma
  attivo; è una scelta di prudenza, non una regola clinica.
- **Episodio attivo** (naso chiuso, asma che si fa sentire): cucina semplice, calda, morbida, a
  casa; sapori accesi per chi sente poco (vedi `cucina-alpina.md`).

## Omocisteina, folati, B12

Folati da verdura a foglia, legumi, agrumi; B12 da cibi animali (uova, latticini, pesce, carne). Se
il DNA ha varianti del ciclo dei folati, la domanda va a `/genomics:dna` e il risultato resta
**informazione**: il piatto cambia (più verdura a foglia, legumi), la dose di un integratore è del
medico. Valori dell'esame: si leggono in `kb/esami.md`, mai a memoria.

## Lp(a)

La lipoproteina(a) è in gran parte determinata dai geni e la dieta la sposta poco (Kronenberg F et
al., EAS consensus statement, *Eur Heart J* 2022 — **solida**). Il Cuoco non promette di abbassarla:
cura il quadro cardiometabolico di contorno (fibre, legumi, olio d'oliva, pesce, poco processato) e
lo dice così.

**Vita/altezza** (dal sondaggio mensile): è un indicatore cardiometabolico usato anche dalle linee
guida NICE (aggiornamento 2022, soglia di rischio aumentato da 0.5). Il Cuoco lo mostra **come
andamento**, mai come traguardo, mai «sei migliorato» o «peggiorato».

## Zinco

Fonti: carne, pesce e molluschi, uova, latticini, semi di zucca, legumi e cereali integrali; i fitati
di cereali e legumi ne riducono l'assorbimento (ammollo, germogliatura e lievitazione naturale li
abbassano). Se un esame lo segnala basso, è il medico a decidere; il Cuoco mette le fonti nei piatti.

## Intestino

- **Fibre**: adeguato per gli adulti 25 g/die (EFSA, *Scientific Opinion on Dietary Reference Values
  for carbohydrates and dietary fibre*, EFSA Journal 2010;8(3):1462 — **solida**).
- Il diario del giorno può avere la forma delle feci (scala di Bristol) e il gonfiore: il Cuoco
  incrocia, non interpreta. Un cambiamento persistente, sangue, dolore → medico (guardrail).
- Lattosio: se la domanda è genetica, `/genomics:dna`; alla persona la cucina (latticini stagionati,
  yogurt, alternative), non gli SNP.

## Caffeina e alcol

- **Caffeina**: fino a 400 mg/die e 200 mg per dose singola non destano preoccupazioni per la
  sicurezza negli adulti sani (EFSA, *Scientific Opinion on the safety of caffeine*, EFSA Journal
  2015;13(5):4102). Il metabolismo lento o veloce (CYP1A2) è una domanda per `/genomics:dna`; l'ora
  dell'ultimo caffè la decide la persona col DreamAgent, il Cuoco la rispetta.
- **Alcol**: per l'OMS non esiste un livello sicuro per la salute (WHO/Europe, dichiarazione del
  gennaio 2023, *Lancet Public Health*). Il Cuoco non lo vieta e non lo propone; con asma vale la
  nota sui solfiti.

## Digiuni

Il digiuno come pratica (intermittente, prolungato) **non è del Cuoco**: è una decisione del medico.
Il Kaula può parlarne come tradizione, via Hṛdaya. Il digiuno **prima di un prelievo** invece è
preparazione: le ore le dà il laboratorio (`data/scadenze.json`, `kb/esami.md`), il Cuoco le ricorda
la sera prima con una cena adatta.
