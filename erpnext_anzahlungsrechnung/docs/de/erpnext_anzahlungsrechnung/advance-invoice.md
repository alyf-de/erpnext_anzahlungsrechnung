---
title: Anzahlungsrechnung erstellen
translated_from_rev: eb89248
---

Mit einer **Anzahlungsrechnung** berechnen Sie einen **Auftrag**, bevor etwas geliefert ist. Sie ist eine vollständige Rechnung mit eigenem Nummernkreis, bucht aber selbst nichts.

## Aus dem Auftrag erstellen

1. Öffnen Sie einen gebuchten **Auftrag**. Er darf nicht "Geschlossen", "Abgeschlossen" oder "Zurückgestellt" und nicht vollständig abgerechnet sein.
2. Klicken Sie auf _Erstellen → Anzahlungsrechnung_. Der Dialog _Anzahlungsrechnung erstellen_ zeigt die Auftragssumme, den bereits als Anzahlung berechneten und den bereits erhaltenen Betrag.
3. Wählen Sie unter _Abrechnen_, was berechnet wird:
   - _Prozentsatz des Auftrags_: Geben Sie den _Prozentsatz_ der Nettosumme des **Auftrags** ein. Die **Anzahlungsrechnung** bekommt eine Position je Artikelsteuervorlage des **Auftrags**, in der Regel also je Steuersatz.
   - _Alle Artikel_: Die **Anzahlungsrechnung** bekommt die Positionen des **Auftrags**.
4. Klicken Sie auf _Erstellen_. Ein Entwurf der **Anzahlungsrechnung** öffnet sich.
5. Prüfen Sie den Entwurf, speichern und buchen Sie ihn.

Bei _Alle Artikel_ werden feste Kosten des **Auftrags** (Steuerzeilen der Art "IST", etwa Fracht) vollständig übernommen, auch wenn Sie Positionen verringern oder entfernen. Bei einem Prozentsatz werden sie mit demselben Anteil berechnet. Fracht aus einer **Versandregel**, die nach Nettosumme oder Gewicht rechnet, wird aus den verbleibenden Positionen neu berechnet.

Hat der **Auftrag** einen Rabatt auf den Gesamtbetrag oder einen festen Rabattbetrag, bietet der Dialog nur _Prozentsatz des Auftrags_ an.

Der Prozentsatz ist vorbelegt: Hat der Zahlungsplan des **Auftrags** mehrere Zeilen, wird der Anteil bis zur nächsten Zeile vorgeschlagen, die noch nicht durch **Anzahlungsrechnungen** abgedeckt ist. Sind alle Zeilen außer der letzten abgedeckt, wird nichts vorgeschlagen. Sonst bekommt die erste **Anzahlungsrechnung** eines **Auftrags** den _Standard-Prozentsatz_ aus den **Einstellungen Anzahlungsrechnung**.

Sie können auch mit einer neuen **Anzahlungsrechnung** beginnen: Wählen Sie den **Auftrag** aus, dann öffnet sich derselbe Dialog. Sobald der Entwurf Positionen hat, lässt sich das Feld _Auftrag_ nicht mehr ändern.

## Was aus dem Auftrag kommt

Unternehmen, Kunde, Währung, Preisliste und Preise kommen aus dem **Auftrag**. Um einen Teil des **Auftrags** zu berechnen, können Sie Positionen verringern oder entfernen. Positionen hinzufügen oder neu aus einer Preisliste bepreisen können Sie nicht.

Um in einem Entwurf neu anzufangen, klicken Sie auf _Positionen aus Auftrag holen_. Das ersetzt die Positionen. Adressen, Termine, Steuern und Zahlungsbedingungen werden dabei ebenfalls neu aus dem **Auftrag** übernommen.

Der _Steuerbefreiungsgrund_ des **Auftrags** (ein Feld der App ERPNext Germany) wird übernommen und gedruckt. Er wird nicht aus den Positionen neu gebildet: Trifft er nach dem Entfernen von Positionen im Entwurf nicht mehr zu, leeren Sie das Feld.

## Fälligkeit und Zahlungsbedingungen

Eine **Anzahlungsrechnung** hat genau eine Zeile im Zahlungsplan. Die Fälligkeit ergibt sich so:

