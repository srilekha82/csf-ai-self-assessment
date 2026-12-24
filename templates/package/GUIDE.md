# The self-assessment, version {version}

It asks about your organisation, makes one questionnaire in Excel (NIST CSF 2.0, NIST AI RMF 1.0 and External AI),
scores your answers and writes the reports. Everything runs on this computer: your answers never leave it.

## You need
- Python 3.10 or later: [python.org/downloads](https://www.python.org/downloads/).
- The internet once, at the first start, to get three Python libraries. After that it works offline.

## Start
Open this folder. On Windows double-click `start.bat`, on a Mac `start.command`; on Linux run `./start.sh`. If the
computer warns about an unknown program, that is because these files are not signed.

Answer the questions by number. The questionnaire is saved in `runs/<your organisation>_<date>/`.

## Then
In a terminal in this folder (on Windows write `start.bat` in place of `./start.sh`):

| When | Do |
|---|---|
| The questionnaire is made | Send it to the people who know the answers, then save the filled workbook over the one in the run folder |
| It is filled | `./start.sh next runs/<folder> --answered` checks the answers. `follow_up.md` lists what is missing; when nothing stops it, it writes two draft profiles |
| You have read the drafts and `score_note.md` | `./start.sh accept runs/<folder>` writes the reports: open `report/hub_...html` |
| You are not sure where you are | `./start.sh status runs/<folder>` |
| You want to know if there is a newer version | `./start.sh check-update` |

To try it first, give `sample/sample_soa.xlsx` when it asks for a Statement of Applicability (SoA).

## The local model (optional)
A small language model can run on this computer and read your ISO 27001 SoA in any layout, and what people typed in the
questionnaire. Scripts, not the model, set every level, and you confirm the result. Without it only SoAs with usual
column names are read, and only document IDs count as proof.

`./start.sh model` downloads it once, if this version comes with one. For a computer without internet, copy the
`local_model` folder here from one that has it. It needs several GB of free memory while it reads.
