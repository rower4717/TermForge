"""Offline, versioned help displayed within the main window."""
import tkinter as tk
from tkinter import ttk
from appearance import dark_mode

SECTIONS = (
("Do czego służy TermForge", "TermForge to klient SSH dla Windows. Pozwala zarządzać zdalnymi komputerami i serwerami, wykonywać polecenia w terminalu oraz edytować pliki tekstowe przez SFTP."),
("Połączenia i zapisane sesje", "W zakładce Sesje podaj adres IP lub nazwę hosta, port (zwykle 22), login i hasło. Połącz otwiera terminal w nowej karcie. Zapisz sesję zachowuje dane; dwuklik na liście otwiera zapisane połączenie. Nowa czyści formularz, Usuń usuwa zapisaną sesję. Hasła zapisane za pomocą DPAPI można odczytać na tym samym koncie Windows. Przy pierwszym połączeniu porównaj odcisk klucza hosta z zaufanym odciskiem serwera. Krzyżyk × zamyka daną sesję."),
("Terminal i skróty", "Ctrl+C kopiuje zaznaczenie, a bez zaznaczenia wysyła przerwanie do serwera. Ctrl+V wkleja bez pytania; wielowierszowe polecenia mogą zostać wykonane od razu. Ctrl+A zaznacza treść widocznego terminala. Ctrl+F wyszukuje tekst. Przeciągnięcie lewym przyciskiem zaznacza tekst, kliknięcie lub Escape usuwa zaznaczenie. Kółko przewija historię. Ctrl+plus zwiększa czcionkę, Ctrl+minus zmniejsza ją; działa też Ctrl+kółko myszy. Rozmiar jest zapamiętywany według IP. Zmiana czcionki nie zmienia siatki znaków ani historii terminala; widok podąża za aktualnym kursorem, a wcześniejsze wiersze pozostają dostępne przez przewijanie."),
("Menedżer plików SFTP", "Obok Autołączenia wybierz Terminal lub Pliki. Lewy panel pokazuje komputer, prawy serwer. Dwuklik otwiera katalog, strzałka w górę lub .. wraca do nadrzędnego. Wpisz ścieżkę i kliknij Idź. Kolumny umożliwiają sortowanie. Prawy przycisk otwiera operacje katalogów i plików. Wysyłaj i pobieraj pojedyncze pliki przyciskami lub przeciągając między panelami. Transfer działa w tle i nie nadpisuje istniejących plików. Usuwanie katalogów tylko pustych. Starsza sesja SSH wymaga ponownego otwarcia w celu obsługi nowych operacji. Przełączanie widoku zachowuje katalogi i terminal."),
("Edytor plików", "Kliknij prawym przyciskiem myszy na nazwę pliku widoczną w terminalu (np. po ls) i wybierz Edytuj. Menu zawiera też Kopiuj i Wklej. Bieżący katalog jest rozpoznawany z typowego promptu Linuksa; nazwy ze spacjami mogą wymagać ręcznego podania ścieżki. W połączonej sesji możesz też kliknąć Edytuj plik i podaj ścieżkę bezwzględną, np. /etc/hosts. Edytor obsługuje tekst UTF-8 do 4 MB, numerację wierszy, Ctrl+S (zapis), Ctrl+F (znajdź), Ctrl+H (zamień). Zapis wymaga uprawnień użytkownika SSH i obsługi SFTP. Program sprawdza, czy plik nie zmienił się na serwerze. Przy zamykaniu pyta o niezapisane zmiany. Polecenie nano wpisane bezpośrednio w terminalu nie jest jeszcze automatycznie przechwytywane."),
("Wygląd i skróty", "W zakładce Ustawienia → Wygląd i skróty wybierz motyw jasny, ciemny albo systemowy. Możesz ustawić rozmiar czcionki, tło, kolor promptu, polecenia i wyniku oraz włączać i wyłączać skróty. Zapisz ustawienia utrwala wybór. W sekcji Rozmiar czcionki we wszystkich terminalach wpisz rozmiar (8–32) i kliknij Zastosuj do wszystkich. Zmiana jest zapisywana i obejmuje wszystkie otwarte oraz przyszłe terminale, zastępując indywidualne rozmiary. Skróty konfigurowalne obowiązują dla nowych sesji. Kolory ANSI serwera mają pierwszeństwo, a rozpoznawanie nietypowych promptów może być niedokładne."),
("Aktualizacje i powrót do poprzedniej wersji", "Rama sprawdza dostępność aktualizacji podczas uruchamiania. W zakładce Ustawienia → Aktualizacje można też sprawdzić, pobrać i przetestować nowe wydanie. Pasek pokazuje postęp pobierania i etapy instalacji wewnętrznej. Możesz wybrać starszą zainstalowaną wersję lub wrócić do poprzedniej. Zapisane sesje i ustawienia są przechowywane oddzielnie. Sesje SSH działają w osobnych procesach. Przy przełączeniu na zgodne wydanie połączenia pozostają otwarte. Przed zmianą interfejsu zamknij edytory. Starsze wydania bez obsługi niezależnych sesji są blokowane, gdy sesje są aktywne."),
("Przyciski poleceń", "W Ustawienia → Przyciski poleceń wpisz nazwę i polecenie, np. Wyczyść oraz clear. Kliknij Dodaj. Zmiany listy są zapisywane automatycznie po dodaniu, zmianie, usunięciu lub przestawieniu przycisku. Możesz zmienić, usunąć i przestawić przyciski. Są wspólne dla wszystkich sesji, pojawiają się przy adresie hosta. Dla każdego przycisku wybierz opcję Wykonaj polecenie z Enterem. Zaznaczona wykonuje polecenie od razu; odznaczona tylko wpisuje tekst. Dotychczasowe przyciski pozostają domyślnie bez Enter. Dłuższa lista jest dostępna pod Więcej. Zmiany działają bez ponownego łączenia."),
("Diagnostyka", "W Ustawienia → Diagnostyka włącz pełne logi lokalne. Rejestrują czasy, rozmiary, kolejki, Enter, CR/LF, blokady renderowania i błędy bez treści poleceń, odpowiedzi ani haseł. Kopiuj logi eksportuje ostatnie 5000 zdarzeń; pliki są dostępne w folderze logów. Pełne logi silnika wymagają nowej sesji SSH. Nie wykonuje się żadnych dodatkowych poleceń na serwerze."),
("Pasek stanu", "Pokazuje stan połączenia, wysyłanie i odbieranie danych, błędy oraz liczniki transmisji. Oczekiwanie na dane nie oznacza, że polecenie na serwerze zakończyło się. Postęp aktualizacji pojawia się na osobnym pasku.")
)

