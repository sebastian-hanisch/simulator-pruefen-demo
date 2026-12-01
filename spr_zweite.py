"""Zweite Umsetzung des Systems Gate, Pufferplätze, Kran, ohne Ereignisliste.

Herkunft: Ein zweiter Entwickler (ein KI-Modell derselben Familie wie bei allem Übrigen) schrieb sie nur nach der Beschreibung
Fassung 1, ohne den ersten Simulator, die Prüfungen oder die eingebauten Fehler zu sehen. Für Fassung 2 wurde sie angepasst, und
zwar **in Kenntnis des ersten Simulators**: Die Ausgabe nennt die Gate-Spur, und Zeiten werden als ganze Zahlen ausgegeben. Aufbau und
Entscheidungen an den offenen Stellen sind die des zweiten Entwicklers. Blind sind also Aufbau und Entscheidungen, nicht die Anpassung.

Aufbau: In jedem Schritt wird der nächste Zeitpunkt aus dem Zustand bestimmt (nächste Ankunft, Ende am Kran, Enden an den
Gate-Spuren). Danach laufen die vier Schritte aus dem Abschnitt "Gleichzeitige Ereignisse" in dieser Reihenfolge ab. Ausfälle und
Reparaturen sind keine eigenen Zeitpunkte: Beim Beginn am Kran wird das Ende einschließlich aller Reparaturen berechnet. Gerechnet
wird exakt mit Brüchen. Diese Datei benutzt keinen anderen Teil der Demo.
"""

from fractions import Fraction


def _exact(x):
    return Fraction(x)


class _Crane:
    def __init__(self, failures):
        self._failures = [(_exact(u), _exact(r)) for u, r in failures]
        self._next = 0
        # Arbeitszeit bis zum nächsten Ausfall; None: es gibt keinen Ausfall mehr.
        self._up_left = self._failures[0][0] if self._failures else None
        self.down = Fraction(0)
        self.truck = None
        self.free_at = None

    def start(self, truck, now, work):
        remaining = work
        end = now
        # Ausfall nur, wenn die Restarbeit echt größer ist als die Zeit bis zum Ausfall.
        # Steht die Uhr auf 0, trifft der Ausfall den Lkw direkt bei seinem Beginn.
        while self._up_left is not None and remaining > self._up_left:
            repair = self._failures[self._next][1]
            end += self._up_left + repair
            remaining -= self._up_left
            self.down += repair
            self._next += 1
            if self._next < len(self._failures):
                self._up_left = self._failures[self._next][0]
            else:
                self._up_left = None
        if self._up_left is not None:
            self._up_left -= remaining
        self.truck = truck
        self.free_at = end + remaining

    def release(self):
        self.truck = None
        self.free_at = None


def simulate(cfg, trucks, failures):
    lanes = cfg["lanes"]
    places = cfg["buffer"]
    warmup = cfg["warmup"]
    n = len(trucks)

    arrival = [_exact(t[0]) for t in trucks]
    urgent = [t[1] for t in trucks]
    gate_time = [_exact(t[2]) for t in trucks]
    crane_time = [_exact(t[3]) for t in trucks]

    gate_lane = [None] * n
    gate_start = [None] * n
    gate_end = [None] * n
    gate_leave = [None] * n
    crane_start = [None] * n
    crane_end = [None] * n

    crane = _Crane(failures)
    lane_truck = [None] * lanes   # Lkw in der Spur, ob in Abfertigung oder blockierend
    queue = []                    # wartende Lkw vor dem Gate
    buffer = []                   # Pufferplätze, vorn steht der nächste für den Kran
    blocked = []                  # Spurnummern, die am längsten blockierte zuerst
    arrived = 0

    def to_crane(i, now):
        crane_start[i] = now
        crane.start(i, now, crane_time[i])
        crane_end[i] = crane.free_at

    def leave_lane(lane, now):
        i = lane_truck[lane]
        gate_leave[i] = now
        lane_truck[lane] = None
        return i

    while True:
        candidates = []
        if arrived < n:
            candidates.append(arrival[arrived])
        if crane.truck is not None:
            candidates.append(crane.free_at)
        for lane in range(lanes):
            if lane_truck[lane] is not None and lane not in blocked:
                candidates.append(gate_end[lane_truck[lane]])
        if not candidates:
            break
        now = min(candidates)

        # Wer jetzt am Gate fertig wird, steht vor Schritt 1 fest.
        finishing = [
            lane for lane in range(lanes)
            if lane_truck[lane] is not None and lane not in blocked
            and gate_end[lane_truck[lane]] == now
        ]

        # Schritt 1: Kran wird fertig und übernimmt den nächsten Lkw.
        if crane.truck is not None and crane.free_at == now:
            crane.release()
            if buffer:
                to_crane(buffer.pop(0), now)
                if blocked:
                    buffer.append(leave_lane(blocked.pop(0), now))
            elif blocked:
                # nur bei K = 0 möglich
                to_crane(leave_lane(blocked.pop(0), now), now)

        # Schritt 2: endende Gate-Abfertigungen in der Reihenfolge der Spurnummern.
        for lane in finishing:
            if crane.truck is None and not buffer:
                to_crane(leave_lane(lane, now), now)
            elif len(buffer) < places:
                buffer.append(leave_lane(lane, now))
            else:
                blocked.append(lane)

        # Schritt 3: Ankünfte in der Reihenfolge der Nummern.
        while arrived < n and arrival[arrived] == now:
            queue.append(arrived)
            arrived += 1

        # Schritt 4: freie Spuren belegen, kleinste Spurnummer zuerst.
        for lane in range(lanes):
            if not queue:
                break
            if lane_truck[lane] is None:
                i = min(queue, key=lambda j: (0 if urgent[j] else 1, arrival[j], j))
                queue.remove(i)
                lane_truck[lane] = i
                gate_lane[i] = lane
                gate_start[i] = now
                gate_end[i] = now + gate_time[i]

    if any(value is None for value in crane_end):
        raise RuntimeError("Nicht alle Lkw sind am Kran fertig geworden.")

    records = [
        {
            "gate_lane": gate_lane[i],
            "gate_start": int(gate_start[i]),
            "gate_end": int(gate_end[i]),
            "gate_leave": int(gate_leave[i]),
            "crane_start": int(crane_start[i]),
            "crane_end": int(crane_end[i]),
        }
        for i in range(n)
    ]

    makespan = max(crane_end, default=Fraction(0))
    counted = range(max(warmup, 0), n)

    def mean_over_counted(values):
        if len(counted) == 0:
            return None
        return float(sum(values[i] - arrival[i] for i in counted) / len(counted))

    blocked_total = sum((gate_leave[i] - gate_end[i] for i in range(n)), Fraction(0))
    # Integral der Anzahl im System: je Lkw die Aufenthaltsdauer innerhalb von [0, makespan].
    in_system = sum(
        (max(crane_end[i] - max(arrival[i], 0), 0) for i in range(n)), Fraction(0)
    )

    kpi = {
        "makespan": int(makespan),
        "mean_gate_wait": mean_over_counted(gate_start),
        "mean_total": mean_over_counted(crane_end),
        "blocked_share": float(blocked_total / (lanes * makespan)) if makespan else 0.0,
        "crane_down": int(crane.down),
        "mean_in_system": float(in_system / makespan) if makespan else 0.0,
    }
    return {"records": records, "kpi": kpi}
