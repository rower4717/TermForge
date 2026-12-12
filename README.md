# TermForge

Etap 1 — niezależna rama Windows x64, bez terminala SSH.

Rama jest osobnym programem, nie częścią wymienianego płótna.
Wersje są instalowane obok siebie w %LOCALAPPDATA%/TermForge/versions/.
Wspólny katalog data/ nigdy nie jest nadpisywany przez instalator płótna.
state.json zawiera aktywną i poprzednią wersję; zapis atomowy.
Rama pobiera publiczne wydania GitHub bez tokenu, sprawdza SHA-256 i manifest,
rozpakowuje do katalogu tymczasowego, a następnie przełącza wersję.
Nie usuwa starych wersji. Ręczny wybór wersji i rollback są dostępne w GUI.
Przy awarii startu lub braku sygnału gotowości (20 s) próbuje poprzedniej wersji.
Jeżeli obie wersje zawodzą, pokazuje błąd; sama rama nadal działa.
Rollback nie jest kopią zapasową danych użytkownika: przyszłe płótna muszą
zachować zgodność formatu danych lub mieć bezpieczne migracje.

## Uruchomienie

Z wydania GitHub pobierz TermForge-Frame-windows-x64.zip, rozpakuj do
stałego katalogu i uruchom TermForge-Frame.exe. Nie wymaga Pythona ani tokenu.
Rama sprawdza aktualizacje na starcie; wybierz Pobierz i ustaw, następnie
Uruchom aplikację. Pierwsze płótno jest tylko demonstracyjne.

## Testy i kompilacja

Python 3.12, standardowy tkinter. Testy: python -m unittest -v.
GitHub Actions buduje pliki EXE za pomocą PyInstaller i publikuje wydanie testowe.
Rama 1.0.0 i płótna mają niezależną numerację. Protokół pakietu: 1.
Kontrola SHA-256 wykrywa uszkodzenia pobrania, nie stanowi niezależnego
podpisu kryptograficznego wydania. Publikacja opiera się na zaufaniu do GitHub
i konta repozytorium. Obecny etap nie aktualizuje samej ramy.

## Kolejne etapy (niezaimplementowane)

Terminal SSH, sesje, skróty Ctrl+C/Ctrl+V, graficzny edytor zdalny.
