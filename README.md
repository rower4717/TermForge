# TermForge 0.4.0
Windows x64. Start: TermForge.exe. Rama 1.2.0 pozostaje niezależna.
Sesje SSH: IP/host, port, login, zapis hasła przez Windows DPAPI (to samo konto Windows), lista zapisanych sesji i karty terminala.
Terminal: Paramiko, Pyte, Ctrl+C/V/A/F jako osobne moduły, ustawienia kolorów i rozmiaru czcionki. Weryfikuj odcisk klucza hosta przed zaakceptowaniem. Zmiana klucza blokuje połączenie.
Edytor SFTP: przycisk Edytuj plik, ścieżka bezwzględna, UTF-8, zapis jawny i wykrycie zmiany zawartości. Brak sudo, brak pełnego przechwytywania polecenia nano, brak pełnej emulacji xterm i podświetlania składni. Nie wszystkie kombinacje klawiszy i tryby terminala są jeszcze obsługiwane. Wymaga testów z rzeczywistym serwerem.
Aktualizacje automatyczne przy starcie, SHA-256, test EXE, rollback w ustawieniach. Nie zamykać aktywnych sesji podczas aktualizacji.
