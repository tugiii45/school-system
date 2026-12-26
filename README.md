# School System

A school management system for Kenyan schools, built with **Django** and **React**. Administrators, teachers, bursars and parents each get their own pages. Children do their homework through a parent's account, with a PIN.

> **Status:** in development. It is not ready for real learners or real money yet. See [Before launch](#before-launch).

![The administrator's dashboard](docs/dashboard.png)

**In this file:** [What it does](#what-it-does) | [Run it](#run-it-on-your-computer) | [Accounts and logins](#accounts-and-logins) | [Settings](#settings) | [Commands](#useful-commands) | [Problems](#common-problems) | [Where things are](#where-things-are) | [Privacy](#privacy-and-safety) | [Before launch](#before-launch)

## What it does

| Who | What they can do |
|---|---|
| **Administrator** | Add learners, parents, staff, classes, streams, subjects and terms. Assign teachers. Set exams, mark levels and fees. Post notices. |
| **Class teacher** | Mark the register, even without internet. Set and mark homework in every subject for their class. Enter marks and write report card comments. |
| **Subject teacher** | Set and mark homework, and enter marks, for their own subjects. |
| **Bursar** | Set fee structures, record payments, match M-Pesa payments, and follow up arrears. |
| **Parent** | Follow attendance, homework, results and fees. Pay with M-Pesa. Give consent for each child. |
| **Child** | Read homework, type an answer or scan written pages into a PDF, keep a streak, and ask the AI helper for hints. |

One person can be both a class teacher and a subject teacher with the same login.

**Main features**

- **Homework** with typed questions, PDFs or both. The page scanner turns photos into one PDF.
- **Streaks** for handing in on time, with badges and 2 freezes each term. A teacher can excuse a child who was sick.
- **Timetable** for every class and teacher, with a warning when a teacher is in two classes at once, and PDFs to print.
- **Offline attendance.** The register is kept on the device and sent when the internet is back.
- **Report cards** as PDFs, with marks, levels, attendance, homework, comments and progress since the last term. The school sets the 4 mark levels.
- **Quick setup.** Add a child and parent in one form, or import a whole school from Excel.
- **Safe logins** with one-time first passwords, a limit on wrong tries, and 2-step verification.
- **Fees** with official receipts, detailed statements and M-Pesa (Safaricom's test sandbox for now).
- **SMS to parents** about absences, payments and fee balances, and a code for a forgotten password. It starts in practice mode, where nothing real is sent.
- **AI homework helper** that is told to give hints, not answers. The parent must allow it, and the school sees worrying messages.

<img src="docs/homework-helper.png" alt="A child asking the homework helper for a hint" width="300">

*The homework helper, with an example reply.*

## Built with

- **Backend:** Python, Django, Django REST Framework, Simple JWT, ReportLab (PDFs), openpyxl (Excel), PyOTP (2-step codes), SQLite
- **Frontend:** React, TypeScript, Vite

## Run it on your computer

You need **Python 3.12 or newer**, **Node.js 22.12 or newer** and **Git**. The commands are for Windows PowerShell.

### 1. Backend

From the main `school-system` folder:

```powershell
cd backend
python -m venv myenv
myenv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```

A new superuser starts with the Parent role. Make it an administrator, using your own username:

```powershell
python manage.py shell -c "from accounts.models import User; User.objects.filter(username='YOUR_USERNAME').update(role='admin')"
```

Optional: fill the app with a made-up school, to try every role or show it to someone. It adds about 440 learners in 22 classes, with parents, teachers, attendance, homework, results and fees. The command prints the usernames and a password. Copy the password, because it is shown only once.

```powershell
python manage.py demo_school
```

It copies your database first. `python manage.py demo_school --undo` goes back to that copy, and loses anything saved since. For only 6 learners, use `demo_data` instead.

Start Django:

```powershell
python manage.py runserver
```

### 2. Frontend

In a second terminal, from the main folder:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** and log in. Use this exact address, because Django refuses others.

### 3. Add learners and parents

Parents don't register themselves, because the school must confirm who they are. The administrator adds them on the **Learners** page:

- **Add learner** adds one child and their parent together.
- **Import from Excel** adds a whole school from one file. Download the empty file there, fill it in and upload it. The app lists any mistakes by row, and adds nothing until the file is correct.

A new parent's username is their phone number. The first password is shown only once. At the first login the parent chooses their own password, then gives consent on **My Children**.

The filled-in Excel file and the list of parent logins hold private details. Keep them out of this folder, and delete them when you are done.

### 4. Try the child's view

1. Log in as a parent and give consent on **My Children**.
2. On **Assignments**, choose a 4-number PIN for the child.
3. Click **Open (name)'s view** and type the PIN.

### After getting new code

Whenever you pull changes, run these before starting the app:

```powershell
cd backend
myenv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
cd ..\frontend
npm install
```

### The timetable

As the administrator, open **Timetable**:

1. On **Lesson times**, click **Use a usual day**, then change it to fit your school.
2. On **Classes**, open each class and choose a subject for each lesson.

You don't choose the teacher there. It is the subject teacher from the **Classes** page in the menu, or else the class teacher, so changing a teacher updates every timetable. A box turns red when the teacher is with another class at that time.

### The school's logo and details

In **School Settings**, add the school's name, address, motto and logo. Receipts, fee statements and report cards all use them. The logo also shows in the menu, on the login page and on the browser tab. Under **How to pay fees**, write the bank details that statements should show.

## Accounts and logins

| What happened | What to do |
|---|---|
| **New parent or staff member** | The administrator makes the account. The first password works only until they choose their own at the first login. |
| **Wants a new password** | Menu > **Change password**. Their other devices are logged out. |
| **Forgot the password** | Click **Forgot your password?** on the login page to get a code by SMS. Or the administrator sets a new one in **Staff & Parents > Edit**. |
| **Too many wrong passwords** | Wait 15 minutes, or get a new password from the administrator. |
| **Wants 2-step verification** | Menu > **2-step verification**, then scan the QR code with Google Authenticator. Save the recovery codes. |
| **Lost the phone** | Log in with a recovery code. Without one, the administrator clicks **Turn off 2-step** in **Staff & Parents**. |

Always check who is asking before you reset a password or turn off 2-step verification, for example by calling the phone number already in the system.

Administrators and bursars get a password code by SMS only if they use 2-step verification. A stolen SIM card alone must not open the whole school.

An email is optional. The app doesn't send emails. Google Authenticator only shows it as the account name.

**If you are the only administrator** and you are locked out, run one of these in `backend`:

```powershell
python manage.py changepassword YOUR_USERNAME
python manage.py shell -c "from accounts.models import TwoStep; TwoStep.objects.filter(user__username='YOUR_USERNAME').delete()"
```

The first sets a new password. The second turns off your 2-step verification.

## Settings

The app runs without any settings. M-Pesa, real SMS and the real AI helper need a file called `backend/.env`:

```ini
# M-Pesa: "sandbox" uses test money
MPESA_ENV=sandbox
MPESA_CONSUMER_KEY=
MPESA_CONSUMER_SECRET=
MPESA_SHORTCODE=174379
MPESA_PASSKEY=

# Only for a site on the internet
MPESA_CALLBACK_BASE=
MPESA_CALLBACK_SECRET=

# AI helper: practice, ollama or claude
HELPER_AI=practice
OLLAMA_MODEL=qwen3.5:4b
ANTHROPIC_API_KEY=

# SMS: practice, africastalking or mobilesasa
SMS_SERVICE=practice
AT_USERNAME=sandbox
AT_API_KEY=
MOBILESASA_TOKEN=
SMS_TEST_NUMBER=
```

**Never commit `.env` or share its keys.** Git already ignores it. Restart Django after changing it.

### M-Pesa

Get the test keys from an app on [developer.safaricom.co.ke](https://developer.safaricom.co.ke), then run `python manage.py check_mpesa`.

### AI helper

| `HELPER_AI` | What it is | Cost |
|---|---|---|
| `practice` | Ready-made replies. Nothing to install | Free |
| `ollama` | A small AI model on your own computer, for testing | Free |
| `claude` | Anthropic's Claude, over the internet | Paid |

For Ollama, install it from [ollama.com](https://ollama.com/download), then:

```powershell
ollama pull qwen3.5:4b
python manage.py check_helper
```

### SMS

| `backend/.env` | What happens |
|---|---|
| `SMS_SERVICE=practice` | Messages are only saved on the **SMS** page. Password codes appear in the Django window |
| `SMS_SERVICE=africastalking` and `AT_USERNAME=sandbox` | Free. Messages show on the pretend phone (the simulator) on their website. Open it with the number in `SMS_TEST_NUMBER` |
| `SMS_SERVICE=mobilesasa` and `SMS_TEST_NUMBER=07...` | Real SMS, but all go to that one phone, and at most 5 a day |
| `SMS_SERVICE=mobilesasa`, no `SMS_TEST_NUMBER`, and `SMS_LIVE=yes` | Real SMS to real parents. Only for launch |

For live sending with Africa's Talking, use your own app's username and key, and the same `SMS_TEST_NUMBER` and `SMS_LIVE` rules as Mobile Sasa.

Get the key from [Africa's Talking](https://account.africastalking.com) or the token from [Mobile Sasa](https://account.mobilesasa.com), then run `python manage.py check_sms`. When your own sender name is approved, add it as `AT_SENDER` or `MOBILESASA_SENDER`.

The administrator switches each kind of message on or off on the **SMS** page. The bursar sends fee reminders from **Arrears**.

## Useful commands

Run these in `backend`, with `myenv` activated:

| Command | What it does |
|---|---|
| `python manage.py test --parallel 2` | Runs the automatic tests |
| `python manage.py demo_school` | Adds a whole made-up school. Add `--undo` to remove it |
| `python manage.py demo_timetable` | Fills the timetable of a demo school that has none |
| `python manage.py demo_data` | Adds only 6 made-up learners |
| `python manage.py check_mpesa` | Checks the M-Pesa keys and any waiting payments |
| `python manage.py pretend_paybill DEMO001 500` | Pretends a parent paid KES 500 |
| `python manage.py check_sms` | Sends one test SMS to `SMS_TEST_NUMBER` |
| `python manage.py check_helper` | Asks the AI helper one test question |

Run these in `frontend`:

| Command | What it does |
|---|---|
| `npm run dev` | Everyday work, on port 5173 |
| `npm run lint` | Looks for mistakes in the code |
| `npm run build` | Checks the types and builds the app |
| `npm run preview` | Shows the built app on port 4173. Use it to test opening the app offline |

## Common problems

| Problem | Fix |
|---|---|
| `ModuleNotFoundError` when Django starts | Activate `myenv`, then run `pip install -r requirements.txt`. |
| `no such column` or `no such table` | Run `python manage.py migrate`. |
| "Can't reach the server" on the login page | Start Django. Then check that the address is exactly `http://localhost:5173`. |
| Port 5173 is in use | Close the other terminal that runs `npm run dev`. |
| 2-step codes are always refused | Set the clock to automatic, on the phone and on the computer that runs Django. |
| An SMS was not sent | Open the **SMS** page. The reason is in red under the message. |
| The AI helper can't answer | Run `python manage.py check_helper`. It says what is wrong. |
| Ollama runs out of memory | Close other programs, check that the Windows page file is on, or use the smaller `qwen3.5:2b`. |

## Where things are

```
school-system/
├── backend/
│   ├── config/        settings and main addresses
│   ├── accounts/      users, roles, logins and 2-step verification
│   ├── school/        learners, classes, subjects, terms, notices, Excel import,
│   │                  and the look of the PDFs (pdf.py)
│   ├── students/      the child's PIN and login
│   ├── attendance/    registers
│   ├── assignments/   homework, handing in and marking
│   ├── streaks/       streak rules, badges, excuses
│   ├── results/       exams, marks and report cards
│   ├── timetable/     lesson times and the week of each class
│   ├── fees/          fees, payments and M-Pesa
│   ├── sms/           SMS to parents (messages.py has the words)
│   └── helper/        AI homework helper
└── frontend/
    ├── public/sw.js   opens the app without internet
    └── src/
        ├── pages/     pages for staff and parents
        ├── student/   the child's view and page scanner
        ├── api.ts     every request to Django
        ├── offline.ts registers waiting to be sent
        └── menus.ts   the menu for each role
```

## Privacy and safety

- Django checks the user's role on every request. Hiding a menu item is never the only protection.
- Parents see only their own children, and teachers see only the classes and subjects they teach.
- A password from the office works only until the first login. Changing a password logs out all other devices.
- Five wrong passwords pause an account for 15 minutes, on the app and on `/admin/`.
- A password code from an SMS works once, for 10 minutes. The page never shows whether an account exists.
- Demo accounts never get real SMS once sending is live.
- Anyone can turn on 2-step verification from the menu, with Google Authenticator or a similar app. Administrators and bursars should always use it.
- The child's login opens only the child's own pages. Five wrong PINs lock it for 15 minutes.
- Homework files have no public address. Django checks who is asking before it sends one.
- Before a question goes to the AI, the child's own name, phone numbers and emails are removed.
- Worrying messages to the AI helper go to the class teacher and administrator, not to the AI or the parents. The check can miss things, so it never replaces a caring adult.

## Before launch

- [x] Let users change their own passwords, and reset forgotten ones by SMS
- [x] Limit wrong passwords, and offer 2-step verification
- [ ] Keep logins in protected cookies instead of browser storage
- [ ] Use a new `SECRET_KEY` from `.env`, turn off `DEBUG`, and set the real site address
- [ ] Move from SQLite to PostgreSQL
- [ ] Make daily backups, and test restoring one
- [ ] Host it with HTTPS (offline attendance on phones needs it)
- [ ] Get Safaricom's approval for the school's own Paybill
- [ ] Get a sender name for SMS, ask the SMS company for full access, then set `SMS_LIVE=yes`
- [ ] Choose the AI service for real use, or switch the helper off
- [ ] Have the school check the consent wording and data protection rules, including SMS
- [ ] Test on real phones and weak internet
- [ ] Remove `db.sqlite3` from the old Git history

**Later:** long lists in pages, expenses, KEMIS export, and a record of who changed what.
