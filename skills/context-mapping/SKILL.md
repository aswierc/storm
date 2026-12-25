---
name: context-mapping
description: "Prowadź warsztat DDD Context Mapping niezależnie od innych etapów. Użyj, gdy użytkownik chce odkryć lub zweryfikować granice Bounded Contexts, różne znaczenia tych samych nazw, odpowiedzialność za decyzje i relacje upstream/downstream oraz opracować mapę kontekstów."
---

# Context Mapping

Przeczytaj [zasady rozmowy i wspólny format modelu](references/workshop.md). Użyj dołączonego `scripts/workshop.py` do walidacji i odświeżenia tablicy zgodnie z tym opisem. Ustaw etap `context-mapping`. Zacznij od wybranej granicy, zmiany języka lub pary obszarów. Nie wymagaj ukończonego Design Level.

## Zbadaj znaczenie i odpowiedzialność

1. Zbierz przykłady przełomowych zdarzeń, odmiennych definicji, cykli życia i rozbieżnych reguł. Szukaj miejsca, w którym zmienia się prawo do podjęcia decyzji. Wybierz najistotniejszą niejasność. Zapytaj np. „Kto rozstrzyga, czy zgłoszenie na zajęcia jest kompletne?”. Nie wysyłaj kwestionariusza.
2. Sprawdź hipotezę granicy na jednym przypadku. Ustal, czy użycie tego samego słowa w dwóch miejscach oznacza to samo, jakie zmiany są niezależne i kto ustala reguły. Dla dwóch znaczeń utwórz dwie karty `term` z nazwą obszaru i lokalną definicją. Powiąż je z kontekstami.
3. Dla `context` opisz w `note` odpowiedzialność, język, właściciela decyzji i to, czego obszar nie rozstrzyga, na ile wiadomo. Podeprzyj propozycję konkretnymi faktami z procesu. Nie utożsamiaj zespołu, katalogu, systemu, wdrożenia, subdomeny i agregatu z kontekstem. Oznacz zewnętrzny system jako `external`, jeśli jego model pozostaje nieznany.

## Zbadaj relację

- Wybierz jedną wymianę. Kto może narzucić zmianę znaczenia lub kontraktu? Kto musi się dostosować? Zadaj tylko jedno z tych pytań naraz i pomiń znane odpowiedzi. Odróżnij zależność modelu od kierunku komunikatu lub zapytania.
- Gdy zależność jest znana, połącz kartę upstream z downstream i opisz w `label` sens zależności oraz przedmiot wymiany. Kierunek upstream → downstream oznacza wpływ na model. Dla równorzędnej relacji opisz ją jako wzajemną. Jeśli brak podstaw do ustalenia kierunku, połącz Hot Spot z obiema stronami. Nie zgaduj.
- Ustal, kto tłumaczy pojęcia, negocjuje zmiany i ponosi konsekwencje niezgodności. Używaj nazw wzorców takich jak ACL, Conformist, Customer/Supplier, Partnership lub Published Language tylko z uzasadnieniem. Integracja API sama nie dowodzi wzorca. Rozdziel aktualną współpracę od proponowanej zmiany.
- Utrwal kontrakt znaczeniowy w `decision` powiązanej z obiema stronami. Zapisz przekazywany fakt, moment obowiązywania, odpowiedzialność i skutki braku potwierdzenia, jeśli je ustalono. Przy regule przekraczającej granicę sprawdź, kto i kiedy może ją zagwarantować. Zostaw nierozstrzygnięty wymóg jako Hot Spot.
- Zakończ odczytaniem jednej relacji z perspektywy obu stron. Pokaż mapę ustaleń i oddziel propozycje od potwierdzonych zależności. Pozostaw decyzje wdrożeniowe poza warsztatem.
