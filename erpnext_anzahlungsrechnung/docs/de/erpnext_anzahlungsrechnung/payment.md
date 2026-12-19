---
title: Zahlung erfassen
translated_from_rev: c6a4f51
---

Die Zahlung auf eine **Anzahlungsrechnung** ist eine normale **Zahlung** auf den **Auftrag**, die mit der **Anzahlungsrechnung** verknüpft ist. ERPNext zählt sie als Anzahlung auf den **Auftrag**, und die Schlussrechnung zieht sie ab.

## Zahlung erfassen

1. Öffnen Sie die gebuchte **Anzahlungsrechnung**.
2. Klicken Sie auf _Erstellen → Zahlung_. Eine **Zahlung** auf den **Auftrag** öffnet sich, im Feld _Anzahlungsrechnung_ steht die **Anzahlungsrechnung**.
3. Prüfen Sie Betrag und Datum und buchen Sie die Zahlung.

Offener Betrag und Status der **Anzahlungsrechnung** richten sich nach der Zahlung.

## Eine Zahlung je Anzahlungsrechnung

Erfassen Sie für jede **Anzahlungsrechnung** eine eigene **Zahlung**. Eine Überweisung, die zwei Rechnungen begleicht, erfassen Sie als zwei Zahlungen.

Beim Speichern darf eine solche Zahlung außer dem **Auftrag** nur **Ausgangsrechnungen** zu demselben **Auftrag** referenzieren; alles andere wird abgelehnt. Eine spätere Zuordnung im **Zahlungsabgleich** wird nicht geprüft. Gleichen Sie einen Überschuss deshalb nur mit Rechnungen desselben **Auftrags** ab, und begleichen Sie andere Belege mit einer separaten **Zahlung**.

## Überzahlung

Eine Zahlung über dem offenen Betrag bekommt einen Hinweis. Die Schlussrechnung weist die ganze Zahlung als auf die **Anzahlungsrechnung** erhalten aus, mit der Umsatzsteuer zu deren Sätzen. Einen Überschuss, der woanders hingehört, erfassen Sie besser als separate **Zahlung**.

## Kein Skonto

Die Zahlungsbedingung einer **Anzahlungsrechnung** kann kein Skonto gewähren, und eine aus der **Anzahlungsrechnung** (oder vom Bankabgleich) erstellte Zahlung übernimmt das Skonto des **Auftrags** nicht. ERPNexts eigenes _Erstellen → Bezahlung_ im **Auftrag** (standardmäßig ausgeblendet) würde es abziehen. Die Schlussrechnung zieht ab, was eingegangen ist, mit der darin enthaltenen Umsatzsteuer. Ein Nachlass gehört deshalb in die Schlussrechnung.

## Bankabgleich

Ist die App [banking](https://github.com/alyf-de/banking) installiert, werden offene **Anzahlungsrechnungen** in der Währung des Bankkontos in ihrem **Bankabgleich Beta** als Treffer angeboten, sobald dort der Filter _Anzahlungsrechnung_ angehakt ist. Damit er standardmäßig angehakt ist, nehmen Sie ihn in den **Bankeneinstellungen** unter _Beleg-Abgleichsstandards_ auf. **Anzahlungsrechnungen** lassen sich nur mit einem Zahlungseingang abgleichen und nicht zusammen mit anderen Belegen. Mehrere **Anzahlungsrechnungen** lassen sich gemeinsam abgleichen.

## Zahlungsschaltflächen von ERPNext im Auftrag

Standardmäßig blendet das Formular des **Auftrags** ERPNexts _Erstellen → Bezahlung_ und _Erstellen → Zahlungsaufforderung_ aus. Diese schlagen den offenen Betrag des **Auftrags** vor, nicht den der **Anzahlungsrechnung**. Erstellen Sie Zahlungen zu einem **Auftrag** aus seiner **Anzahlungsrechnung**. Eine Zahlung auf den **Auftrag** ohne Verknüpfung ist eine einfache Anzahlung: Die **Anzahlungsrechnung** bleibt unbezahlt, für die Zahlung wird keine Umsatzsteuer gebucht, und die Schlussrechnung zieht sie ab, ohne Umsatzsteuer auszuweisen. Nach dem Buchen lässt sich die Verknüpfung nicht mehr setzen; stornieren und berichtigen Sie dazu die Zahlung.

**Zahlungsaufforderungen** arbeiten derzeit nicht mit **Anzahlungsrechnungen** zusammen: Eine **Zahlungsaufforderung** zum **Auftrag** fordert den offenen Betrag des **Auftrags** oder Zeilen seines Zahlungsplans an, und eine darüber eingehende Zahlung, auch über einen Online-Zahlungslink, wird mit keiner **Anzahlungsrechnung** verknüpft.

Um die Schaltflächen anzuzeigen, entfernen Sie den Haken bei _Zahlungsschaltflächen von ERPNext im Auftrag ausblenden_ in den **Einstellungen Anzahlungsrechnung**.
