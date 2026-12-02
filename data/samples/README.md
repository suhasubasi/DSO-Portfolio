# data/samples — test & sample workspace files (gitignored)

`data/samples/` is reserved for local test media and decks you choose to place here. Media binaries remain gitignored so large recordings or confidential decks never enter version control.

For automated testing:
- `pipeline/tests/conftest.py` generates tiny synthetic PDF, PPTX, image, and WAV fixtures on demand inside temporary directories.
- `backend/tests/conftest.py` seeds contract-validated SQLite test databases in isolated temporary directories.
