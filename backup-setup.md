# Backup setup: Google Drive

A step-by-step checklist for turning on nightly encrypted backups to Google Drive. It takes
about 15 minutes, split between the Mac (which holds the private key) and the laptop (which
makes the backups). For how backups work, recovery and troubleshooting, see
[docs/backups.md](docs/backups.md).

## 1. On the Mac: make the encryption key

```bash
brew install age rclone
age-keygen -o filaments-backup-key.txt
```

The output line `Public key: age1…` is your **public key**. Copy it somewhere for step 3.

Open `filaments-backup-key.txt` and save its **whole contents** in your password manager as a
secure note named "Filaments backup key". Then delete the file:

```bash
rm filaments-backup-key.txt
```

The private key is the only way to read your backups. If you lose it, every backup is
unreadable, so check that the note saved before going on.

## 2. On the laptop: connect rclone to Google Drive

Steps 2–5 run **on the Ubuntu laptop**, not the Mac (the Mac has no `apt`). This step is two
jobs: get a terminal on the laptop, then answer rclone's questions.

### 2a. Get a terminal on the laptop

**Easiest:** sit at the laptop, open the lid, log in, and type the commands there. No setup
needed.

**Or, from the Mac over SSH:**

1. On the laptop, run these and note what they print:

   ```bash
   whoami          # your username, e.g. ross
   hostname -I     # its address, e.g. 192.168.1.42 (the first number)
   ```

2. On the Mac, in Terminal (use your username and address):

   ```bash
   ssh ross@192.168.1.42
   ```

   Answer `yes` the first time, then type the laptop's password. The prompt now shows the
   laptop's name instead of `Rosss-MacBook-Pro`, so everything you type runs on the laptop.

Then go into the project folder. If you're not sure where it is, this finds it:

```bash
find ~ -name compose.yaml -path '*filaments*' 2>/dev/null   # then cd into that folder
```

### 2b. Connect rclone to Google Drive (on the laptop)

```bash
sudo apt install -y age rclone
rclone config
```

rclone asks one question at a time. Type the answer and press Enter:

1. `No remotes found, make a new one?` or `e/n/d/r/c/s/q>`: type **`n`**
2. `name>`: type **`gdrive`**
3. `Storage>` (after a long list): type **`drive`**
4. `client_id>`: press **Enter** (leave blank)
5. `client_secret>`: press **Enter**
6. `scope>` (a short numbered list): type **`drive.file`** (rclone can see only files it
   created, not the rest of your Drive)
7. `service_account_file>`: press **Enter**
8. `Edit advanced config?`: type **`n`**
9. `Use web browser to automatically authenticate rclone with remote?`: type **`n`** (the
   laptop has no browser)
10. rclone prints a line starting with `rclone authorize "drive" "eyJ...`. **Copy that whole
    line.** On the **Mac**, open a new Terminal window, paste it and press Enter. A browser
    opens: sign in to Google and click Allow. The Mac terminal then prints a long token. Copy
    it.
11. Back on the laptop, at the `config_token>` prompt, paste the token and press Enter.
12. `Configure this as a Shared Drive (Team Drive)?`: type **`n`**
13. `Keep this "gdrive" remote?`: type **`y`**
14. Back at the menu: type **`q`** to quit.

rclone's wording varies a little between versions; the answers are the same.

### 2c. Check it worked

```bash
rclone mkdir gdrive:filaments-backups
rclone lsd gdrive:          # a line ending in filaments-backups means step 2 is done
```

## 3. On the laptop: add settings to `.env`

Add these lines to the repo's `.env`:

```bash
BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
BACKUP_AGE_RECIPIENT=age1…          # the public key from step 1
BACKUP_KEEP_DAYS=35
BACKUP_LOCAL_KEEP_DAYS=7
BACKUP_HEALTHCHECK_URL=             # optional, see the end of this guide
```

## 4. On the laptop: run one backup by hand

```bash
ops/backup.sh && tail -n 1 logs/backup.log   # … backup: ok filaments-…dump.age NNNN bytes
rclone lsl gdrive:filaments-backups           # same file, same size
```

The file also shows up in Google Drive's web view, in the `filaments-backups` folder. It's
encrypted, so Google can't read it.

## 5. On the laptop: schedule it nightly

Edit [ops/filaments.cron](ops/filaments.cron) and replace `REPO` with the repo's absolute
path (`pwd` shows it). Then install it:

```bash
(crontab -l 2>/dev/null; cat ops/filaments.cron) | crontab -
crontab -l    # shows the 03:00 line with ops/backup.sh --purge
```

## 6. The next day, on the Mac: prove you can restore

```bash
rclone config        # same steps as step 2, same name "gdrive" (here you can let the browser open)
# in the Mac checkout's .env: BACKUP_RCLONE_REMOTE=gdrive:filaments-backups
KEY=$(mktemp)
pbpaste > "$KEY"     # after copying the secure note's contents
ops/restore.sh -i "$KEY"
rm "$KEY"
```

You should see something like
`Restored filaments-2026…: 9 filaments (0 soft-deleted), 31 tags`. The numbers should match
what's in your store. Once they do, backups are proven, task 5.5 of step 10 is done, and PRD
risk #3 is closed.

## Optional: get an email if a night fails

The laptop can't email you, so a failing backup stays silent unless you check
`logs/backup.log`. A free check at healthchecks.io (period 1 day, grace 2 hours) fixes that.
Put its ping URL in `BACKUP_HEALTHCHECK_URL`, and it emails you when a backup fails _or_ never
runs, for example when the laptop is off.

## Why it's set up this way

- **`drive.file` scope:** the laptop is reachable from the internet through the tunnel. With
  the full `drive` scope, anyone who got into the laptop would get your whole Google Drive
  through rclone's saved token. With `drive.file`, they'd only reach the encrypted backups.
- **Split key pair:** the laptop holds only the _public_ key, so it can make backups but never
  read them. Even with the laptop and your Drive both compromised, the notes stay sealed
  without the private key in your password manager.
