---
title: Umsatzsteuer auf Anzahlungen
translated_from_rev: 2dd17f9
---

Die Umsatzsteuer auf eine Anzahlung entsteht mit dem Zahlungseingang, nicht erst mit der Schlussrechnung. Standardmäßig bucht ERPNext eine Anzahlung brutto auf den Kunden, ohne Umsatzsteuer.

Die App kann diese Umsatzsteuer für Sie buchen. Schalten Sie dazu _USt auf Anzahlungen buchen_ in den **Einstellungen Anzahlungsrechnung** ein. Standardmäßig ist die Einstellung aus.

Lassen Sie sie aus, wenn Sie Buchhaltung und Umsatzsteuer-Voranmeldung außerhalb von ERPNext führen, etwa in DATEV: Dort wird die Anzahlung gebucht, und eine zweite Buchung würde die Umsatzsteuer doppelt melden.

## Was gebucht wird

Bei eingeschalteter Einstellung bucht die App zwei Arten von **Buchungssätzen**:

- beim Buchen einer Zahlung, die mit einer **Anzahlungsrechnung** verknüpft ist: eine Eingangsbuchung über die in der Zahlung enthaltene Umsatzsteuer, nach der _Buchungsmethode_;
- wenn eine **Ausgangsrechnung** (oder eine Erstattung) die Zahlung verbraucht: die Eingangsbuchung in umgekehrter Richtung über den abgezogenen Betrag, mit dem Datum dieser Rechnung, aber nicht vor der Zahlung.

## Buchungsmethoden

Beispiel: eine **Anzahlungsrechnung** über 3.000 zuzüglich 19 % Umsatzsteuer, vollständig bezahlt mit 3.570.

| _Buchungsmethode_ | Eingangsbuchung | Zwischen Zahlung und Schlussrechnung |
|---|---|---|
| "Kundenkonto" | Kundenkonto der Zahlung 570 an Umsatzsteuer 570 | Der Kunde trägt die Nettoanzahlung von 3.000. |
| "Verrechnungskonto" | Verrechnungskonto 3.570 an Umsatzsteuer 570 und Anzahlungskonto 3.000 | Der Kunde behält das Bruttoguthaben von 3.570; das Anzahlungskonto zeigt die Nettoanzahlung, das Verrechnungskonto gleicht beides aus. |

### Kundenkonto

Empfohlene Einstellungen im **Unternehmen** für diese Methode:

- _Anzahlungen als Verbindlichkeit buchen_: Die Nettoanzahlung steht dann auf einem Verbindlichkeitskonto.
- _Abgleich wirksam am_ = "Älteste von Rechnung oder Anzahlung".

### Verrechnungskonto

"Verrechnungskonto" ist DATEVs Variante 2a (im SKR04: Verrechnungskonto 1495, Anzahlungskonten 3272 für 19 % und 3260 für 7 %).

Die Methode braucht in der Tabelle _Konten für Anzahlungen_ eine Zeile für jedes Steuerkonto, das in **Anzahlungsrechnungen** vorkommt:

| Spalte | Bedeutung |
|---|---|
| _Unternehmen_ | Das Unternehmen der Zeile. |
| _Steuerkonto_ | Das Steuerkonto der **Anzahlungsrechnung**. |
| _Konto erhaltene Anzahlungen_ | Erhaltene Anzahlungen zu diesem Steuersatz, netto. |
| _Verrechnungskonto_ | Wird mit dem erhaltenen Bruttobetrag belastet. |

Eine Zahlung, deren Steuerkonto dort fehlt, lässt sich nicht buchen.

Hat ein Anzahlungskonto den Kontotyp "Forderung", wie im SKR04 von ERPNext, trägt seine Buchungszeile den Kunden. Der Bericht Forderungen zeigt die Nettoanzahlung dann als eigenen offenen Posten beim Kunden und nach ihrer Auflösung einen zweiten, gegenläufigen. Beide heben sich auf, bleiben aber sichtbar.

Gebucht wird in Unternehmenswährung. Hat ein Kunde ein Forderungskonto in einer anderen Währung, lehnt ERPNext eine Zeile auf einem Anzahlungskonto vom Typ "Forderung" ab, und die Zahlung lässt sich nicht buchen.

## Auflösung

Bei beiden Methoden liegt die Umsatzsteuer im Zeitraum der Zahlung. Jede Auflösung bucht die Umsatzsteuer, die die Schlussrechnung für die Zahlung ausweist, auf Papier und in der E-Rechnung. Die Eingangsbuchung wird für die ganze Zahlung genauso berechnet. Ausnahme: Bei einer Zahlung, deren **Anzahlungsrechnung** eine Stornorechnung bekam, weist die Schlussrechnung eine einfache Zahlung ohne Umsatzsteuer aus; die Auflösung bucht trotzdem die mit ihr erhaltene Umsatzsteuer.

Verbrauchen mehrere Rechnungen oder mehrere Zeilen einer Rechnung eine Zahlung, können die Auflösungen um einen Cent von der Eingangsbuchung abweichen. Dieser Cent bleibt auf dem Umsatzsteuerkonto stehen, bei "Kundenkonto" auch auf dem Kundenkonto, bei "Verrechnungskonto" auch auf dem Anzahlungskonto und gegebenenfalls dem Verrechnungskonto.

Die Buchung folgt der Zahlung: Wurde ihre **Anzahlungsrechnung** storniert, bleibt die Umsatzsteuer gebucht, bis die Zahlung abgezogen oder storniert wird. Eine Erstattung löst sie auf, sobald die ausgehende Zahlung im **Zahlungsabgleich** mit dieser Zahlung abgeglichen ist; eine nicht abgeglichene ausgehende Zahlung löst nichts auf, dafür ist ein manueller **Buchungssatz** nötig.

## Methode oder Konten ändern

Eine geänderte Methode gilt für Zahlungen, die danach gebucht werden. Eine bereits gebuchte Anzahlung wird nach der Methode aufgelöst, mit der sie gebucht wurde.

Eine Auflösung nach "Verrechnungskonto" nimmt ihre Konten aus der aktuellen Kontentabelle. Ändern Sie die Tabelle, während Anzahlungen offen sind, wird deren Auflösung auf die neuen Konten gebucht. Eine entfernte Zeile verhindert, dass eine **Ausgangsrechnung**, die die Zahlung verbraucht, gebucht wird, bis die Zeile wiederhergestellt ist. Sie verhindert auch das Stornieren oder Aufheben der Zuordnung, solange ein weiterer Beleg dieselbe Zahlung verbraucht; ist die Rechnung der einzige Beleg, gelingt beides und ihre Auflösung wird storniert.

## Gut zu wissen

- Die App bucht die Umsatzsteuer nur für Zahlungen, die gebucht wurden, während die Einstellung eingeschaltet war. Ein späteres Einschalten ändert frühere Zahlungen nicht.
- Eine Zahlung auf einen **Auftrag** ohne **Anzahlungsrechnung** wird nicht gebucht.
- Fiele die Auflösung in einen gesperrten oder abgeschlossenen Zeitraum, lehnt ERPNext sie zusammen mit der Zuordnung ab, die sie ausgelöst hat.
- Nach einer Gutschrift auf die Schlussrechnung bleibt die Umsatzsteuer aufgelöst, bis die Zuordnung der Zahlung zu dieser Rechnung aufgehoben wird.
