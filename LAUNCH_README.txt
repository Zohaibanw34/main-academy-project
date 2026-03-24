========================================
  Mirror Science Academy - One-Click Run
========================================

TO START THE ACADEMY (offline, single click):
---------------------------------------------
1. Double-click:  "Start Mirror Science Academy.bat"

   - The server will start and your browser will open automatically
     at http://127.0.0.1:8000/
   - Keep the black command window OPEN while using the academy.
   - When done, close that window to stop the server.


TO PUT AN ICON ON DESKTOP OR TASKBAR:
--------------------------------------
1. Right-click  "Start Mirror Science Academy.bat"
2. Click  "Create shortcut"
3. Move the shortcut to your Desktop, or:
   - Right-click the shortcut -> "Pin to taskbar"  for one-click from taskbar.

Optional: Change the shortcut icon
   - Right-click the shortcut -> Properties -> Change Icon
   - Pick any icon (e.g. from shell32.dll or your own .ico).


REQUIREMENTS:
--------------------------------------
- Python must be installed and available as "python" in the command path.
- If you use a virtual environment, place it in a folder named "venv"
  inside this project; the batch file will use it automatically.


OFFLINE USE:
--------------------------------------
- The app runs entirely on this computer (127.0.0.1). No internet needed
  after Python and dependencies are installed.
- Data is stored in  db.sqlite3  in this folder. Keep this folder (and
  backups of db.sqlite3) safe.
