---
title: Schlussrechnung
translated_from_rev: eb89248
---

Die Schlussrechnung ist eine normale **Ausgangsrechnung** aus dem **Auftrag**. Sie bucht den Umsatz und zieht die erhaltenen Anzahlungen ab.

## Schlussrechnung stellen

1. Öffnen Sie den **Auftrag** und erstellen Sie die **Ausgangsrechnung** wie gewohnt.
2. Die Tabelle _Anzahlungen_ von ERPNext zieht die erhaltenen Zahlungen ab. Jede Zeile zeigt die **Anzahlungsrechnung**, mit der ihre Zahlung verknüpft ist.
3. Speichern und buchen Sie die Rechnung.

Der Abzug geschieht von selbst dank der beiden Vorgaben für **Ausgangsrechnungen**, die die App setzt, siehe [Einrichtung](setup.md).

Die Zahlungsbedingungen der Schlussrechnung bestimmt ERPNext selbst. Mit _Zahlungsbedingungen aus Auftrag/Angebot automatisch abrufen_ in den **Buchhaltungseinstellungen** wendet ERPNext alle Zeilen des Zahlungsplans des **Auftrags** erneut auf den Betrag an, der nach den Anzahlungen bleibt. Teilt der **Auftrag** seine Zahlungsbedingungen auf, legen Sie die Bedingungen der Schlussrechnung im Entwurf fest.

## Hinweise

- **Unbezahlte Anzahlungsrechnungen** werden nicht abgezogen, von teilweise bezahlten nur die erhaltenen Zahlungen. Beim Speichern des Entwurfs listet die Rechnung jede nicht vollständig bezahlte **Anzahlungsrechnung** des **Auftrags** mit ihrem offenen Betrag auf. Diese werden geschlossen, sobald der **Auftrag** vollständig abgerechnet ist. Eine ohne jede Zahlung kann stattdessen eine Stornorechnung bekommen.
- **Zahlung nicht abgezogen**: Wurde eine Schlussrechnung storniert, die eine Zahlung abgezogen hatte, zieht ERPNext diesen Betrag in der nächsten Schlussrechnung nicht wieder ab; abgezogen wird nur, was noch dem **Auftrag** zugeordnet ist. Die Rechnung weist nur darauf hin, wenn sie von dieser Zahlung gar nichts abzieht; prüfen Sie nach einer stornierten Teilschlussrechnung den abgezogenen Betrag selbst.

## Ausweis der abgezogenen Zahlungen

Die Schlussrechnung weist jede abgezogene Zahlung mit der darin enthaltenen Umsatzsteuer aus, wie es das Umsatzsteuergesetz verlangt:

- auf Papier mit dem Druckformat "Sales Invoice with Advance Payments". Es ist nicht als Standard gesetzt; wählen Sie es für die **Ausgangsrechnung**, wenn Sie es nutzen möchten. Eine Site mit eigenem Druckformat für **Ausgangsrechnungen** muss dieses selbst anpassen, siehe [Einrichtung](setup.md);
- in der E-Rechnung als vorausbezahlter Betrag mit einem Hinweis, der dieselben Zeilen enthält.

Jede Zeile zeigt das Datum des Zahlungseingangs und den in dieser Rechnung abgezogenen Betrag. Bei einer Zahlung auf eine **Anzahlungsrechnung** zeigt sie außerdem die **Anzahlungsrechnung** und die in diesem Betrag enthaltene Umsatzsteuer. Eine Zahlung, deren **Anzahlungsrechnung** storniert wurde, erscheint als einfache Zahlung.

Das Druckformat druckt außerdem den _Steuerbefreiungsgrund_ der **Ausgangsrechnung**, wenn er gesetzt ist.

## Teilschlussrechnungen

Ein **Auftrag** kann mit mehreren Schlussrechnungen abgerechnet werden. Jede zieht den ihr zugeordneten Teil der Zahlungen ab und weist die darin enthaltene Umsatzsteuer aus. Eine Zahlung kann auf mehrere Schlussrechnungen verteilt abgezogen werden.
