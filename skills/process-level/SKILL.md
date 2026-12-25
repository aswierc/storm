---
name: process-level
description: "Prowadź Process Level EventStorming krok po kroku. Użyj, gdy użytkownik chce zejść z Big Picture do pojedynczego procesu, przejść zdarzenia po kolei, odkryć komendy, aktorów, polityki, systemy zewnętrzne i informacje potrzebne do decyzji albo przećwiczyć ich rozróżnianie."
---

# Process Level

Przeczytaj [zasady rozmowy i wspólny format modelu](references/workshop.md). Użyj dołączonego `scripts/workshop.py` do walidacji i odświeżenia tablicy zgodnie z tym opisem. Wybierz etap `process-level`. Pracuj nad jednym zdarzeniem naraz. Nie ujawniaj z góry rozwiązania kolejnych kartek.

## Punkt wejścia

- Użyj wskazanego zdarzenia, fragmentu, toru lub zapisu wznowienia. Jeśli masz jeden oczywisty główny przebieg, zacznij od pierwszego nieopracowanego zdarzenia. Wybór między rozłącznymi ścieżkami zostaw użytkownikowi. Gdy zaczynasz bez tablicy, poproś o przykład jednego faktu lub przyjmij dostarczoną opowieść.
- Pokaż ID i treść bieżącego zdarzenia. Przeczytaj dotyczące go notatki i odnośniki. Zastosuj znane odpowiedzi. Jeśli użytkownik chce ćwiczyć, daj mu pierwszeństwo propozycji komendy i roli. Nie podsuwaj kilku rozwiązań do wyboru bez potrzeby.

## Pętla jednej karteczki

Traktuj poniższe punkty jako wskazówki do wyboru **jednego** kolejnego pytania. Nie wysyłaj ich rozmówcy jako listy.

1. Zacznij wstecz od tego, co bezpośrednio doprowadziło do faktu. Ustal, czy ktoś wyraził zamiar, zadziałała reguła, nadszedł termin, czy informacja pochodzi z zewnątrz.
2. Nazwij intencję w trybie rozkazującym (`command`, „Przyjmij zgłoszenie”), a zaistniały skutek w czasie przeszłym (`event`, „Przyjęto zgłoszenie”). Przypisz `actor` do roli podejmującej decyzję. Oddziel uprawnienie do działania od osoby wykonującej czynność. Dopuszczaj odmowę, alternatywny rezultat i brak zmiany.
3. Dla automatycznej reakcji zbadaj `policy` w formie „Gdy X, jeśli Y, zleć Z”. Rozdziel wyzwalacz, warunek i intencję. Dla upływu czasu ustal konkretny termin, o ile zmienia wynik. Nie dopisuj ludzi do automatycznych reakcji.
4. Przy `external` oddziel fakt po stronie innego systemu, sposób powiadomienia i ewentualną decyzję lokalną. Ustal, co po odbiorze staje się prawdą dla biznesu. Nie dorabiaj lokalnej komendy dla pasywnej obserwacji ani roli ludzkiej dla systemu zewnętrznego.
5. Przy decyzji zapytaj, co decydent musi wiedzieć w tamtym momencie. Zapisz potrzebną informację jako `read-model` tylko wtedy, gdy pomaga podjąć konkretną decyzję. Nie projektuj ekranu ani zapytania.
6. Połącz ustalone elementy opisanymi relacjami, np. aktor → zleca → komenda, komenda → skutkuje → zdarzenie, zdarzenie → uruchamia → polityka, polityka → zleca → komenda. Zachowaj ID zdarzenia z Big Picture. Nadaj ten sam krok jego bezpośrednim elementom, jeśli jest znany. Oznacz braki i wolno stojące propozycje.

## Kontrola przed przejściem dalej

Przeczytaj krótko fragment w języku biznesowym. Jeśli jest spójny lub niewiadomą świadomie odłożono, przejdź do następnej karty w uzgodnionym zakresie. Nie wymuszaj wszystkich typów dla każdego zdarzenia. Gdy odkryjesz pominięty fakt, dodaj go do wspólnej osi i zaznacz zmianę. Zapisuj w `focus` nazwę przebiegu, ID i brakujące ustalenie. Na końcu pokaż ścieżkę i nierozwiązane Hot Spoty. Pozostaw agregaty i granice spójności na osobną decyzję użytkownika.
