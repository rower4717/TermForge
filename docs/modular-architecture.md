# TermForge — zasada modułowości

Rama aktualizatora pozostaje niezależna od płótna. Płótno ma mały rdzeń i wymienne moduły funkcjonalne. Każdy skrót klawiszowy to osobny moduł, osobny identyfikator i osobny plik testów. Nie duplikujemy dostępu do schowka, zaznaczenia ani połączenia SSH — zapewniają je adaptery implementujące wspólny interfejs.

## Pierwsze moduły

- shortcuts/ctrl_c.py: kopiuje zaznaczenie; bez zaznaczenia żąda przerwania polecenia.
- shortcuts/ctrl_v.py: przekazuje tekst schowka do adaptera wklejania.
- shortcuts/core.py: wersjonowany interfejs i rejestr, który pozwala zarejestrować, zastąpić, odłączyć, wyłączyć i włączyć pojedynczy moduł.
- shortcuts/defaults.py: jawna lista wbudowanych modułów; bez automatycznego wykonywania obcych plików.

Test pojedynczego skrótu: python -m unittest -v test_shortcut_ctrl_c albo python -m unittest -v test_shortcut_ctrl_v.
Test integracji rejestru: python -m unittest -v test_shortcut_registry.
Wszystkie testy: python -m unittest -v.

## Granice i dalsza rozbudowa

Adapter GUI normalizuje zdarzenia klawiszy, wybiera kontekst (terminal lub edytor) i konsumuje zdarzenie tylko wtedy, gdy rejestr je obsłużył. Powinien izolować i raportować wyjątki modułów. Adapter terminala odpowiada za wysyłanie Ctrl+C, wklejanie wieloliniowe, ostrzeżenia przed wykonaniem poleceń i ewentualny bracketed paste. Nie należy globalnie przechwytywać klawiszy w całym Windows. Edytor ma własny kontekst i reguły, np. Ctrl+C bez zaznaczenia nie przerywa SSH.

Każda przyszła funkcja ma mieć jawny interfejs, niezależne testy oraz możliwość wyłączenia, gdy jest to technicznie sensowne. Zmiany interfejsu wymagają kontroli zgodności. W tej iteracji podmiana modułu oznacza podmianę w rejestrze lub kodzie i budowę nowego płótna; nie ma jeszcze instalowania osobnych paczek modułów w działającym EXE, GUI diagnostycznego, adapterów Windows ani SSH. Nie zmieniamy istniejącego wydania ramy. Kolejne wydanie płótna wymaga nowego numeru wersji.
