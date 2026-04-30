#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Składanka obrazka z kafelków (Find the code – Inversion Recruitment).
Pobiera 1200 kafelków, dopasowuje sąsiadów po krawędziach i skleja w jeden obraz.
Jeśli masz Tesseract OCR (pytesseract), skrypt spróbuje odczytać liczbę z gotowego obrazka.
"""

import os
import sys
import requests
from PIL import Image
import numpy as np

# Próba zaimportowania paska postępu (ładny dla człowieka)
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    print("Dla ładniejszego paska postępu zainstaluj: pip install tqdm")

# Opcjonalny OCR – tylko jeśli użytkownik ma Tesseract
USE_OCR = False
try:
    import pytesseract
    USE_OCR = True
except ImportError:
    pass

# ------------------------ KONFIGURACJA ------------------------
BASE_URL = "https://inversionrecruitment.blob.core.windows.net/find-the-code"
NUM_TILES = 1200          # Łączna liczba kafelków
GRID_W, GRID_H = 40, 30   # Siatka: 40 kolumn, 30 wierszy
TILE_DIR = "tiles"        # Folder, gdzie zapiszemy pobrane kafelki
OUTPUT_IMAGE = "reconstructed.png"   # Wynikowy obraz

os.makedirs(TILE_DIR, exist_ok=True)

# ------------------------ POMOCNICZE ------------------------
def komunikat(tekst, poziom=1):
    """Ładne drukowanie komunikatów – krok 1,2,3..."""
    print(f"\n{'='*60}\n>>> {tekst}\n{'='*60}")

def pobierz_kafelki():
    """Pobiera wszystkie kafelki z internetu (tylko brakujące)."""
    komunikat("Krok 1/4 – Pobieranie kafelków z serwera")
    print(f"Znajduję się w folderze: {os.path.abspath(TILE_DIR)}")
    
    do_pobrania = []
    for i in range(1, NUM_TILES + 1):
        path = os.path.join(TILE_DIR, f"{i}.png")
        if not os.path.exists(path):
            do_pobrania.append(i)
    
    if not do_pobrania:
        print("✅ Wszystkie kafelki są już na dysku. Pobieranie pominięte.")
        return
    
    print(f"📥 Do pobrania: {len(do_pobrania)} kafelków (z {NUM_TILES})")
    
    iterator = do_pobrania
    if TQDM_AVAILABLE:
        iterator = tqdm(do_pobrania, desc="Pobieranie", unit="kafelek")
    
    for idx in iterator:
        i = idx
        url = f"{BASE_URL}/({i}).png"
        path = os.path.join(TILE_DIR, f"{i}.png")
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                with open(path, "wb") as f:
                    f.write(r.content)
            else:
                print(f"⚠️ Błąd {r.status_code} dla kafelka {i}")
        except Exception as e:
            print(f"❌ Nie udało się pobrać {i}: {e}")
    
    print("✅ Pobieranie zakończone.")

# ------------------------ KLASA KAFELKA ------------------------
class Kafelek:
    """Pojedynczy kafelek z obrazkiem i zapisanymi krawędziami (RGB)."""
    def __init__(self, id, obraz):
        self.id = id
        self.obraz = obraz
        tablica = np.array(obraz)
        # Krawędzie to całe wiersze/kolumny pikseli
        self.gora = tablica[0, :, :]      # pierwszy wiersz
        self.dol  = tablica[-1, :, :]     # ostatni wiersz
        self.lewo = tablica[:, 0, :]      # pierwsza kolumna
        self.prawo= tablica[:, -1, :]     # ostatnia kolumna

    def __repr__(self):
        return f"Kafelek #{self.id}"

def wczytaj_wszystkie_kafelki():
    """Wczytuje obrazy z folderu i tworzy listę obiektów Kafelek."""
    komunikat("Krok 2/4 – Wczytywanie kafelków z dysku")
    kafelki = []
    for i in range(1, NUM_TILES + 1):
        path = os.path.join(TILE_DIR, f"{i}.png")
        if not os.path.exists(path):
            print(f"❌ Brakuje kafelka {i} – uruchom ponownie, by go pobrać.")
            sys.exit(1)
        obraz = Image.open(path).convert("RGB")
        kafelki.append(Kafelek(i, obraz))
    print(f"✅ Wczytano {len(kafelki)} kafelków.")
    return kafelki

def czy_krawedz_jest_czarna(krawedz, prog=10):
    """Sprawdza, czy krawędź jest prawie czarna (średnia jasności < prog)."""
    return np.mean(krawedz) < prog

def dopasuj_krawedzie(kafelki):
    """
    Dla każdego kafelka znajduje sąsiadów po każdej stronie.
    Zwraca słownik: {id_kafelka: {'gora': id, 'dol': id, 'lewo': id, 'prawo': id}}
    """
    komunikat("Krok 3/4 – Dopasowywanie sąsiadów (to może potrwać chwilę)")
    print("Porównuję krawędzie wszystkich par kafelków...")
    
    # Inicjalizacja słownika wyników
    sasiedzi = {k.id: {"gora": None, "dol": None, "lewo": None, "prawo": None} for k in kafelki}
    
    # Dla optymalizacji: mapa krawędzi? Tu dla ludzkiej czytelności zostawiamy proste podwójne pętle
    # ale dodajemy pasek postępu.
    lista_kafelkow = kafelki
    if TQDM_AVAILABLE:
        lista_kafelkow = tqdm(kafelki, desc="Przeszukiwanie", unit="kafelek")
    
    for k1 in lista_kafelkow:
        for k2 in kafelki:
            if k1.id == k2.id:
                continue
            
            # Sprawdzamy cztery możliwe dopasowania
            if np.array_equal(k1.prawo, k2.lewo):
                sasiedzi[k1.id]["prawo"] = k2.id
            if np.array_equal(k1.lewo, k2.prawo):
                sasiedzi[k1.id]["lewo"] = k2.id
            if np.array_equal(k1.gora, k2.dol):
                sasiedzi[k1.id]["gora"] = k2.id
            if np.array_equal(k1.dol, k2.gora):
                sasiedzi[k1.id]["dol"] = k2.id
    
    # Krótka walidacja
    samotne = [kid for kid, sas in sasiedzi.items() if all(v is None for v in sas.values())]
    if samotne:
        print(f"⚠️ Uwaga: {len(samotne)} kafelków nie ma ŻADNEGO sąsiada – czy na pewno krawędzie się zgadzają?")
    else:
        print("✅ Każdy kafelek ma przynajmniej jednego sąsiada.")
    return sasiedzi

def znajdz_rog_gorny_lewy(kafelki, sasiedzi):
    """
    Szuka kafelka, który nie ma sąsiada ani u góry, ani po lewej.
    To będzie lewy górny narożnik układanki.
    """
    for k in kafelki:
        if (sasiedzi[k.id]["gora"] is None and 
            sasiedzi[k.id]["lewo"] is None and
            czy_krawedz_jest_czarna(k.gora) and
            czy_krawedz_jest_czarna(k.lewo)):
            print(f"🏁 Znaleziono narożnik: {k.id} (górny lewy)")
            return k
    # Awaryjnie: pierwszy napotkany bez góry i lewego sąsiada
    for k in kafelki:
        if sasiedzi[k.id]["gora"] is None and sasiedzi[k.id]["lewo"] is None:
            print(f"⚠️ Narożnik znaleziony heurystycznie: {k.id}")
            return k
    raise RuntimeError("Nie udało się znaleźć górnego lewego rogu – sprawdź spójność krawędzi.")

def zbuduj_siatke(kafelki, sasiedzi):
    """Buduje dwuwymiarową listę (wysokość x szerokość) z ID kafelków."""
    komunikat("Krok 4/4 – Składanie siatki")
    slownik_kafelkow = {k.id: k for k in kafelki}
    start = znajdz_rog_gorny_lewy(kafelki, sasiedzi)
    
    # Inicjalizacja pustej siatki
    siatka = [[None for _ in range(GRID_W)] for _ in range(GRID_H)]
    siatka[0][0] = start.id
    
    # Wypełnij pierwszy wiersz (idziemy w prawo)
    for x in range(1, GRID_W):
        lewy_id = siatka[0][x-1]
        prawy_id = sasiedzi[lewy_id]["prawo"]
        if prawy_id is None:
            print(f"❌ Przerwanie: kafelek {lewy_id} nie ma prawego sąsiada (kolumna {x})")
            sys.exit(1)
        siatka[0][x] = prawy_id
    
    # Wypełnij pozostałe wiersze (idziemy w dół)
    for y in range(1, GRID_H):
        for x in range(GRID_W):
            nad_id = siatka[y-1][x]
            dolny_id = sasiedzi[nad_id]["dol"]
            if dolny_id is None:
                print(f"❌ Przerwanie: kafelek {nad_id} nie ma dolnego sąsiada (wiersz {y}, kolumna {x})")
                sys.exit(1)
            siatka[y][x] = dolny_id
    
    print("✅ Siatka zbudowana pomyślnie.")
    return siatka, slownik_kafelkow

def sklej_obraz(siatka, slownik_kafelkow):
    """Skleja wszystkie kafelki w jeden duży obraz."""
    pierwszy_kafelek = next(iter(slownik_kafelkow.values()))
    szer_k, wys_k = pierwszy_kafelek.obraz.size
    
    pelny_obraz = Image.new("RGB", (GRID_W * szer_k, GRID_H * wys_k))
    
    if TQDM_AVAILABLE:
        iterator = tqdm(range(GRID_H), desc="Sklejanie", unit="wiersz")
    else:
        iterator = range(GRID_H)
    
    for y in iterator:
        for x in range(GRID_W):
            id_k = siatka[y][x]
            kafelek = slownik_kafelkow[id_k]
            pelny_obraz.paste(kafelek.obraz, (x * szer_k, y * wys_k))
    
    return pelny_obraz

def odczytaj_liczbe(obraz):
    """Jeśli OCR jest dostępne, próbuje wyciągnąć liczbę ze środka obrazka."""
    if not USE_OCR:
        print("\n📌 OCR nie jest dostępne (zainstaluj pytesseract i Tesseract-OCR).")
        return None
    
    print("\n🔍 Próba odczytania liczby z obrazu (OCR)...")
    # Obetnij marginesy (opcjonalnie)
    szer, wys = obraz.size
    wycinek = obraz.crop((szer//4, wys//4, 3*szer//4, 3*wys//4))
    # Konwersja do odcieni szarości
    szary = wycinek.convert("L")
    # Użyj konfiguracji do wykrywania cyfr
    tekst = pytesseract.image_to_string(szary, config="--psm 6 digits -c tessedit_char_whitelist=0123456789")
    czysta_liczba = tekst.strip()
    if czysta_liczba:
        print(f"✅ Znaleziona liczba: {czysta_liczba}")
        return czysta_liczba
    else:
        print("❌ Nie udało się odczytać żadnej liczby.")
        return None

# ------------------------ GŁÓWNA FUNKCJA ------------------------
def main():
    print("\n🧩 Witaj w składance kafelków (Find the Code)!")
    print("Skrypt pobierze 1200 kafelków, złoży je w obraz i (opcjonalnie) odczyta kod.\n")
    
    try:
        pobierz_kafelki()
        kafelki = wczytaj_wszystkie_kafelki()
        sasiedzi = dopasuj_krawedzie(kafelki)
        siatka, slownik = zbuduj_siatke(kafelki, sasiedzi)
        pelny_obraz = sklej_obraz(siatka, slownik)
        pelny_obraz.save(OUTPUT_IMAGE)
        print(f"\n🎉 Sukces! Złożony obraz zapisano jako: {OUTPUT_IMAGE}")
        
        # Opcjonalny odczyt liczby
        liczba = odczytaj_liczbe(pelny_obraz)
        if liczba:
            print(f"\n💡 Wynik: {liczba}")
        else:
            print("\n💡 Obraz jest gotowy – możesz go obejrzeć ręcznie.")
    
    except KeyboardInterrupt:
        print("\n⚠️ Przerwano przez użytkownika.")
    except Exception as e:
        print(f"\n❌ Wystąpił błąd: {e}")
        print("Sprawdź połączenie z internetem i folder 'tiles'.")

if __name__ == "__main__":
    main()
