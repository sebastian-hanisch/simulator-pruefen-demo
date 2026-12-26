"""Längere Texte, die App und README gemeinsam benutzen (ein Test vergleicht sie)."""

FEHLER_SATZ = ("**Die Fehler sind Lehrstoff dieser Seite.** Die Zählungen gelten nur für diese Liste und sind keine Trefferquoten. "
               "Die Liste ist kein Prüfverfahren dieser oder anderer Demos; die Demo erzeugt selbst keine Fehler.")

ANNAHMEN_MARKDOWN = """\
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
"""
