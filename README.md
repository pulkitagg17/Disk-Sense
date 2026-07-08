# DiskSense

DiskSense is a small Windows-friendly disk usage scanner. It scans a folder,
shows the biggest files and folders, and warns when it has to skip inaccessible
paths.

## Install

From the project folder:

```powershell
python -m pip install -e .
```

## Use

Scan the current folder:

```powershell
python -m disksense
```

Scan a specific folder:

```powershell
python -m disksense C:\Users\YourName\Downloads --mode folder
```

Scan a full drive:

```powershell
python -m disksense C: --mode drive
```

After installation, you can also run the console command:

```powershell
disksense C:\Users\YourName\Downloads --limit 10 --mode folder
```

Useful filters:

```powershell
disksense . --ignore cache --ignore temp --ext .log --limit 5
```

DiskSense defaults to the current directory so it will not scan your full system
drive unless you explicitly pass that drive or folder.
