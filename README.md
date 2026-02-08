# Hydra GUI

Interfaccia grafica per **THC-Hydra** ottimizzata per Kali Linux, pensata per corsi di ethical hacking e test di penetrazione autorizzati.

## Requisiti

- **OS**: Kali Linux (consigliato) o altro Debian-based; funziona anche su macOS con Hydra installato (es. `brew install hydra`)
- **Python**: 3.9 o superiore
- **tkinter**: incluso in Python o tramite `python3-tk` (Linux) / `python-tk@3.x` (Homebrew su Mac)
- **Hydra**: preinstallato su Kali; su altri sistemi: `apt install hydra` o `brew install hydra`

### macOS – crash all’avvio (Python Apple)

Se su Mac l’app va in crash subito (SIGABRT / “Abort trap”) è quasi sempre perché stai usando il **Python dei Command Line Tools di Apple**, che include Tcl/Tk 8.5 incompatibile con macOS recenti.

**Soluzione:** usa un Python con Tk 8.6:

```bash
brew install python-tk
# Poi avvia con il Python di Homebrew, ad esempio:
/opt/homebrew/bin/python3 hydra_gui.py
```

Oppure installa Python da [python.org](https://www.python.org) (include Tk 8.6) e usa quel `python3` per lanciare `hydra_gui.py`.

## Installazione rapida (Kali)

```bash
git clone https://github.com/tuousername/hydra-gui.git
cd hydra-gui
chmod +x install.sh
./install.sh
```

Dopo l’installazione:
- **Menu**: Applications → Security → Hydra GUI
- **Terminale**: `hydra-gui`
- **Diretto**: `~/.local/share/hydra-gui/hydra_gui.py`

## Utilizzo base

1. Avvia l’applicazione (al primo avvio compare il disclaimer legale).
2. **Target**: inserisci Host/IP e porta (la porta si aggiorna in base al protocollo).
3. **Protocollo**: scegli il servizio (SSH, FTP, HTTP-POST-FORM, ecc.).
4. **Credenziali**: username singolo o da file, password singola o wordlist.
5. Clicca **AVVIA ATTACCO**. L’output appare in tempo reale; puoi fermare con **STOP**.

## Esempi comuni

### Attacco SSH con wordlist

- Host: `192.168.1.1`, Porta: `22`, Protocollo: `ssh`
- Username singolo: `admin`
- Wordlist: `/usr/share/wordlists/rockyou.txt` (o “Wordlist comuni” → RockYou)
- Opzionale: spunta **-f** (stop al primo successo)

### HTTP-POST-FORM (login web)

- Host e porta del sito (es. `80` o `443` per HTTPS)
- Protocollo: `http-post-form` (o `https-post-form` per HTTPS)
- Parametri HTTP:  
  `/login.php:user=^USER^&pass=^PASS^:F=incorrect`  
  (adatta URL, nomi dei campi e stringa di errore al sito reale)

### Multi-target su subnet (CIDR)

- Spunta **Usa CIDR notation**
- Host: `192.168.1.0/24`
- Porta e protocollo come negli altri esempi

## File di esempio

Nella cartella `examples/` trovi:

- `config_ssh_local.json` – configurazione esempio per SSH in locale
- `config_http_post_form.json` – esempio per form di login web
- `usernames_common.txt` – lista username comuni
- `passwords_weak.txt` – wordlist ridotta per test

Puoi usare **File → Carica configurazione** per caricare un file `.json` di esempio e modificarlo.

## FAQ

- **Hydra non trovato**: installa con `sudo apt install hydra` (Kali/Debian) o `brew install hydra` (macOS).
- **Tkinter mancante**: `sudo apt install python3-tk` (Linux) o installa Python da python.org (macOS).
- **Wordlist non trovata**: su sistemi non-Kali i path come `/usr/share/wordlists/rockyou.txt` potrebbero non esistere; usa “Wordlist comuni” → Custom e scegli un file sul disco.

## Disclaimer legale

Questo strumento è destinato **esclusivamente** a:

- Test di penetration testing **autorizzati**
- Ambienti di laboratorio controllati
- Scopi educativi in contesti legali

L’uso non autorizzato è **illegale** e può comportare sanzioni penali e civili. L’utente si assume la piena responsabilità delle proprie azioni.

## Licenza

Uso educativo. Vedere il file `LICENSE`.
