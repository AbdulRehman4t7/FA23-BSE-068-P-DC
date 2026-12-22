# Lumen Quiz Studio

Offline LAN quiz application for CSC-334. The teacher runs a TCP server and candidates use a desktop client. The application needs no internet connection once Python and its dependency are installed.

## Included

- Teacher dashboard with Excel bank loading, row validation, candidate status, answered counts and result export to Excel or CSV.
- Candidate registration, shuffled questions and options, navigation, countdown and automatic submission at timeout.
- UTF-8 JSON messages with a 10-byte zero-padded length header, concurrent connection workers and synchronized shared records.
- Server-side marking and a server-side time limit. Results are kept in memory during the teacher application session. Export them before closing the dashboard.
- Sample question bank, example CSV results, a four-page architecture report and automated tests.

## Scope and limitations

The specification also requires kiosk lockdown, focus-loss penalties and keyboard/clipboard interception. These are **not implemented**. Duplicate-roll rejection and second-attempt enforcement are also **not implemented**. The application does not collect or report violations. This submission therefore does not satisfy the six mandatory anti-cheating subsystems as a complete set. The timer and randomization are present as ordinary quiz features.

The application uses normal desktop windows. Close either window with its title-bar close button. No operating-system settings are changed. An invigilator remains necessary for supervised examinations. Network interruptions mark unfinished candidates as disconnected. Restarting the teacher application loses in-memory records that have not been exported.

## Setup

Use Python 3.10 or newer with Tkinter. On Windows, select the Tcl/Tk component when installing Python. Run commands from the project folder.

    python -m pip install --no-index --find-links wheels -r requirements.txt
    python server.py

The included wheels contain the Python dependencies. Installation and use can be completed offline. To refresh the wheels, run the following on a connected preparation machine.

    python -m pip download -r requirements.txt -d wheels

After transferring the updated folder, use the offline installation command above.

The download command is for the connected preparation machine only. Tkinter comes with the standard Windows Python installer.

## Run a LAN demonstration

1. Start the teacher dashboard. The included bank loads automatically. Use **Load Excel bank** to choose another workbook.
2. Set the duration and port. Leave the bind address at `0.0.0.0` for LAN use. Select **Start server**.
3. On each candidate computer, run `python client.py`. Enter the teacher's local IPv4 address and matching port. For a same-computer demonstration use `127.0.0.1`.
4. Enter a name and roll number, then join. Candidates can revisit questions before submitting. The teacher dashboard updates as answers arrive.
5. Export results before closing the teacher application. The server marks unanswered questions as incorrect. A completed result screen returns to registration after 15 seconds or when **Next candidate** is selected.

All machines must be on the same local network and able to reach the teacher's chosen port. If the address shown is unsuitable, use the teacher computer's LAN IPv4 address. Consult the lab administrator if the connection is blocked.

## Excel format

Use the first worksheet with these headers in row 1. Every nonempty question row needs all six fields.

| Question | OptionA | OptionB | OptionC | OptionD | Answer |
| --- | --- | --- | --- | --- | --- |
| Which protocol is connection-oriented? | UDP | TCP | IP | ICMP | B |

Answer must be A, B, C or D. Options must be distinct. Empty rows are ignored. Invalid rows are reported with their row numbers. Formula cells need saved values because the loader reads cached workbook values.

## Tests and files

Run `python -m unittest discover -s tests -v`. The integration tests open local loopback sockets and simulate 36 concurrent candidates. They also check timeout handling, framing, bank validation, grading and exports.

| File | Purpose |
| --- | --- |
| server.py | Teacher dashboard |
| client.py | Candidate interface and network worker |
| protocol.py | Framed JSON transport |
| quiz_core.py | Bank loading, marking, server and exports |
| ui_theme.py | Shared desktop styling |
| question_bank.xlsx | Editable sample bank |
| sample_results.csv | Illustrative exported results |
| architecture_report.pdf | Four-page report |
| tests/test_quiz.py | Automated tests |

The submission archive uses `RollNo_CSC334_Final.zip` because no roll number was provided. Rename it to your actual roll number before submission. Be prepared to explain the architecture and modify the code during the live defense.
