# CSC-334 Offline Quiz Studio

Desktop teacher and candidate applications for a local LAN examination. The interface follows the supplied ivory and forest-green design. No questions, candidate records or results are preloaded.

## Requirements and setup

Use Python 3.10 or newer with Tkinter. Select Tcl/Tk when installing Python on Windows. From the project folder, install the included dependencies without internet access.

    python -m pip install --no-index --find-links wheels -r requirements.txt

## Prepare a question bank

1. Run `python server.py`.
2. Select **Save blank template** and save the workbook.
3. Open the workbook in Excel or another spreadsheet editor. Add one question per row on the first worksheet. Keep the headers `Question`, `OptionA`, `OptionB`, `OptionC`, `OptionD`, `Answer`.
4. Enter four distinct options and the correct letter A, B, C or D in each row. Save the workbook.
5. Select **Load .xlsx** in the teacher dashboard. The bank is validated before it is accepted. Errors identify the affected rows. A previously loaded valid bank remains selected if a replacement fails.

Formula cells require saved values because the loader reads cached workbook values. Empty rows are ignored.

## Run the examination

1. In the teacher dashboard set the bind address, TCP port and duration. Use `0.0.0.0` for a LAN listener, or `127.0.0.1` for a single-computer session.
2. Select **Start server** after loading a valid bank. The footer shows the listening address. For a LAN, give candidates the teacher computer's actual local IPv4 address and the chosen port.
3. On each candidate computer, run `python client.py`. Enter the candidate's name, roll number, teacher address and port, then select **Connect & Start Quiz**.
4. Candidates can select answers, use Previous and Save & Next, or jump through the Question Navigator. Choices are sent to the server as they change. The server grades the submission or expires the session at its deadline.
5. The teacher can filter and search sessions, select a row to inspect its details, or add one minute to active sessions. The next deadline shows the earliest active deadline.
6. Export records using the Excel or CSV export buttons. Session summaries are stored locally in `data/results.sqlite3` and reappear when the teacher application opens. An interrupted active session is shown as disconnected after restart. Exports include current records, including incomplete sessions.

The applications work without internet once Python and dependencies are installed. Computers must be able to reach the teacher on the chosen LAN address and port. Ask the lab administrator for help if the network connection is unavailable.

## Scope

The supplied visual reference includes kiosk lockdown, keyboard and clipboard interception, focus-loss penalties, violation reporting and duplicate-attempt enforcement. These features are not implemented. The applications use ordinary desktop windows and do not change operating-system settings. Supervised examinations still require an invigilator.

## Files

| File | Purpose |
| --- | --- |
| server.py | Teacher dashboard and session inspector |
| client.py | Candidate registration, quiz navigator and result screen |
| ui_theme.py | Shared visual components |
| protocol.py | Length-prefixed UTF-8 JSON transport |
| quiz_core.py | Bank validation, server, grading and export |
| results_store.py | Local session summary storage |
| wheels/ | Offline Python dependencies |
| architecture_report.pdf | Architecture and operation report |
| tests/ | Automated tests with temporary test fixtures |

## Tests

Run `python -m unittest discover -s tests -v`. The tests use temporary data and local loopback connections to check framing, bank validation, grading, concurrent sessions, exports, timing and time extension. Test fixtures are never loaded by the application.

The archive name uses `RollNo` because no roll number was provided. Rename the archive to your actual roll number for submission.