1. Hat der Zahlungsplan des **Auftrags** eine Zeile, die noch nicht durch **Anzahlungsrechnungen** abgedeckt ist (alle Zeilen außer der letzten, die zur Schlussrechnung gehört), gilt deren Fälligkeitsdatum, aber nicht vor dem Buchungsdatum.
2. Sonst, wenn die Vorlage Zahlungsbedingungen des **Auftrags** genau eine Bedingung ohne Skonto hat, wird diese auf das Buchungsdatum der **Anzahlungsrechnung** angewandt.
3. Sonst ist die **Anzahlungsrechnung** am Buchungsdatum plus dem _Zahlungsziel_ aus den **Einstellungen Anzahlungsrechnung** fällig.

Die Zahlungsbedingung einer **Anzahlungsrechnung** kann kein Skonto gewähren. Eine Vorlage Zahlungsbedingungen mit mehreren Bedingungen ist ebenfalls nicht möglich. Einen Nachlass gewähren Sie in der Schlussrechnung, siehe [Zahlung erfassen](payment.md).

## Grenzen

- Was Schlussrechnungen abgerechnet haben und der noch von keiner Schlussrechnung abgezogene Teil der **Anzahlungsrechnungen** des **Auftrags** dürfen zusammen seine Nettosumme nicht übersteigen. Eine geschlossene **Anzahlungsrechnung** zählt nur mit dem, was auf sie gezahlt wurde.
- Unternehmen, Kunde und Währung müssen mit dem **Auftrag** übereinstimmen.
- Das Forderungskonto des Kunden muss in der Währung der **Anzahlungsrechnung** geführt sein; ein **Auftrag** in einer anderen Währung als der des Forderungskontos erhält deshalb keine **Anzahlungsrechnung**. Um zu einem solchen **Auftrag** eine Zahlung über die ERPNext-Schaltfläche zu erfassen, entfernen Sie in den **Einstellungen Anzahlungsrechnung** den Haken bei _Zahlungsschaltflächen von ERPNext im Auftrag ausblenden_.

## Voraussichtliche Lieferung bzw. Leistung

Das voraussichtliche Liefer- bzw. Leistungsdatum und der Leistungszeitraum kommen aus dem **Auftrag**: _Liefertermin_ sowie _Von-Datum_ und _Bis-Datum_ im Abschnitt _Automatische Wiederholung_. Im Entwurf können Sie sie im Abschnitt _Voraussichtliche Lieferung bzw. Leistung_ ändern.

Der Ausdruck zeigt den Zeitraum, falls einer angegeben ist, sonst das Datum. Die E-Rechnung enthält beides. Fehlt beides, steht im Ausdruck, dass der Termin noch nicht vereinbart ist.

## Versenden

Drucken Sie die **Anzahlungsrechnung** mit dem Druckformat "Advance Invoice". Ist eu_einvoice installiert, hat eine gebuchte **Anzahlungsrechnung** mit _E-Rechnungs-Profil_ (vom Kunden übernommen) auch eine E-Rechnung: Nutzen Sie im Menü _E-Rechnung herunterladen_. Siehe [Einrichtung](setup.md).

## Status

| Status | Bedeutung |
|---|---|
| "Unbezahlt", "Teilweise bezahlt", "Überfällig", "Bezahlt" | Richtet sich nach den erhaltenen Zahlungen und der Fälligkeit. |
| "Storno ausgestellt" | Zur **Anzahlungsrechnung** gibt es eine Stornorechnung. Die Stornorechnung selbst hat den Status "Storno". |
| "Geschlossen" | Eine Rechnung mit offenem Betrag, deren **Auftrag** vollständig abgerechnet ist, oder eine von Hand geschlossene. |

Eine Rechnung mit offenem Betrag ist "Geschlossen", solange ihr **Auftrag** vollständig abgerechnet ist. Wird eine Rechnung nicht bezahlt, obwohl der **Auftrag** noch nicht vollständig abgerechnet ist, klicken Sie im Formular auf _Schließen_. _Wiedereröffnen_ macht das rückgängig.

## Im Auftrag

Der **Auftrag** zeigt im Feld _Anzahlung berechnet_ den als Anzahlung berechneten Betrag: die Gesamtbeträge seiner **Anzahlungsrechnungen** ohne die stornierten.

Auf Wunsch zeigt auch der Balken der Spalte _% Abgerechneter Betrag_ in der Liste der **Aufträge** die Anzahlung. Schalten Sie dazu _Anzahlung berechnet in der Auftragsliste zeigen_ in den **Einstellungen Anzahlungsrechnung** ein, siehe [Einrichtung](setup.md).
