# Human Assistant 1.0 - Windows build

Python 3.13 x64
Windows 11

python -m venv .buildvenv
.\.buildvenv\Scripts\python.exe -m pip install --only-binary=lxml -r requirements-build-lock.txt
.\.buildvenv\Scripts\python.exe -m PyInstaller --noconfirm --clean HumanAssistant.spec

Voice models must be obtained separately when not included.
Third-party redistribution rights must be verified before publishing binaries.
