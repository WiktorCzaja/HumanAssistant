from modules.care_entries_repository import (
    add_entry,
    get_entries,
    get_entry,
    update_entry
)


def add_note(profile_id, master_key, **fields):

    return add_entry(
        "note", profile_id, master_key, **fields
    )


def get_notes(
    profile_id, master_key, include_inactive=False
):

    return get_entries(
        "note", profile_id,
        master_key, include_inactive
    )


def get_note(profile_id, note_id, master_key):

    return get_entry(
        "note", profile_id, note_id, master_key
    )


def update_note(
    profile_id, note_id, master_key, **fields
):

    return update_entry(
        "note", profile_id,
        note_id, master_key, **fields
    )


def set_note_active(
    profile_id, note_id, master_key, active
):

    return update_note(
        profile_id, note_id,
        master_key, active=active
    )
