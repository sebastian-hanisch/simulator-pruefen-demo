"""Die Beschreibung der geprüften Anlage in zwei Fassungen und die Rückfragen dazwischen (nur Texte).

Fassung 1 ist die erste Beschreibung im Wortlaut (nur die Überschriften sind tiefer gesetzt). Nach ihr schrieb ein zweiter Entwickler
(ein KI-Modell derselben Familie) eine eigene Umsetzung und nannte dabei elf unklare Stellen. Fassung 2 entscheidet sie; nach ihr
rechnet diese Demo.
"""

FASSUNG_1 = """\
#### Beschreibung des Systems: Gate, Pufferplätze, Kran (Fassung 1)

Lkw fahren durch ein **Gate** mit mehreren Spuren, warten gegebenenfalls auf einem **Pufferplatz** und werden dann an
einem **Kran** bedient. Der Kran fällt gelegentlich aus. Zeiten in Minuten.

##### Eingaben
`simulate(cfg, trucks, failures)`

* `cfg`: Wörterbuch mit `lanes` (Zahl der Gate-Spuren, ≥ 1), `buffer` (Zahl K der Pufferplätze vor dem Kran, ≥ 0) und
  `warmup` (Zahl w ≥ 0).
* `trucks`: Liste von Tupeln `(arrival, urgent, gate, crane)`, aufsteigend nach `arrival` sortiert (gleiche Zeiten sind
  möglich). `urgent` ist 1 (eilig) oder 0 (normal). `gate` > 0 ist die Abfertigungsdauer am Gate, `crane` > 0 die reine
  Arbeitszeit am Kran. Die Position in der Liste ist die Nummer des Lkw (ab 0).
* `failures`: Liste von Tupeln `(uptime, repair)`, beide > 0. Nach `uptime` Minuten **Arbeitszeit** des Krans (gezählt
  seit dem Ende der vorigen Reparatur bzw. seit Beginn) fällt er aus und wird `repair` Minuten repariert. Die Ausfälle
  treten in Listenreihenfolge ein. Ist die Liste aufgebraucht, fällt der Kran nicht mehr aus.

##### Ablauf
1. **Gate.** Alle wartenden Lkw bilden eine gemeinsame Schlange. Wird eine Spur frei, nimmt sie den nächsten Lkw:
   Eilige vor Normalen, innerhalb derselben Klasse nach Ankunft (bei gleicher Ankunftszeit die kleinere Nummer). Eine
   laufende Abfertigung wird nie unterbrochen. Sind mehrere Spuren frei, wird zuerst die Spur mit der kleinsten Nummer
   belegt.
2. **Nach dem Gate.** Ist der Kran frei und wartet niemand im Puffer, geht der Lkw direkt an den Kran, auch bei K = 0.
   Sonst nimmt er einen freien Pufferplatz. Sind alle K Plätze belegt (oder ist K = 0 und der Kran nicht frei), bleibt er
   in seiner Gate-Spur stehen und **blockiert** sie.
3. **Kran.** Er bedient in der Reihenfolge, in der die Lkw das Gate verlassen haben. Wird er frei, nimmt er den ersten
   Lkw aus dem Puffer. Dadurch wird ein Pufferplatz frei; den bekommt der am längsten blockierte Lkw, der damit seine
   Gate-Spur räumt. Bei K = 0 geht der am längsten blockierte Lkw direkt an den Kran.
4. **Ausfälle.** Die Ausfalluhr läuft nur, während der Kran an einem Lkw arbeitet, nicht im Leerlauf und nicht während
   der Reparatur. Nach der Reparatur wird die unterbrochene Arbeit **fortgesetzt**. Ist die restliche Arbeitszeit eines
   Lkw höchstens so groß wie die verbleibende Zeit bis zum Ausfall, wird er ohne Ausfall fertig; ist sie genau gleich
   groß, wird er fertig und der Ausfall trifft den **nächsten** Lkw unmittelbar bei seinem Beginn. Der Kran bleibt
   während der Reparatur belegt.

##### Gleichzeitige Ereignisse
Fallen mehrere Dinge auf denselben Zeitpunkt t, gilt diese Reihenfolge:
1. Der Kran wird fertig (falls er zu t fertig wird) und übernimmt sofort den nächsten Lkw nach Regel 3, einschließlich
   Nachrücken eines blockierten Lkw.
2. Gate-Abfertigungen, die zu t enden, werden in der Reihenfolge der Spurnummern nach Regel 2 behandelt.
3. Die zu t ankommenden Lkw stellen sich in der Reihenfolge ihrer Nummern in die Schlange.
4. Freie Spuren werden belegt.

Entsteht durch einen dieser Schritte ein neues Ereignis zum selben Zeitpunkt, kann das nicht vorkommen, weil alle Dauern
größer als 0 sind.

##### Ausgabe
Ein Wörterbuch mit:

* `records`: Liste in Nummernreihenfolge, je Lkw ein Wörterbuch mit
  `gate_start`, `gate_end` (Ende der Abfertigung am Gate), `gate_leave` (Zeitpunkt, zu dem er die Spur räumt),
  `crane_start`, `crane_end` (Ende am Kran, einschließlich Reparaturzeiten während seiner Arbeit).
* `kpi`: Wörterbuch. `makespan` = größtes `crane_end`.
  * `mean_gate_wait`: Mittel von `gate_start − arrival` über die Lkw mit Nummer ≥ w.
  * `mean_total`: Mittel von `crane_end − arrival` über die Lkw mit Nummer ≥ w.
  * `blocked_share`: Summe aller `gate_leave − gate_end` geteilt durch `lanes × makespan`.
  * `crane_down`: Summe aller Reparaturzeiten der eingetretenen Ausfälle.
  * `mean_in_system`: zeitliches Mittel der Zahl der Lkw im System (angekommen, am Kran noch nicht fertig) über
    [0, makespan].

Der Lauf endet erst, wenn alle Lkw am Kran fertig sind.
"""

