from modules.care_entries_repository import (
    add_entry,
    get_entries,
    get_entry,
    update_entry
)


def add_contact(profile_id, master_key, **fields):

    return add_entry(
        "contact", profile_id, master_key, **fields
    )


def get_contacts(
    profile_id, master_key, include_inactive=False
):

    return get_entries(
        "contact", profile_id,
        master_key, include_inactive
    )


def get_contact(profile_id, contact_id, master_key):

    return get_entry(
        "contact", profile_id, contact_id, master_key
    )


def update_contact(
    profile_id, contact_id, master_key, **fields
):

    return update_entry(
        "contact", profile_id,
        contact_id, master_key, **fields
    )


def set_contact_active(
    profile_id, contact_id, master_key, active
):

    return update_contact(
        profile_id, contact_id,
        master_key, active=active
    )
