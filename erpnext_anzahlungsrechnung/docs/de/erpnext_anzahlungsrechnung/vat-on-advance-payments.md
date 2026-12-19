---
title: Umsatzsteuer auf Anzahlungen
translated_from_rev: 2caf8e0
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

Beispiel: eine **Anzahlungsrechnung** über 3.000 zuzüglich 19 % Umsatzsteuer, vollständig bezahlt mit 3.570.

„Kundenkonto“: Das Kundenkonto zeigt danach die Nettoanzahlung von 3.000.

| Konto | Soll | Haben |
|---|---|---|
| Kundenkonto der Zahlung | 570 | |
| Umsatzsteuerkonto der **Anzahlungsrechnung** | | 570 |

„Verrechnungskonto“: Das Kundenkonto behält die 3.570.

| Konto | Soll | Haben |
|---|---|---|
| _Verrechnungskonto_ | 3.570 | |
| _Steuerkonto_ | | 570 |
| _Konto erhaltene Anzahlungen_ | | 3.000 |

Eine Schlussrechnung, die 1.190 abzieht, löst ein Drittel jeder Zeile auf, also z. B. 190 Umsatzsteuer.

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
