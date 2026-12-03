import os


def protect_file(stream):

    if os.name == "posix":
        os.fchmod(stream.fileno(), 0o600)


def publish_file(temporary, destination):

    if os.name == "nt":
        os.rename(temporary, destination)
    else:
        os.link(temporary, destination)