RECONNECT_INFO = 'Autołączenie działa w nowych sesjach: próby co 5–30 sekund po utracie SSH. Sesje z silnika 0.16.1 zachowują połączenie podczas aktualizacji, ale wymagają jednorazowego ponownego otwarcia, by korzystać z autołączenia.'

class HelpPage(ttk.Frame):
    def __init__(self,parent,version,settings,close):
        super().__init__(parent,padding=14)
        ttk.Button(self,text="Zamknij instrukcję",command=close).pack(anchor="e")
        body=ttk.Frame(self)
        body.pack(fill="both",expand=True)
        dark=dark_mode(settings.get("theme","Systemowy"))
        self.text=tk.Text(body,wrap="word",padx=18,pady=14,font=("Segoe UI",11),background="#202124" if dark else "#ffffff",foreground="#eeeeee" if dark else "#202124")
        scroll=ttk.Scrollbar(body,command=self.text.yview)
        scroll.pack(side="right",fill="y")
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left",fill="both",expand=True)
        self.text.tag_configure("title",font=("Segoe UI",18,"bold"),spacing3=12)
        self.text.tag_configure("heading",font=("Segoe UI",13,"bold"),spacing1=12,spacing3=5)
        self.text.insert("end","TermForge "+version+" — instrukcja obsługi\n","title")
        for heading,body in SECTIONS:
            self.text.insert("end",heading+"\n","heading")
            self.text.insert("end",body+"\n")
        self.text.configure(state="disabled")
