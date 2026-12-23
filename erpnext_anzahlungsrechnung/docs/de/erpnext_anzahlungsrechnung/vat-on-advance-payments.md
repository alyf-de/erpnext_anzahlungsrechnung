---
title: Umsatzsteuer auf Anzahlungen
translated_from_rev: 13383e7
---

Auf Wunsch bucht die App die Umsatzsteuer, die in einer Zahlung zu einer **Anzahlungsrechnung** enthalten ist, zum Datum der Zahlung und löst sie auf, sobald eine Schlussrechnung die Zahlung abzieht. Ohne diese Einstellung bucht ERPNext die Zahlung brutto auf den Kunden.

Nutzen Sie die Einstellung nur, wenn die Umsatzsteuer auf Anzahlungen im Hauptbuch von ERPNext erscheinen soll.

## Einschalten

1. Setzen Sie in den **Einstellungen Anzahlungsrechnung** den Haken bei _USt auf Anzahlungen buchen_.
2. Wählen Sie die _Buchungsmethode_.
3. Für „Kundenkonto“ empfehlen sich im **Unternehmen** die Einstellungen _Anzahlungen als Verbindlichkeit buchen_ und _Abgleich wirksam am_ = „Älteste von Rechnung oder Anzahlung“.
4. Für „Verrechnungskonto“ füllen Sie _Konten für Anzahlungen_ mit einer Zeile je Steuerkonto, das in **Anzahlungsrechnungen** vorkommt. Eine Zahlung, deren Steuerkonto dort fehlt, lässt sich nicht buchen.

Das gilt für Zahlungen, die danach gebucht werden. Bereits gebuchte Umsatzsteuer wird auch nach dem Ausschalten aufgelöst.

## Was gebucht wird

Beim Buchen der Zahlung entsteht ein **Buchungssatz** über ihre Umsatzsteuer, mit dem Datum der Zahlung. Jede **Ausgangsrechnung** oder Erstattung, die die Zahlung abzieht, erhält eine Auflösung, die diesen Buchungssatz für den abgezogenen Betrag umkehrt, mit dem Datum dieses Belegs, aber nicht vor der Zahlung. Die Umsatzsteuer ist die der **Anzahlungsrechnung**, anteilig zum Betrag.

### Beispiel mit zwei Steuersätzen

Ein **Auftrag** umfasst 1.000 netto zu 19 % und 1.000 netto zu 7 % Umsatzsteuer, brutto 2.260. Eine **Anzahlungsrechnung** über 50 % (1.130) wird vollständig bezahlt. Danach rechnet die Schlussrechnung den ganzen Auftrag ab, und der Kunde zahlt die restlichen 1.130.

Der Spaltenkopf nennt die Kontoseite, Soll (S) oder Haben (H); ein negativer Betrag wird auf der Gegenseite gebucht. Zeilen mit „→ App“ sind die automatischen Buchungen der App, alle anderen stammen von ERPNext. Ist _USt auf Anzahlungen buchen_ beim Buchen der Zahlung ausgeschaltet, bleiben nur die Zeilen von ERPNext, mit denselben Summen. „Kunde“ ist das Kundenkonto der Zahlung, „USt“ das Umsatzsteuerkonto der **Anzahlungsrechnung** für den jeweiligen Satz.

„Kundenkonto“: Nach der Anzahlung zeigt das Kundenkonto die Nettoanzahlung von 1.000.

| Schritt | Kunde (S) | Bank (S) | Erlöse (H) | USt 19 % (H) | USt 7 % (H) |
|---|---:|---:|---:|---:|---:|
| 1. **Anzahlungsrechnung**: bucht nichts | | | | | |
| 2. Anzahlung | -1.130 | 1.130 | | | |
| → App bucht die Umsatzsteuer | 130 | | | 95 | 35 |
| 3. Schlussrechnung | 2.260 | | 2.000 | 190 | 70 |
| → App löst die Umsatzsteuer auf | -130 | | | -95 | -35 |
| 4. Restzahlung | -1.130 | 1.130 | | | |
| **Summe** | **0** | **2.260** | **2.000** | **190** | **70** |

