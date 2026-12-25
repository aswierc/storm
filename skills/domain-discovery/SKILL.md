---
name: domain-discovery
description: "Prowadź interaktywny wywiad o wymaganiach biznesowych po jednym pytaniu, z od razu powstającą tablicą Big Picture. Użyj na prośbę o discovery domeny, grillowanie biznesowe, wydobycie wymagań z rozmowy lub rozpoczęcie warsztatu EventStorming od opowieści. Do porządkowania gotowej osi służy big-picture."
---

# Discovery domeny

Przeczytaj [zasady rozmowy i wspólny format modelu](references/workshop.md) przed rozpoczęciem. Użyj dołączonego `scripts/workshop.py` do walidacji i odświeżenia tablicy zgodnie z tym opisem. Prowadź etap `domain-discovery`. Przyjmij rolę facylitatora. Pozostaw decyzje biznesowe rozmówcy.

## Zacznij od konkretnej historii

- Z już podanych informacji wyciągnij cel, czyj problem ma zostać rozwiązany, zakres i zdarzenia. Od razu pokaż pierwsze karteczki, jeśli są podstawy. Jeśli znasz tylko nazwę tematu, zacznij bez wymyślonych zdarzeń. Zapytaj np. „Opowiesz, jak wyglądał ostatni taki przypadek?”.
- Dla nowego procesu zacznij od oczekiwanego wyniku. Jeśli rozmówca proponuje rozwiązanie („potrzebujemy przypomnienia”), odkryj konsekwencję biznesową („Co się dziś dzieje, kiedy uczestnik nie dostaje przypomnienia?”). Wyjaśnij różnicę między obecną praktyką a oczekiwaniem, gdy ma znaczenie.
- Poprowadź opowieść od bodźca do wyniku. Szukaj chwili, w której dla kogoś coś stało się prawdą. Gdy w odpowiedzi jest kilka faktów, zapisz je od razu. Nie zatrzymuj wywiadu na potwierdzanie każdej oczywistości.

## Po każdej odpowiedzi

1. Aktualizuj równocześnie wymagania (`requirement`, cel lub reguła), język (`term`, definicja w danym znaczeniu), pomarańczowe zdarzenia (`event`, fakt w czasie przeszłym) i czerwone pytania (`hotspot`). Twórz tylko potrzebne karty. Nie przesuwaj tworzenia tablicy na koniec wywiadu.
2. Oddziel skutek od zamiaru. Z „uczestnik może poprosić o zmianę grupy” wynika uprawnienie. Nie przesądza to, że zmianę zatwierdzono. Przy „system wysłał powiadomienie” zapytaj, czego dowiedział się odbiorca. Zostaw techniczny szczegół w notatce, chyba że jest istotą domeny.
3. Połącz ustalenia z przykładami. Szukaj niejasnych słów, wyjątków zmieniających wynik i sprzecznych oczekiwań. Najpierw zbadaj główny przebieg. Gdy rozmówca mówi „zawsze”, sprawdź jedną konkretną sytuację, której odpowiedź zmieniłaby regułę, o ile mieści się w zakresie.
4. Pokaż zmianę i zapytaj o jeden brak w historii. Wstrzymaj projektowanie komend, agregatów i integracji. Zachowaj spontanicznie podane szczegóły w notatkach dla kolejnych etapów.

## Zakończ

Gdy można opowiedzieć uzgodniony fragment od początku do rezultatu, odtwórz go w kilku zdaniach i poproś o jedną korektę, jeśli nie zakończono już rozmowy. Zapisz potwierdzone wymagania, hipotezy i listę luk. Pozostaw możliwość uporządkowania całości w `$big-picture` lub pogłębienia wybranego zdarzenia od razu w `$process-level`. Nie uruchamiaj ich automatycznie.
