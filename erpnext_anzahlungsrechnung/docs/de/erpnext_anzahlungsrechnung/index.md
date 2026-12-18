---
title: Anzahlungsrechnungen
translated_from_rev: 740d5a4
---

Deutsche Anzahlungsrechnungen für ERPNext.

Eine **Anzahlungsrechnung** ist eine vollständige Rechnung mit eigenem Nummernkreis. Sie stellen sie aus einem **Auftrag** aus, bevor etwas geliefert ist. Sie bucht selbst nichts: Die Zahlung wird als normale Anzahlung auf den **Auftrag** gebucht, und die Schlussrechnung, eine **Ausgangsrechnung**, bucht den Umsatz und zieht die erhaltenen Anzahlungen ab.

## Der Ablauf

1. **Erstellen** Sie die **Anzahlungsrechnung** aus einem gebuchten **Auftrag**, über die Positionen des **Auftrags** oder über einen Prozentsatz davon.
2. **Versenden** Sie sie an den Kunden, gedruckt oder als E-Rechnung.
3. **Erfassen Sie die Zahlung** aus der **Anzahlungsrechnung** heraus als **Zahlung**.
4. **Stellen Sie die Schlussrechnung** als normale **Ausgangsrechnung** aus dem **Auftrag** aus. Sie zieht die erhaltenen Zahlungen ab.
5. **Stornieren** Sie eine **Anzahlungsrechnung** bei Bedarf mit einer Stornorechnung.

## Anleitungen

- [Einrichtung](setup.md)
- [Anzahlungsrechnung erstellen](advance-invoice.md)
- [Zahlung erfassen](payment.md)
- [Schlussrechnung](final-invoice.md)
- [Anzahlungsrechnung stornieren](cancellation.md)
- [Umsatzsteuer auf Anzahlungen](vat-on-advance-payments.md)