FASSUNG_2 = """\
#### Beschreibung des Systems: Gate, Pufferplätze, Kran (Fassung 2)

Lkw fahren durch ein **Gate** mit mehreren Spuren, warten gegebenenfalls auf einem **Pufferplatz** und werden dann an
einem **Kran** bedient. Der Kran fällt gelegentlich aus. Alle Anlagenwerte sind Annahmen.

##### Zeit
Alle Zeiten sind **ganze Zahlen** einer festen Zeiteinheit (Tick). Zwei Zeitpunkte sind genau dann gleich, wenn die
Zahlen gleich sind. Was ein Tick bedeutet (1 Minute oder 0,000001 Minuten), ist für den Ablauf ohne Belang; es gehört zur
Eingabeart.

##### Eingaben
* `cfg`: `lanes` (Zahl der Gate-Spuren, mindestens 1), `buffer` (Zahl K der Pufferplätze vor dem Kran, mindestens 0) und
  `warmup` (Zahl w, mindestens 0).
* `trucks`: Liste von Tupeln `(arrival, urgent, gate, crane)`, aufsteigend nach `arrival` sortiert (gleiche Zeiten sind
  möglich, `arrival` ist mindestens 0). `urgent` ist 1 (eilig) oder 0 (normal). `gate` (mindestens 1) ist die
  Abfertigungsdauer am Gate, `crane` (mindestens 1) die reine Arbeitszeit am Kran. Die Position in der Liste ist die
  Nummer des Lkw (ab 0).
* `failures`: Liste von Tupeln `(uptime, repair)`, beide mindestens 1. Nach `uptime` Ticks **Arbeitszeit** des Krans
  (gezählt seit dem Ende der vorigen Reparatur bzw. seit Beginn) fällt er aus und wird `repair` Ticks repariert. Die
  Ausfälle treten in Listenreihenfolge ein. Ist die Liste aufgebraucht, fällt der Kran nicht mehr aus.

Eingaben, die diese Voraussetzungen verletzen, regelt die Beschreibung nicht.

##### Ablauf
1. **Gate.** Alle wartenden Lkw bilden eine gemeinsame Schlange. Eine freie Spur nimmt den nächsten Lkw: Eilige vor
   Normalen, innerhalb derselben Klasse nach Ankunft, bei gleicher Ankunftszeit die kleinere Nummer. Eine laufende
   Abfertigung wird nie unterbrochen. Sind mehrere Spuren frei, bekommt der Lkw, der als erster an der Reihe ist, die
   freie Spur mit der kleinsten Nummer, der nächste die zweitkleinste und so weiter. Die Spurnummern beginnen bei 0.
2. **Nach dem Gate.** Ist der Kran frei und wartet niemand im Puffer, geht der Lkw direkt an den Kran, auch bei K = 0.
   Sonst nimmt er einen freien Pufferplatz. Sind alle K Plätze belegt (oder ist K = 0 und der Kran nicht frei), bleibt er
   in seiner Gate-Spur stehen und **blockiert** sie.
3. **Kran.** Er bedient in der Reihenfolge, in der die Lkw das Gate verlassen haben. Unter Lkw, die zum selben Zeitpunkt
   das Gate verlassen, gilt die Reihenfolge, in der sie behandelt werden (Abschnitt „Gleichzeitige Ereignisse“). Am Kran
   gibt es **keinen** Vorrang für Eilige. Wird der Kran frei, nimmt er den vordersten Lkw aus dem Puffer. Dadurch wird
   ein Pufferplatz frei; den bekommt der am längsten blockierte Lkw, der sich hinten in den Puffer stellt und damit seine
   Gate-Spur räumt. Bei K = 0 geht der am längsten blockierte Lkw direkt an den Kran. **Am längsten blockiert** ist der
   Lkw mit dem frühesten Blockierbeginn (dem Ende seiner Abfertigung am Gate). Haben mehrere denselben Blockierbeginn,
   zählt die Reihenfolge ihrer Behandlung, also zuerst die kleinere Spurnummer (weder die Lkw-Nummer noch die Eiligkeit).
4. **Ausfälle.** Die Ausfalluhr läuft nur, während der Kran an einem Lkw arbeitet, nicht im Leerlauf und nicht während
   der Reparatur. Nach der Reparatur wird die unterbrochene Arbeit **fortgesetzt**. Ist die restliche Arbeitszeit eines
   Lkw höchstens so groß wie die verbleibende Zeit bis zum Ausfall, wird er ohne Ausfall fertig. Sind beide genau gleich
   groß, wird er fertig, und der Ausfall tritt beim **nächsten** Beginn am Kran ein, zum selben Zeitpunkt wie dieser
   Beginn: `crane_start` ist dieser Beginn, die Reparatur läuft ab dort, bevor gearbeitet wird. Der Kran bleibt während
   jeder Reparatur belegt.

##### Gleichzeitige Ereignisse
Die Reihenfolge ist: Zeit, dann Rang der Ereignisart, dann eine Nummer. Fallen mehrere Dinge auf denselben Zeitpunkt t:
1. Rang 0: Der Kran wird fertig (falls er zu t fertig wird) und übernimmt sofort den nächsten Lkw nach Regel 3,
   einschließlich Nachrücken eines blockierten Lkw.
2. Rang 1: Gate-Abfertigungen, die zu t enden, werden **in der Reihenfolge der Spurnummern** nach Regel 2 behandelt.
3. Rang 2: Die zu t ankommenden Lkw stellen sich in der Reihenfolge ihrer Nummern in die Schlange.
4. **Erst danach**, wenn alle Ereignisse des Zeitpunkts behandelt sind, werden freie Spuren belegt (Regel 1).

Kein Schritt erzeugt ein Ereignis zum selben Zeitpunkt, das in diese Reihenfolge eingereiht werden müsste: Jede neu
begonnene Abfertigung und Arbeit dauert mindestens 1 Tick. Ein Ausfall und das Ende einer Reparatur sind keine eigenen
Ereignisse dieser Reihenfolge, auch nicht der Ausfall mit Restlaufzeit 0 aus Regel 4, denn der Kran bleibt dabei belegt.

*Folgerung:* Solange eine Spur blockiert ist, ist der Puffer nach jedem Nachrücken wieder voll (bei K = 0: der Kran wieder
belegt). Ein nachrückender und ein zum selben Zeitpunkt am Gate fertiger Lkw verlassen das Gate deshalb nie beide zu
diesem Zeitpunkt.

##### Ausgabe
* `records`: Liste in Nummernreihenfolge, je Lkw:
  `gate_lane` (**neu:** Nummer der Gate-Spur ab 0), `gate_start`, `gate_end` (Ende der Abfertigung am Gate),
  `gate_leave` (Zeitpunkt, zu dem er die Spur räumt), `crane_start`, `crane_end` (Ende am Kran, einschließlich
  Reparaturzeiten während seiner Zeit am Kran).
* `kpi`:
  * `makespan`: größtes `crane_end`.
  * `mean_gate_wait`: Mittel von `gate_start − arrival` über die Lkw mit Nummer mindestens w. Gibt es keinen solchen
    Lkw, hat die Kennzahl keinen Wert.
  * `mean_total`: ebenso das Mittel von `crane_end − arrival`.
  * `blocked_share`: Summe aller `gate_leave − gate_end` geteilt durch `lanes × makespan`.
  * `crane_down`: Summe aller Reparaturzeiten der eingetretenen Ausfälle.
  * `mean_in_system`: Summe aller `crane_end − arrival` geteilt durch `makespan` (zeitliches Mittel der Zahl der Lkw im
    System von 0 bis `makespan`).
  * w wirkt nur auf `mean_gate_wait` und `mean_total`. Ohne Lkw sind `makespan`, `blocked_share`, `mean_in_system` und
    `crane_down` gleich 0.
  * Die Mittel und Anteile sind Quotienten ganzer Zahlen; verglichen wird ohne Toleranz.

Der Lauf endet erst, wenn alle Lkw am Kran fertig sind.
"""

