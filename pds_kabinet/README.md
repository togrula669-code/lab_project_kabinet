# PDS Kabinet · Student Management System (website)

Web version of `lab_project_pds.py`. Every menu option of the console program is a page.

| Console menu | Website page |
|---|---|
| Login as Teacher / Student, 3 attempts, 30 s ban | `/` login page with role switch and live ban countdown |
| Student → Digital journal (choose subject, q/b, i/e, marks, FAILED over 7 absences) | Student › Digital journal |
| Student → Class schedule | Student › Class schedule (today is highlighted) |
| Student → Exam results | Student › Exam results |
| Student → Final results (journal points + exam, FAILED at 50 or below) | Student › Final results |
| Teacher → Digital journal (presence y/n, mark 0–10) | Teacher › Digital journal |
| Teacher → Exam results (0–80) | Teacher › Exam results |
| Teacher → Registrate Student (gmail only, password rules, SHA-256) | Teacher › Register student |
| Teacher → Remove Student (y/n confirm) | Teacher › Remove student |
| Forgot password (6-digit code by email) | Login › Forgot password? (students) |
| Exit | Exit button in the sidebar |

Teacher digital journal rule: each student can get one presence/absence and one mark every 24 hours (per subject).

Extra: student and teacher dashboards with summary numbers.

## Run on your computer

1. Unzip the file first (do not run it from inside the zip).
2. Open a terminal in the unzipped `pds_kabinet` folder:

```
pip install -r requirements.txt
python app.py
```

3. Open http://127.0.0.1:5000 and log in with any account from `data.py`,
   for example teacher `es.fidan@gmail.com` / `FidanEs!47#Qx` or student `nuray482@gmail.com` / `NurayCah!82#Lm`.

The data is in `data/student_data.json` and `data/teacher_data.json` inside this folder.

## Deploy on Render (free)

1. Create a new repository on GitHub and upload everything inside this folder
   (`app.py`, `requirements.txt`, `render.yaml`, `data/`, `static/`, `templates/`).
2. On https://dashboard.render.com click **New > Blueprint**, connect GitHub and pick the repository.
   Render reads `render.yaml` and fills in everything. Click **Deploy**.
   (Or **New > Web Service**: Build command `pip install -r requirements.txt`,
   Start command `gunicorn app:app --workers 1 --bind 0.0.0.0:$PORT`, plan Free.)
3. After a few minutes the site is live at `https://pds-kabinet.onrender.com` (or similar).

### Email for "Forgot password"

Never put the email password in the code (the GitHub repository is public).
In Render open your service, go to **Environment**, and add:

| Key | Value |
|---|---|
| `SMTP_USER` | the Gmail address that sends the codes |
| `SMTP_PASSWORD` | the Gmail app password (16 letters) |
| `BREVO_API_KEY` | only if you use Brevo (see below) |

Render's free plan blocks email ports, so Gmail SMTP only works on a paid instance or on your own computer.
On the free plan, create a free account at brevo.com, verify your sender address there,
create an API key (SMTP & API › API Keys) and add it as `BREVO_API_KEY`. The app then sends the code through Brevo.

Notes for the free plan:
- The disk is temporary. Changes made on the site (marks, exams, new or removed students, bans)
  are lost when Render restarts or redeploys the app; it goes back to the JSON files in GitHub.
  To keep changes you would need a database or a paid persistent disk.
- The app sleeps after 15 minutes without visitors; the first visit after that takes about a minute.

## Change from the console version

`final_results` had `if l:=len(marks_ln)>=4`, which sets `l` to `True` (1), so the
"average" was really the sum of the marks. The website divides by the real number of marks.
