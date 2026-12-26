# Mein Simulator besteht alle Tests: Was sagt das? – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-simulator-pruefen-demo.streamlit.app/)**

Teil der Linie „Ereignisdiskrete Simulation“ in der „Konzepte“-Reihe für die Website „Sebastian Hanisch – Operations Research und Machine Learning“, als Folge von „Gleichzeitige Ereignisse“. **Was sagt ein grünes Prüfergebnis?** Nur etwas über (a) die Situationen, die die Eingaben erzeugt haben, und (b) die Eigenschaften, auf die eine Prüfung schaut. Und (c): Eine Prüfung selbst kann falsch sein oder Lücken haben. Die Demo zeigt alle drei Fälle an einem kleinen Umschlaghof: Gate mit Spuren und Vorrang für Eilige, endlicher Puffer mit Blockieren, ein Kran, der ausfällt.

„Gleichzeitige Ereignisse“ zeigt, dass Reihenfolge und Zahlendarstellung Ergebnisse ändern können; hier ist die Frage, was Prüfungen davon sehen. Verwandt: [M/M/1 – ein Gate, ein Schalter](https://github.com/sebastian-hanisch/mm1-queue-demo) prüft eine Ereignisliste an einem Server mit Handrechnung, Little und Lindley (dort ist das Prüfen Methodik, nicht Thema); [Paarweises Testen](https://github.com/sebastian-hanisch/paarweises-testen-demo) baut Testpläne, die alle Wertepaare abdecken; [Markov-Warteschlangen](https://github.com/sebastian-hanisch/markov-queue-demo) berichtet einen Fall, in dem Formel, Simulation und Test dieselbe falsche Definition teilten. Geprüft wird hier nur, ob ein Programm zu seiner Beschreibung passt (**Verifikation**), nicht, ob die Beschreibung zur Wirklichkeit passt (**Validierung**).

## Warum dieses Problem

**Alles grün, und fünf Situationen kamen in den Zufallseingaben nie vor.** Mit 150 Eingaben mit feinen Zeiten (Zufalls-Seed 7) bestehen Handfälle, Ablaufprüfer, Prüfbeziehungen, die zweite Umsetzung und die Plausibilität; in diesen 150 Eingaben kommen von 19 Situationen aus den Regeln fünf nie vor: vier Gleichstände (zwei Spuren enden zugleich, Kran und Spur enden zugleich, Ankunft zugleich mit einem Ende, Ausfall genau am Arbeitsende) und eine aufgebrauchte Ausfallliste. Eine davon (Ankunft zugleich mit einem Ende) steckt in den Handfällen; die anderen vier kommen auch dort nicht vor. **Die Liste der 19 Situationen entstand nachträglich:** Wer sie schrieb, kannte die Liste der eingebauten Fehler.

## Modell

**Alle Anlagenwerte sind Annahmen**, an keinem Betrieb gemessen. Lkw fahren durch ein Gate mit 1 bis 3 Spuren (Eilige vor Normalen, nicht unterbrechend), warten gegebenenfalls auf einem von K Pufferplätzen (in den erzeugten Eingaben K = 0, 1, 3 oder 50; ist keiner frei, blockiert der Lkw seine Spur) und werden an einem Kran bedient, in der Reihenfolge, in der sie das Gate verlassen. Die Ausfalluhr des Krans zählt nur Arbeitszeit; nach der Reparatur wird die Arbeit fortgesetzt. Alle Zeiten sind ganze Ticks; **Vorrangregel:** (Zeit, Rang: Kran fertig, Gate-Ende nach Spurnummer, Ankunft nach Lkw-Nummer), belegt wird nach allen Ereignissen eines Zeitpunkts, die kleinste Spurnummer zuerst. Die Formeln (Ausfalluhr, Eigenschaften, Rekursion für eine Spur) stehen im 📐-Expander der App.

| Regler | Bereich | Standard |
|---|---|---|
| Zahl der Eingaben | 4 Handfälle, 10, 50, 150, 500 | 150 |
| Eingabeart | feine Ticks (0,000001 min) oder ganze Minuten | feine Ticks |
| Länge der Ausfallliste | voll (80 Einträge) oder 2 Einträge | voll |
| Lesart der offenen Stellen | Referenz, Lesart A, Lesart B | Referenz |
| Prüfarten | Handfälle, Ablaufprüfer, Spurnummern-Regeln, Formel-Spezialfälle, Prüfbeziehungen, zweite Umsetzung, Plausibilität | alle außer Spurnummern-Regeln und Formeln |
| Eingebauter Fehler | keiner, f01 bis f24 (höchstens eine Regel ist ersetzt, auch nicht zusammen mit einer Lesart) | keiner |
| Zufalls-Seed | 0 bis 999 | 7 |

Bei den vier Handfällen sind Eingabeart, Ausfallliste und Zufalls-Seed ausgeblendet. Jede erzeugte Eingabe hat 60 Lkw; in etwa drei von vier gibt es eine Ausfallliste.

## Die Beschreibung hatte Lücken

Nach der ersten Beschreibung (**Fassung 1**, in der App im Wortlaut) schrieb ein zweiter Entwickler eine eigene Umsetzung und nannte **11 unklare Stellen**, darunter einen verunglückten Satz zu gleichzeitigen Ereignissen und die ungeregelte Zahlendarstellung. **Fassung 2** entscheidet sie; danach rechnet die Demo, und die Ausgabe nennt zusätzlich die Gate-Spur. Unter zwei dieser Stellen geben **zwei Lesarten verschiedene Ergebnisse**:

* **Lesart A** (Wer ist „am längsten blockiert“, wenn zwei Lkw zugleich zu blockieren beginnen?): kleinere Lkw-Nummer statt kleinere Spurnummer.
* **Lesart B** (Reihenfolge am Kran, wenn zwei Lkw zum selben Zeitpunkt das Gate verlassen): Eiliger zuerst in den Puffer. Ob Lesart B noch zum Wortlaut passt, lässt sich bestreiten, denn Fassung 1 behandelt gleichzeitige Gate-Enden nach Spurnummer.

Die Stellen hatte der zweite Entwickler vorab benannt; die Lesarten wurden nachträglich gebaut, von jemandem, der die Fehlerliste kannte. Zu seiner zweiten Stelle nannte er als Beispiel einen nachrückenden und einen im selben Zeitpunkt fertigen Lkw, die zugleich in den Puffer kämen. Das **kann nicht eintreten**: Solange jemand blockiert, ist der Puffer nach dem Nachrücken wieder voll. Offen bleibt die Stelle für zwei gleichzeitige Gate-Enden.

## Methodik

* **Referenzsimulator** (`spr_simulator.py`): Ereignisliste in ganzen Ticks, jede Regel eine Funktion. Lesarten und Fehler ersetzen genau eine Funktion, ohne Verzweigung im Ablauf.
* **Prüfarten** (`spr_pruefungen.py`): vier von Hand gerechnete Handfälle; ein **Ablaufprüfer** mit 11 Eigenschaften (je mit dem Satz der Beschreibung), der Ausfälle und Kennzahlen selbst nachrechnet; drei **Spurnummern-Regeln**; sechs **Formel-Spezialfälle** (M/M/3, Cobham, M/G/1 mit Ausfällen, Tandem, Takt ohne Puffer) mit Bandbreite; sieben **Prüfbeziehungen** mit ihren Voraussetzungen; der Vergleich mit der **zweiten Umsetzung** (Zeiten, Spuren, Kennzahlen, ohne Toleranz); reine **Plausibilität**. Alle außer Spurnummern-Regeln und Vergleich sehen die Spur nicht an.
* **Situationen** (`spr_situationen.py`): 19 Merkmale, gezählt am Lauf des Referenzprogramms über einen Beobachter, der den Ablauf nicht ändert. Zähleinheit: Eingaben, in denen die Situation mindestens einmal vorkommt.
* **Zufall:** SplitMix64, je Eingabe und Zweck ein eigener Strom; `spr_rng.py` ist die unveränderte Vorlage, `spr_zufall.py` rechnet dieselben Zahlen mit numpy (gleichverteilt bitgleich, Logarithmus höchstens 1 ulp).
* **Vorgerechnet** (`generate_precomputed.py` → `precomputed_sweep.json`): die Häufigkeiten zur falschen Prüfbeziehung und die Matrix eingebauter Fehler mal Prüfart. **Nachmessung** (`tools/nachmessung.py` → `tools/nachmessung.json`): Voreinstellungen, Lesarten, Formel-Bänder, Rechenzeiten.

## Befunde (gemessen)

Soweit nichts anderes steht: 150 Eingaben je Art, Zufalls-Seed 7, volle Ausfallliste. Spalte „Test“: Funktion in `tests/test_claims.py`.

| Frage | Befund | Test |
|---|---|---|
| Was erzeugen die Eingaben? | Vier Handfälle: 8 von 19 Situationen. Feine Ticks: 14 von 19; die vier Gleichstände kommen in 0 Eingaben vor. Ganze Minuten: 18 von 19; die vier Gleichstände in 103 / 150 / 150 / 116 Eingaben. | `test_situationen_je_spalte` |
| Welche Situation erreicht keine Familie mit voller Liste? | „Ausfallliste aufgebraucht, danach ein weiterer Kranbeginn“: in 0 von 304 Eingaben (4 + 150 + 150). Warum: 80 Einträge reichen im Mittel für 960 min (fein) bzw. 440 min (ganze Minuten) Kranarbeit, 60 Lkw bringen im Mittel 96 bzw. 120 min. | `test_ausfallliste` |
| Helfen mehr Eingaben? | Mit 500 statt 150 Eingaben bleiben in beiden Arten dieselben Situationen aus; die letzte neue kommt bei 150 und bei 500 Eingaben jeweils schon mit der 4. Eingabe. | `test_mehr_eingaben` |
| Liste auf 2 Einträge gekürzt | Erreicht in 116 von 150 Eingaben (beide Arten), also in jeder der 116 Eingaben mit Ausfallliste; der Ablaufprüfer meldet am Referenzprogramm weiter nichts. Kürzen hat auch einen Preis: „2 oder mehr Ausfälle in einer Arbeit“ kommt statt in 65 nur noch in 11 (fein) bzw. statt in 46 in 5 Eingaben (ganze Minuten) vor. | `test_ausfallliste` |
| Zwei Lesarten | Mit feinen Ticks weichen beide in 0 von 150 Eingaben ab, mit ganzen Minuten Lesart A in 67, Lesart B in 26. Handfälle, Ablaufprüfer, Prüfbeziehungen, Plausibilität und die Formel-Spezialfälle melden bei beiden nichts; die zweite Umsetzung meldet genau die abweichenden Eingaben, weil ihr Autor an diesen Stellen wie die Referenz entschieden hat. | `test_lesarten` |
| Eine Prüfung, die am richtigen Programm anschlägt | „Kürzere Zeiten machen keinen Lkw später fertig“: Handbeispiel mit zwei Lkw und einem Ausfall: erster Kranauftrag 3 → 2 min, Kranenden 9 und 14 → 3 und **19** min. Auf je 2 000 Eingaben (Zufalls-Seed 100, auf eine Spur und eine Klasse umgeformt, jede Dauer mit Wahrscheinlichkeit 0,3 halbiert (abgerundet, mindestens 1 Tick; eine 1 bleibt 1), 1 468 mit Ausfallliste): mit Ausfällen 284 (fein) bzw. 135 (ganze Minuten), zusammen 419 von 4 000; ohne Ausfälle 0 von 4 000. | `test_falsche_beziehung` |
| „Ein Pufferplatz mehr macht keinen Lkw später fertig“ (eine Spur, eine Klasse) | 0 Verstöße in 4 000 mit und in 4 000 ohne Ausfälle. Beides folgt aus einer Rekursion aus Maximum und Summe (📐 in der App; eigene elementare Herleitung, nicht von außen gegengelesen; `test_oracle_simulator_pruefen.py` vergleicht die Rekursion mit dem Simulator). | `test_falsche_beziehung` |
| Formel-Spezialfälle | Am Referenzprogramm liegen alle sechs im Band; mit 20 weiteren Formel-Seeds gab es keine Meldung (0 von 120). | `test_formeln` |

**Gleitkomma:** Die Demo rechnet in ganzen Ticks. Mit Gleitkommazahlen können rechnerisch gleichzeitige Ereignisse auseinanderfallen; was daran hängt, behandelt „Gleichzeitige Ereignisse“.

## Auch die Prüfung hatte eine Lücke

Die Eigenschaft I9 des Ablaufprüfers verglich zuerst nur die **blockierten** Lkw untereinander. Ein Gegenleser ohne Kenntnis der Fehlerliste fand von Hand eine falsche Ausgabe, die damit, mit den übrigen Eigenschaften und mit den drei Spurnummern-Regeln besteht: Bei 2 Spuren ohne Puffer, Lkw (Ankunft, Gate, Kran) (0, 1, 10), (0, 2, 1), (0, 10, 1), nimmt der gerade fertige Lkw 2 dem länger blockierten Lkw 1 den Kran weg. Er selbst war nie blockiert. I9 vergleicht jetzt **alle** Lkw. Auf 16 200 Ausgaben (Referenz, beide Lesarten und die eingebauten Fehler, je 600 Läufe: 150 Eingaben je Art mit voller und mit gekürzter Liste; Eingaben ohne Liste kommen dabei doppelt vor) meldet der Ablaufprüfer mit alter und neuer I9 bei denselben Ausgaben; die Zahlen dieser Seite ändert das also nicht (`test_i9_luecke`).

## Absichtlich eingebaute Fehler

**Die Fehler sind Lehrstoff dieser Seite.** Die Zählungen gelten nur für diese Liste und sind keine Trefferquoten. Die Liste ist kein Prüfverfahren dieser oder anderer Demos; die Demo erzeugt selbst keine Fehler.

Die Liste (`spr_fehler.py`, 24 Einträge, jeder ersetzt genau eine Funktion) steht in der App mit Beschreibung, Stelle und Bedingung, unter der der Fehler überhaupt wirken kann; dazu die Matrix Fehler mal Prüfart mit drei Zuständen je Zelle: **nicht erreicht** (Ausgabe wie die Referenz bei allen Eingaben, mit denen die Prüfart das Programm aufruft), **erreicht, nicht bemerkt**, **bemerkt**. Für 150 Eingaben je Art und Zufalls-Seed 7 (`test_drei_faelle`, `test_f02_kuerzen`):

* **Gesehen, nicht bemerkt:** f09 (gleichzeitig fertige Spuren in der Reihenfolge des Einplanens) ändert mit ganzen Minuten 98 Eingaben; der Ablaufprüfer sieht diese Läufe und meldet nichts. f16 (am längsten freie Spur zuerst) ändert bei feinen Ticks 86 Eingaben, alle nur in der Spurnummer; mit ganzen Minuten ändern sich in 61 von 70 abweichenden Eingaben auch Zeiten, und auch dort meldet der Ablaufprüfer nichts. Beide betreffen, welche Spur wann handelt; darauf schaut keine Eigenschaft des Ablaufprüfers. Die Spurnummern-Regeln melden f09 und f16 in jeder abweichenden Eingabe; sie wurden dafür geschrieben.
* **Nie erreicht:** f22 (die Ausfallliste beginnt von vorn) ändert mit voller Liste keine Eingabe; mit 2 Einträgen 116 je Art, und der Ablaufprüfer meldet ihn dann in jeder davon.
* **Kürzen ist kein reiner Gewinn:** f02 (crane_down zählt auch nie eingetretene Ausfälle) ändert mit voller Liste je 116 Eingaben, mit 2 Einträgen keine, weil dann in jeder Eingabe mit Liste beide Ausfälle eintreten.
* **Gleichstände:** f01, f03, f09 und f20 ändern mit feinen Ticks nichts; f16 dort nur Spurnummern.

## Vorab festgehaltene Erwartungen und was daraus wurde

Vor dem Bau standen Erwartungen aus einer Messung mit einem anderen Zufallsgenerator fest; hier die Prüfung mit dem Generator der Demo.

| Erwartung | Ergebnis |
|---|---|
| Feine Ticks erzeugen die vier Gleichstands-Situationen nie, ganze Minuten häufig. | Am Zufalls-Seed 7 bestätigt (0 gegen 103 bis 150 Eingaben). „Nie“ gilt nicht allgemein: Unter den 100 Seeds 200–299 hatten die Seeds 269 und 282 je einen Gleichstand in einer Eingabe mit feinen Ticks. |
| Eine Regel erreicht keine Standardfamilie; eine gekürzte Liste erreicht sie in den meisten Eingaben mit Ausfällen. | Bestätigt (116 von 116 Eingaben mit Ausfallliste). |
| Beide Lesarten bestehen alle Prüfarten ohne zweite Umsetzung. | Bestätigt für die Prüfarten, die es damals gab; die später ergänzten Spurnummern-Regeln melden sie. Die Lesarten waren nachträglich gebaut. |
| „Kürzer schadet nie“ kann am richtigen Programm scheitern, wenn Ausfälle an der Arbeitszeit hängen. | Bestätigt (Handbeispiel, 419 von 4 000 Eingaben). |
| Bei 150 feinen Eingaben bleiben dieselben fünf Situationen aus, die aufgebrauchte Liste in beiden Arten. | Bestätigt (Zufalls-Seed 7). |
| Mit der Spur in der Ausgabe und drei Regeln darauf werden beide Lesarten in jeder abweichenden Eingabe gemeldet, ebenso f09 und f16. | Bestätigt. Kein unabhängiger Befund: Die Regeln wurden in Kenntnis dieser Fälle geschrieben. |
| Eine Situationsliste ohne Kenntnis der Fehlerliste, allein aus Fassung 2, enthält die 19 bis auf höchstens drei. | Bestätigt, wenn engere Teilfälle mitzählen: Alle 19 sind enthalten, aber nicht alle wortgleich (Zuordnung von Hand, `tests/test_claims.py`); seine Liste hat 96 Einträge (`tools/situationen_zweiter_pruefer.txt`). |
| Beide Lesarten weichen mit ganzen Minuten in mindestens 10 von 150 Eingaben ab. | Bestätigt (67 und 26). |

Die Liste des zweiten Prüfers ist viel feiner als die 19. Manches daraus kann die Eingabeerzeugung nie liefern, etwa eine leere Lkw-Liste oder eine Einschwingzahl w, die mindestens so groß ist wie die Zahl der Lkw (immer 60 Lkw, w ist 0 oder 5). Außerdem sagen in den 19 zwei Einträge dasselbe: „Blockieren bei K = 0“ und „K = 0: ein blockierter Lkw geht direkt an den Kran“ kommen immer zusammen vor, weil bei K = 0 jeder blockierte Lkw direkt an den Kran geht (`test_s01_und_s05_sagen_dasselbe`).

## Voreinstellungen

Zufalls-Seed 7 stand vor dem ersten Lauf fest und wurde nicht ausgesucht; die Kriterien standen vorher fest und wurden nicht geändert. Gemessen am Seed 7 und an den 100 Seeds 200 bis 299, die vor dem ersten Lauf im Skript standen (`test_presets_am_seed_und_an_anderen_seeds`).

| Voreinstellung | Kriterium | am Seed 7 | erfüllt über Seeds 200–299 |
|---|---|---|---|
| Alles grün | alle gewählten Prüfarten bestehen, genau 14 von 19 Situationen | 14 | 98 von 100 (sonst 15 Situationen) |
| Nur die Handfälle | bestanden, höchstens 10 von 19 | 8 | 100 von 100 (fest, die Handfälle hängen nicht am Seed) |
| Ganze Minuten | bestanden, 18 von 19 | 18 | 100 von 100 |
| Kurze Ausfallliste | Liste aufgebraucht in mehr als der Hälfte, bestanden | 116 von 150; 19 von 19 | 100 von 100 (102 bis 128 Eingaben; 18 oder 19 Situationen) |
| Zwei Lesarten (A, ganze Minuten) | mindestens 10 abweichend, Ablaufprüfer 0 Meldungen, zweite Umsetzung meldet | 67 abweichend | 100 von 100 (52 bis 79) |
| Zwei Lesarten, feine Zeiten | 0 abweichend, bestanden | 0 | 100 von 100 |
| Eingebaut: gesehen, nicht bemerkt (f09, ganze Minuten) | mindestens 10 abweichend, Ablaufprüfer 0 | 98 abweichend | 100 von 100 (79 bis 117) |
| Eingebaut: nie erreicht (f22, ganze Minuten) | volle Liste 0 abweichend, 2 Einträge mindestens die Hälfte | 0 und 116 | 100 von 100 (mit 2 Einträgen 102 bis 128) |

## Wer was geschrieben hat

Beschreibung, erster Simulator, zweite Umsetzung, Prüfungen, Fehlerliste, beide Situationslisten, die Gegenlese und der Code dieser Demo stammen von **KI-Modellen derselben Familie**. Eine unabhängige Prüfung durch Menschen gibt es nicht; gemeinsame blinde Flecken sind wahrscheinlicher als bei Menschen, die unabhängig arbeiten.

* **Zweite Umsetzung** (`spr_zweite.py`): Aufbau (ohne Ereignisliste, exakte Brüche) und Entscheidungen an den offenen Stellen stammen von einem Helfer, der nur Fassung 1 kannte, weder den Simulator noch die Prüfungen noch die Fehler. Die Anpassung an Fassung 2 (Spurnummer in der Ausgabe, ganze Zahlen) geschah **in Kenntnis des ersten Simulators**. Sie ist also nur in Aufbau und Entscheidungen unabhängig entstanden.
* **Fehlerliste:** Der Helfer, der sie schrieb, sah die Beschreibung, den ersten Simulator und eine Sammlung früher gefundener Fehler, aber keine Prüfungen. Die Fehler wurden für diese Demo auf die Funktionen des neuen Simulators übertragen.
* **Prüfungen:** Überarbeitung von Prüfungen, die fertig waren, bevor es die Fehlerliste gab; bei der Überarbeitung war die Liste bekannt. Die Änderung an I9 und die drei Spurnummern-Regeln kamen danach dazu bzw. wurden für bekannte Stellen geschrieben.
* **19 Situationen und zwei Lesarten:** nachträglich, in Kenntnis der Fehlerliste. **96 Situationen und der I9-Fund:** ein Helfer, der nur Fassung 2 (und für die Gegenlese die Eigenschaften als Text) las.

## Ehrliche Grenzen

* „Abweichend“ heißt: anders als die Referenz dieser Seite; bei den Lesarten gab es vor Fassung 2 keine richtige Seite. In der Praxis gibt es keine Referenz, von der man weiß, dass sie stimmt.
* Die Zählungen hängen an Eingabeart, Zahl, Zufalls-Seed und Länge der Ausfallliste; „nie“ gilt für die genannte Familie.
* Die 19 Situationen sind grob. Auch „19 von 19“ heißt nur: nicht widerlegt.
* Der Ablaufprüfer rechnet Ausfälle und Kennzahlen selbst nach und ist damit teilweise eine zweite Rechnung; seine Stärke hier sagt nichts über Ablaufprüfer allgemein.
* Die Zählungen zu eingebauten Fehlern gelten nur für diese Liste.

## Annahmen, Grenzen und bekannte Probleme

Derselbe Text wie im Ausklapper der App:

<!-- annahmen-anfang -->
**Annahmen** (alle Anlagenwerte sind angenommen, an keinem Betrieb gemessen):
* Ein kleiner Umschlaghof: Gate mit 1 bis 3 Spuren und Vorrang für eilige Lkw, davor eine gemeinsame Schlange; dahinter 0, 1, 3 oder
  50 Pufferplätze (volle Plätze blockieren die Gate-Spur) und ein Kran, der nach Arbeitszeit ausfällt und danach fortsetzt.
* **Zeit:** ganze Ticks, 1 Tick = 0,000001 min (feine Ticks) oder 1 min (ganze Minuten). Gerechnet und verglichen wird ohne Toleranz (Ausnahme: die Formel-Spezialfälle vergleichen mit einem Band).
* **Vorrangregel:** (Zeit, Rang der Ereignisart, Nummer). Rang 0 Kran fertig, Rang 1 Gate-Ende nach Spurnummer, Rang 2 Ankunft nach
  Lkw-Nummer; belegt werden freie Spuren erst nach allen Ereignissen eines Zeitpunkts, die kleinste Spurnummer zuerst.
* **Eingaben:** je erzeugter Eingabe 60 Lkw; Spuren 1, 2 oder 3 und Puffer 0, 1, 3 oder 50 gleich wahrscheinlich, Einschwingzahl w 0 oder 5,
  ein Viertel eilig. In etwa drei von vier Eingaben eine Ausfallliste mit 80 Einträgen. Feine Ticks: Zwischenankunft, Gate, Kran,
  Laufzeit bis zum Ausfall und Reparatur exponentiell (Mittel 2; 1,6 mal Spurzahl; 1,6; 12; 3 min). Ganze Minuten: gleichverteilt
  0 bis 3; 1 bis 2 plus Spurzahl; 1 bis 3; 2 bis 9; 1 bis 4 min.
* **Zufall:** SplitMix64, je Eingabe und Zweck ein eigener Strom; beide Eingabearten lesen dieselben Zufallszahlen.

**Grenzen:**
* Geprüft wird nur, ob das Programm zur Beschreibung passt (Verifikation). Ob die Beschreibung zu einem wirklichen Umschlaghof passt
  (Validierung), prüft hier nichts.
* Es gibt kein Rezept „diese Prüfungen reichen“. Ein grünes Ergebnis sagt nur: In den erzeugten Fällen meldet keine der gewählten
  Prüfungen etwas.
* „Nie vorgekommen“ gilt für die genannte Familie (Eingabeart, Zahl, Zufalls-Seed, Länge der Ausfallliste) und je 60 Lkw.
* Die Liste der 19 Situationen ist grob und nicht vollständig. Zwei Einträge (Blockieren bei K = 0 und der direkte Weg an den Kran) kommen
  immer zusammen vor, und drei folgen allein aus der Eingabe: mindestens 2 Spuren, vorhandene Ausfallliste, Einschwingzahl w größer als 0.
* Die Zählungen zu eingebauten Fehlern gelten nur für diese 24 Fehler und für 150 Eingaben je Art mit Zufalls-Seed 7.

**Bekannte Probleme und Unsicherheiten:**
* Beschreibung, erster Simulator, Prüfungen, zweite Umsetzung, Fehlerliste und beide Situationslisten stammen von KI-Modellen
  derselben Familie. Gemeinsame blinde Flecken sind dadurch wahrscheinlicher; eine unabhängige Prüfung durch Menschen gibt es nicht.
* Die Liste der 19 Situationen und die zwei Lesarten entstanden nachträglich, in Kenntnis der Fehlerliste. Die drei Regeln zur
  Spurnummer wurden für genau die Stellen geschrieben, an denen sie dann melden.
* Die Prüfungen dieser Seite sind eine Überarbeitung von Prüfungen, die fertig waren, bevor es die Fehlerliste gab; bei der
  Überarbeitung war die Liste bekannt.
* Die zweite Umsetzung ist nur in Aufbau und Entscheidungen unabhängig entstanden; die Anpassung an Fassung 2 geschah in Kenntnis des
  ersten Simulators.
* Der Ablaufprüfer rechnet Ausfälle und Kennzahlen selbst nach und ist damit teilweise selbst eine zweite Rechnung.
* „Abweichend“ heißt: anders als die Referenz dieser Seite. In der Praxis gibt es keine Referenz, von der man weiß, dass sie stimmt.
<!-- annahmen-ende -->

## Verifikation

* **Einheiten** an Mini-Instanzen von Hand (`tests/test_simulator.py`), je Situation eine Eingabe, die sie erzeugt, und eine, die sie nicht erzeugt (`tests/test_situationen.py`), je Eigenschaft des Ablaufprüfers eine gültige und eine verletzte Ausgabe, je Spurnummern-Regel eine Ausgabe, bei der nur sie meldet, je Prüfbeziehung ein Programm, das sie verletzt (`tests/test_pruefungen.py`).
* **Orakel** (`tests/test_oracle_simulator_pruefen.py`): eine Minutenschleife, die den Kran Tick für Tick arbeiten lässt und die Kennzahlen als Zeitmittel zählt, gegen den Simulator auf 400 kleinen Eingaben mit vielen Gleichständen (auch leere Lkw-Liste, w größer als die Zahl der Lkw) und auf 180 Läufen in ganzen Minuten (120 Eingaben und 60 davon mit kurzer Liste); Gegenkontrolle: sie widerspricht beiden Lesarten. Dazu die zweite Umsetzung auf 200 Eingaben je Art und den kleinen Eingaben, die Kranbelegung aus den Ausfallschwellen, die Rekursion für eine Spur und eine zweite Zählung der 19 Situationen allein aus Ein- und Ausgabe (gleich je Eingabe).
* **Lesarten und Fehler** (`tests/test_lesarten_und_fehler.py`): jeder Schalter ersetzt genau eine Funktion und weicht auf mindestens einer Eingabe ab (f22 nur mit kurzer Liste); bei 20 der 24 Fehler prüft der Test außerdem, dass jede abweichende Eingabe der Testfamilien eine der zugeordneten Situationen enthält. Das ist der übliche Zweigtest.
* **Ohne Fehlerdatei:** Ein Test startet eine Kopie der Demo ohne `spr_fehler.py`.
* **App:** AppTest für jede Voreinstellung mit Kriterium und Verdikt, jeden Regler an beiden Enden, die Ecken (teuerster Fall: 500 Eingaben, alle Prüfarten), Permalink, ausgeblendete Regler, Diagrammachsen und Legenden; dazu Verdikte, Layout, Footer, Laufzeit-Importe, `modul_frisch`, Gleichheit mit verschiedenen Hash-Seeds.
* **Zahlen** (`tests/test_claims.py`): die Zahlen dieser README aus `precomputed_sweep.json`, `tools/nachmessung.json` und neu gerechnet (150er-Familien mit Seed 7; die 2 000er-Häufigkeiten und die Vergleichs-Seeds nur stichprobenweise bzw. gegen die Datei; Formel-Fehlalarme, I9-Vergleich und Rechenzeiten nur gegen die Datei).
* **Nicht unabhängig geprüft:** Orakel, Prüfungen und Simulator stammen aus derselben Quelle; ein gemeinsamer Denkfehler in den Annahmen wäre so nicht zu finden. Die Herleitung zur Rekursion ist nicht fremd gegengelesen. Unter Linux liefen die Tests in einem Container mit Python 3.12; die App wurde im Browser angesehen, nicht in jedem Reglerstand.
* **Rechenzeit** (einmal gemessen auf einem Entwicklungsrechner, ein Prozess): auf 150 Eingaben je Prüfart unter 1 s; auf 500 Eingaben je Prüfart höchstens 2,5 s; Formel-Spezialfälle rund 3 s. Prüfungen und Experimente rechnet die App live (bei 500 Eingaben mit Wartehinweis); die Fehlermatrix und die 2 000er-Häufigkeiten sind vorgerechnet.
* Zahl der Tests: 302.

## Literatur

In Teilen gelesen: Sargent, R. G. (2015): An Introductory Tutorial on Verification and Validation of Simulation Models. *Winter Simulation Conference*. Balci, O. (1997): Verification, Validation and Accreditation of Simulation Models. *Winter Simulation Conference*. Chen, T. Y., Cheung, S. C., Yiu, S. M. (1998): Metamorphic Testing: A New Approach for Generating Next Test Cases. Bericht HKUST-CS98-01, arXiv 2002.12543. Neuprogrammieren zum Vergleich (Sargent), Zusicherungen und Fehlereinbau (Balci) und Prüfbeziehungen zwischen Läufen (metamorphes Testen) sind bekannte Techniken; die Demo zeigt sie an Beispielen und behauptet nichts Neues.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `app.py` | Streamlit-App |
| `spr_constants.py` | Verteilungen, Reglerwerte, Presets, Handbeispiel zur Prüfbeziehung |
| `spr_beschreibung.py` | Beschreibung Fassung 1 und 2, die 11 Rückfragen |
| `spr_simulator.py` | Referenzsimulator, jede Regel eine Funktion |
| `spr_zweite.py` | zweite Umsetzung ohne Ereignisliste |
| `spr_eingaben.py`, `spr_rng.py`, `spr_zufall.py` | Eingaben und Zufall |
| `spr_pruefungen.py` | alle Prüfarten |
| `spr_situationen.py` | 19 Situationen mit Beobachter |
| `spr_lesarten.py`, `spr_fehler.py` | zwei Lesarten; 24 eingebaute Fehler (ohne diese Datei läuft die Demo ohne Fehlerteil) |
| `spr_evaluation.py`, `spr_visualization.py`, `spr_texte.py` | Auswertung und Verdikte; Diagramme; gemeinsame Texte |
| `spr_presets.py`, `spr_layout.py` | Permalink und Presets; fester Kopf |
| `generate_precomputed.py`, `precomputed_sweep.json` | vorgerechnete Häufigkeiten und Fehlermatrix |
| `tools/nachmessung.py`, `tools/nachmessung.json` | Nachmessung |
| `tools/situationen_zweiter_pruefer.txt` | die 96 Situationen des zweiten Prüfers im Wortlaut |
| `modul_frisch.py` | geänderte Hilfsmodule nach einem Update neu laden |
| `requirements.txt`, `requirements-dev.txt` | Laufzeit; plus pytest |
| `.streamlit/config.toml`, `.github/workflows/tests.yml`, `.gitignore` | Einstellungen, CI, Ausschlüsse |
| `tests/` | Einheiten, Orakel, Lesarten und Fehler, Zahlen, App |

## Bewusst nicht umgesetzt

* Kein Werkzeug, das Fehler erzeugt, und keine Kennzahl, wie viel eine Prüfart „findet“.
* Keine Gleitkomma-Rechnung (Thema von „Gleichzeitige Ereignisse“), keine Unterbrechungsregeln (Thema von „Die unterbrochene Uhr“), kein Kriterium, wann Verkürzen nicht schadet (Thema von „Schadet „schneller“ nie?“).
* Keine Validierung gegen Daten eines Betriebs, kein PDF-Export.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Gebaut und geprüft mit Python 3.14. Vorgerechnetes neu erzeugen: `python generate_precomputed.py --prozesse 3` und `python tools/nachmessung.py --prozesse 3` (zusammen wenige Minuten).

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly und NumPy.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html).
