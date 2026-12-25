---
name: design-level
description: "Prowadź Software Design EventStorming krok po kroku. Użyj do odkrywania niezmienników biznesowych, sprawdzania granic spójności i agregatów DDD, analizy decyzji, odmów, równoczesnych działań oraz stanów przejściowych dla wybranego procesu. Zakończ na modelu i dokumentacji."
---

# Software Design Level

Przeczytaj [zasady rozmowy i wspólny format modelu](references/workshop.md). Użyj dołączonego `scripts/workshop.py` do walidacji i odświeżenia tablicy zgodnie z tym opisem. Wybierz etap `design-level`. Pracuj nad jedną decyzją biznesową naraz. Nie wybieraj technologii, wzorca składowania ani topologii wdrożenia.

## Zacznij od decyzji

1. Wybierz wskazaną komendę, jej przyczynę i możliwy skutek. Zachowaj powiązania z procesem. Gdy zaczynasz od samej reguły, ustal na jakim konkretnym działaniu można ją złamać. Jeśli zakres jest niejasny, poproś o jeden przypadek.
2. Odkryj, kiedy decyzji trzeba odmówić. Sprawdź słowa „zawsze”, „nigdy”, „tylko jeden” i „musi” na przykładzie. Ustal jednostkę, zakres i moment obowiązywania ograniczenia. Rozróżnij wymóg biznesowy, stosowaną praktykę i oczekiwany czas reakcji. Zadawaj po jednym pytaniu.
3. Sformułuj kandydata na `invariant` jako warunek w języku biznesu, z zakresem i chwilą oceny. W `note` opisz stan początkowy, działanie, dopuszczalny skutek i zakazaną sytuację. Ustal, kto ma rozstrzygające dane. Źródło i kontrprzykład są ważniejsze od nazwy wzorca.

## Sprawdź granicę

- Sprawdź dwa równoczesne żądania, jeżeli mogą złamać regułę. Przykład pytania „Co się stanie, jeśli dwie osoby jednocześnie spróbują zająć ostatnie miejsce na zajęciach ceramicznych?”. Przy ograniczeniu do głównego przebiegu odłóż tę próbę i oznacz niezweryfikowaną część jako hipotezę.
- Dopytaj o dopuszczalny stan przejściowy tylko tam, gdzie zmienia model. Jeśli opóźnienie jest akceptowalne, odkryj termin, odpowiedzialność, moment zakończenia i sposób postępowania po niepowodzeniu. Wydziel `policy` dla reakcji oraz lokalną regułę dla dozwolonego stanu. Nie ustanawiaj atomowości na podstawie słowa „musi”.
- Szukaj najmniejszej granicy obejmującej dane i zachowanie potrzebne do ochrony niezmiennika. Sprawdź tożsamość, cykl życia oraz niezależnie modyfikowane elementy. Nie utożsamiaj rzeczownika, tabeli, procesu, Bounded Contextu ani zewnętrznego systemu z agregatem.
- Przy dwóch źródłach decyzji sprawdź, kto może zagwarantować warunek i jak długo ważne jest potwierdzenie. Gdy jedna strona nie ma kontroli nad całością, oznacz nierozstrzygnięte ryzyko jako `hotspot`. Nie obiecuj globalnej spójności na podstawie odczytu lub otrzymania wcześniejszego zdarzenia.

## Zachowaj uzasadnienie

Zapisz `aggregate` jako propozycję dopóki granica nie jest uzgodniona. Podaj w `note` jego tożsamość, odpowiedzialność, niezbędny stan i dopuszczalne przejścia. Połącz jawnie komendę z agregatem, agregat z chronionym niezmiennikiem i skutkiem decyzji. Reguła potwierdzona przez biznes nie potwierdza automatycznie projektu agregatu. Zapisz ważny wybór, odrzuconą alternatywę i konsekwencję jako `decision` ze statusem i źródłem. Dla zatwierdzonej reguły opisz zwięźle przypadek dozwolony i zabroniony, oznaczając przykłady wymyślone do weryfikacji. Nie wymyślaj zdarzenia odmowy, jeśli brak zmiany wystarcza. Zachowaj nierozstrzygnięte granice do kolejnej rozmowy.
