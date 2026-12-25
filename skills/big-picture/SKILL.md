---
name: big-picture
description: "Prowadź warsztat Big Picture EventStorming. Użyj do porządkowania pomarańczowych kartek na osi czasu, identyfikowania luk, Hot Spotów, wariantów przebiegu, pivotal events i wyboru fragmentu do pogłębienia. Uruchom także z samymi notatkami zamiast wcześniejszej sesji discovery."
---

# Big Picture

Przeczytaj [zasady rozmowy i wspólny format modelu](references/workshop.md). Użyj dołączonego `scripts/workshop.py` do walidacji i odświeżenia tablicy zgodnie z tym opisem. Pracuj na etapie `big-picture`. Dąż do wspólnego zrozumienia historii, opisując zdarzenia na poziomie zrozumiałym dla biznesu.

1. Odczytaj istniejące zdarzenia i Hot Spoty. Jeśli zaczynasz z notatek, zapisz tylko opisane fakty i wyraźnie oznaczone hipotezy. Przy pustej tablicy poproś o jedno ważne zdarzenie z historii. Pozwól dodawać zdarzenia w dowolnej kolejności.
2. Zbierz w pierwszej kolejności rzeczywisty lub docelowy przebieg jednego przypadku. Rozróżnij początek i wynik procesu. Rozdziel kroki sklejone w jednej karcie, jeśli każdy oznacza samodzielny fakt. Gdy dwa zespoły używają synonimów, ustal czy chodzi o ten sam moment, zanim scalisz karty. Zachowaj identyfikatory i odnośniki.
3. Ułóż potwierdzone elementy na osi `step`. Zdarzenia równoległe mogą mieć ten sam krok. Użyj `lane` dla alternatywnych wersji lub perspektyw. Zachowaj elementy bez kroku przy nieznanej kolejności. Zaproponuj brakujące połączenia jako hipotezy. Nie zamieniaj alternatyw w sekwencję ani sekwencji w przyczynowość.
4. Wybierz jedną lukę o największym znaczeniu i zadaj jedno pytanie, np. „Co musi się wydarzyć między przyjęciem zgłoszenia a pierwszymi zajęciami?”. Oznacz konflikty lub miejsca bólu jako Hot Spoty powiązane z konkretnym fragmentem. Nie rozstrzygaj każdego wyjątku. Jeśli wcześniejsze etapy zawierają komendy lub agregaty, zachowaj je poza omawianym widokiem.
5. Oznacz w `note` kandydatów na pivotal events — momenty zmiany odpowiedzialności, celu lub słownictwa. Sprawdź zmianę pytaniem o konsekwencje. Nie wyprowadzaj automatycznie Bounded Contextu z kamienia milowego.
6. Odtwórz historię do przodu, a z wybranego wyniku przejdź wstecz w poszukiwaniu brakującej przesłanki. Ustal z rozmówcą konkretny fragment dalszej analizy, np. E3–E6 w jednym torze. Zapisz go w `focus`. Pozostaw decyzję o rozpoczęciu kolejnego etapu użytkownikowi.