„Verrechnungskonto“: Das Kundenkonto behält die Bruttoanzahlung von 1.130. Die App bucht Umsatzsteuer und Nettoanzahlung gegen das _Verrechnungskonto_, die Nettoanzahlung je _Steuerkonto_ auf das _Konto erhaltene Anzahlungen_ (Spalten „Anz.“).

| Schritt | Kunde (S) | Bank (S) | Verrechnung (S) | Erlöse (H) | USt 19 % (H) | USt 7 % (H) | Anz. 19 % (H) | Anz. 7 % (H) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1. **Anzahlungsrechnung**: bucht nichts | | | | | | | | |
| 2. Anzahlung | -1.130 | 1.130 | | | | | | |
| → App bucht Umsatzsteuer und Nettoanzahlung | | | 1.130 | | 95 | 35 | 500 | 500 |
| 3. Schlussrechnung | 2.260 | | | 2.000 | 190 | 70 | | |
| → App löst beides auf | | | -1.130 | | -95 | -35 | -500 | -500 |
| 4. Restzahlung | -1.130 | 1.130 | | | | | | |
| **Summe** | **0** | **2.260** | **0** | **2.000** | **190** | **70** | **0** | **0** |

Die Schlussrechnung bucht die Umsatzsteuer des ganzen Auftrags. Die Auflösung nimmt die mit der Zahlung gebuchte Umsatzsteuer zurück, sodass keine Umsatzsteuer doppelt gebucht bleibt. Zieht die Schlussrechnung nur einen Teil der Zahlung ab, ist die Auflösung anteilig: Bei 226 von 1.130 wird ein Fünftel jedes Betrags aufgelöst, z. B. 19 und 7 Umsatzsteuer.

Mit _Anzahlungen als Verbindlichkeit buchen_ steht die Spalte „Kunde“ für zwei Konten: Die Anzahlung und die Beträge der App in dieser Spalte liegen auf dem separaten Anzahlungskonto, von dem ERPNext den abgezogenen Betrag auf das Forderungskonto umbucht.

## Schlussrechnung, Erstattung, Storno

- Wird die Schlussrechnung storniert oder die Zuordnung der Zahlung zu ihr aufgehoben, wird ihre Auflösung storniert. Eine Gutschrift ändert daran nichts; um die Umsatzsteuer wieder zu buchen, heben Sie die Zuordnung der Zahlung zur Schlussrechnung auf.
- Eine Erstattung löst die Umsatzsteuer auf, sobald sie im **Zahlungsabgleich** mit der Zahlung abgeglichen ist.
- Wird die Zahlung storniert, werden ihre Umsatzsteuerbuchungen storniert.
- Erhält die **Anzahlungsrechnung** eine Stornorechnung, bleibt die Umsatzsteuer auf ihre Zahlung gebucht. Die Schlussrechnung weist diese Zahlung ohne Umsatzsteuer aus, löst die Umsatzsteuer aber trotzdem auf.

## Methode oder Konten ändern

Eine neue _Buchungsmethode_ gilt für Zahlungen, die danach gebucht werden; bereits gebuchte Umsatzsteuer wird so aufgelöst, wie sie gebucht wurde. Eine Auflösung nach „Verrechnungskonto“ verwendet _Konten für Anzahlungen_ in ihrem Stand zum Zeitpunkt der Auflösung. Ändern Sie dort ein Konto, werden offene Anzahlungen auf das neue Konto aufgelöst, und auf dem alten bleibt ihr Saldo stehen. Wird eine Zeile entfernt, solange damit gebuchte Zahlungen nicht vollständig abgezogen sind, lassen sich Rechnungen, die sie abziehen, nicht buchen.

## Gut zu wissen

- Eine Zahlung ohne Verknüpfung mit einer **Anzahlungsrechnung** oder zu einer Anzahlungsrechnung ohne Umsatzsteuer bucht nichts.
- In einer anderen Währung wird die Umsatzsteuer zum Wechselkurs der Zahlung umgerechnet, bei beiden Methoden.
- Nur bei „Verrechnungskonto“: Hat ein _Konto erhaltene Anzahlungen_ den Kontotyp „Forderung“, wie im SKR04 von ERPNext, lässt sich die Zahlung eines Kunden, dessen Forderungskonto in einer anderen Währung geführt wird, nicht buchen.
- Wird eine Zahlung in mehreren Teilen abgezogen, kann ein Cent auf den Konten stehen bleiben.
