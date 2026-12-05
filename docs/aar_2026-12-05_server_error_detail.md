# After action record: naming server errors

Date: 2026-12-05

## What the owner reported

After the saves reset, a new dynasty (Florida A&M, starting in 1989) opened on its hub, and starting the season came back with a bare "Error 500".

## What was found

The same steps ran clean here: a Florida A&M dynasty from 1989, started from the hub form, with the default styles and books, with chosen styles and ready made or saved playbooks, and with each starting level. So the failure depends on something on the server, and the server's logs could not be reached from here. An unexpected error inside an API call came back as plain text, which the page could only show as "Error 500".

## What changed

The API app now has a handler for unexpected errors. It logs the full traceback as before, answers with a detail that names the error ("Something went wrong on the server (KeyError: ...)"), so the page that made the call shows it in its message, and keeps the last ten errors with the call, the error and the last four places in the code it passed through. `/api/health` lists them under `recent_errors`, so they can be read in a browser.

## Checks

`tests/test_server_error_detail.py` raises an error in a test route and checks the named detail, the `recent_errors` entry and where it happened. The root redirect and frozen NiceGUI tests pass. The full suite was not run.

## Next

Start the season again on the server, then read the message on the hub and the `recent_errors` in `/api/health`; that names the fault to fix.