# Die elf Rückfragen des zweiten Entwicklers (sinngemäß) mit der Entscheidung der Fassung 2. "in_demo" sagt, wo diese Demo die Stelle zeigt.
UNKLARHEITEN = (
    (1, "Wann sind zwei Zeitpunkte gleich? Zur Zahlendarstellung sagt Fassung 1 nichts.", "Ganze Ticks; gleich heißt gleiche Zahl.",
     "Thema von „Gleichzeitige Ereignisse“"),
    (2, "Wer ist „am längsten blockiert“, wenn zwei Lkw zum selben Zeitpunkt zu blockieren beginnen?",
     "Die Reihenfolge der Behandlung, also die kleinere Spurnummer.", "Lesart A"),
    (3, "Der letzte Satz zu gleichzeitigen Ereignissen ist verunglückt, und seine Begründung übersieht den Ausfall mit "
        "Restlaufzeit 0.", "Satz ersetzt: Der Ausfall tritt beim nächsten Beginn am Kran ein.", ""),
    (4, "Ausfall und Reparaturende fehlen in der Reihenfolge gleichzeitiger Ereignisse.",
     "Sie brauchen keinen Rang, weil der Kran dabei belegt bleibt.", ""),
    (5, "In welcher Reihenfolge stehen zwei Lkw am Kran, die das Gate zum selben Zeitpunkt verlassen?",
     "Die Reihenfolge der Behandlung; kein Vorrang für Eilige am Kran.", "Lesart B"),
    (6, "Wird eine frei gewordene Spur sofort belegt oder erst nach den Ankünften desselben Zeitpunkts?",
     "Erst nach allen Ereignissen des Zeitpunkts.", "Thema von „Gleichzeitige Ereignisse“"),
    (7, "Was sind die Mittelwerte, wenn w mindestens so groß ist wie die Zahl der Lkw?", "Sie haben keinen Wert.", ""),
    (8, "Was gilt bei einer leeren Lkw-Liste?", "Keine Datensätze; die vier übrigen Kennzahlen sind 0.", ""),
    (9, "Gilt die Einschwingzahl w auch für die übrigen Kennzahlen?", "Nein, nur für die zwei Mittel.", ""),
    (10, "Sind Ankunftszeiten unter 0 zulässig?", "Nein, arrival ist mindestens 0.", ""),
    (11, "Müssen die Voraussetzungen der Eingaben geprüft werden?", "Nein; solche Eingaben regelt die Beschreibung nicht.", ""),
)
