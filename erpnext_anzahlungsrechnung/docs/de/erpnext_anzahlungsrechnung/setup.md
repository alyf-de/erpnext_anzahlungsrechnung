---
title: Einrichtung
translated_from_rev: 2dd17f9
---

Öffnen Sie nach der Installation der App die **Einstellungen Anzahlungsrechnung**. Ändern können sie System-Manager und Leitung Buchhaltung.

## Einstellungen Anzahlungsrechnung

| Einstellung | Bedeutung |
|---|---|
| _Standard-Prozentsatz_ | Vorbelegung im Dialog für die erste **Anzahlungsrechnung** eines **Auftrags**. Gilt nicht, wenn die Zahlungsbedingungen des **Auftrags** den Betrag aufteilen: Dann bestimmt jede Zeile des Zahlungsplans den Prozentsatz. |
| _Artikelname_, _Beschreibung_, _Einheit_ | Text und Einheit der Position einer prozentualen **Anzahlungsrechnung**. Bleibt _Artikelname_ leer, steht dort "Anzahlung", bleibt _Beschreibung_ leer, ein Standardtext, beides in der Sprache des **Auftrags**. Beide Texte können die Platzhalter `{percentage}`, `{sales_order}`, `{order_date}` und `{po_no}` enthalten. Für **Aufträge** in einer anderen Sprache legen Sie eine **Übersetzung** des Textes an, die die Platzhalter unverändert lässt. |
| _Zahlungsziel_ | Fälligkeit (Buchungsdatum plus diese Tage, Standard 8), wenn weder der Zahlungsplan noch die Zahlungsbedingungen des **Auftrags** eine vorgeben. |
| _USt auf Anzahlungen buchen_ | Bucht die Umsatzsteuer einer Zahlung bei Zahlungseingang. Standardmäßig aus. Siehe [Umsatzsteuer auf Anzahlungen](vat-on-advance-payments.md). |
| _Buchungsmethode_ | Wie die Umsatzsteuer einer Zahlung gebucht wird: "Kundenkonto" (Standard) oder "Verrechnungskonto". |
| _Konten für Anzahlungen_ | Für die Methode "Verrechnungskonto": Konto erhaltene Anzahlungen und Verrechnungskonto je Steuerkonto. |
| _Anzahlung berechnet in der Auftragsliste zeigen_ | In der Liste der **Aufträge** bekommt der Balken der Spalte _% Abgerechneter Betrag_ (grün: durch Schlussrechnungen abgerechnet) eine hellere Verlängerung. Sie zeigt, wie weit der als Anzahlung berechnete Betrag über das hinausreicht, was Schlussrechnungen abgerechnet haben. Nur sichtbar, wo die Spalte angezeigt wird; wirkt nach dem Neuladen der Seite. Standardmäßig aus. |
| _Zahlungsschaltflächen von ERPNext im Auftrag zeigen_ | Standardmäßig aus: Das Formular des **Auftrags** blendet dann ERPNexts _Erstellen → Bezahlung_ und _Erstellen → Zahlungsaufforderung_ aus, die den offenen Betrag des **Auftrags** vorschlagen, nicht den der **Anzahlungsrechnung**. Zahlungen zu einem **Auftrag** erstellen Sie aus seiner **Anzahlungsrechnung**. |

## Vorgaben für Ausgangsrechnungen

Bei der Installation setzt die App zwei Vorgabewerte der **Ausgangsrechnung** für die ganze Site: Anzahlungen werden automatisch zugeordnet (_Zuweisungen automatisch zuordnen (FIFO)_, `allocate_advances_automatically`), und es werden nur Zahlungen geholt, die dem **Auftrag** zugeordnet sind (_Nur zugeordnete Zahlungen einbeziehen_, `only_include_allocated_payments`). Ohne diese Vorgaben zieht eine Schlussrechnung die Anzahlungen nicht von selbst ab.

## Nummernkreis und Berechtigungen

Den Nummernkreis der **Anzahlungsrechnung** (Standard `ARE-.YYYY.-.#####`) verwalten Sie in den **Dokumentenbenennungseinstellungen**.

Die Berechtigungen auf die **Anzahlungsrechnung** entsprechen denen der **Ausgangsrechnung**: Buchhaltungsbenutzer und Leitung Buchhaltung.

## Druckformate

Die App bringt zwei Druckformate mit:

- "Advance Invoice": das Standard-Druckformat der **Anzahlungsrechnung**.
- "Sales Invoice with Advance Payments": für die Schlussrechnung. Es weist jede abgezogene Zahlung mit der darin enthaltenen Umsatzsteuer aus, wie es das Umsatzsteuergesetz verlangt. Es ist nicht als Standard gesetzt; wählen Sie es für die **Ausgangsrechnung**, wenn Sie es nutzen möchten.

"Sales Invoice with Advance Payments" ist eine Arbeitsvorlage. Verwendet Ihre Site ein eigenes Druckformat für **Ausgangsrechnungen**, passen Sie dieses selbst an und übernehmen den Block ADVANCES aus dem Format der App, denn der Ausweis ist Pflicht.

## E-Rechnung

Ist [eu_einvoice](https://github.com/alyf-de/eu_einvoice) installiert und in der **Anzahlungsrechnung** ein E-Rechnungs-Profil gesetzt, wird sie beim Speichern und Buchen als E-Rechnung (Typcode 386) geprüft, wie es die **E-Rechnungs-Einstellungen** vorsehen, und eine gebuchte bietet im Menü _E-Rechnung herunterladen_. Das Profil wird vom Kunden in das Feld _E-Rechnungs-Profil_ der **Anzahlungsrechnung** übernommen und kann dort im Entwurf gewählt werden. Ohne Profil gibt es weder XML noch Prüfung noch _E-Rechnung herunterladen_.

Das XML wird beim Buchen nur für das Profil "XRECHNUNG" angehängt, und nur wenn _XML-Datei automatisch anhängen_ eingeschaltet ist (standardmäßig aus). Es landet in dem Feld, das unter _Anhangsfeld für XML-Datei_ eingetragen ist, wenn die **Anzahlungsrechnung** ein benutzerdefiniertes Attach-Feld dieses Namens hat, sonst wird es ein allgemeiner Anhang.

In der Schlussrechnung schreibt eu_einvoice die abgezogenen Zahlungen als vorausbezahlten Betrag mit einem Hinweis, siehe [Schlussrechnung](final-invoice.md).

## Bankabgleich

Ist die App [banking](https://github.com/alyf-de/banking) installiert, lassen sich offene **Anzahlungsrechnungen** in ihrem **Bankabgleich Beta** mit Zahlungseingängen abgleichen: Haken Sie in den Abgleichsfiltern _Anzahlungsrechnung_ an, oder nehmen Sie sie in den **Bankeneinstellungen** unter _Beleg-Abgleichsstandards_ auf, damit der Haken standardmäßig gesetzt ist. Siehe [Zahlung erfassen](payment.md).
