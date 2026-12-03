from uuid import UUID


WM_WTSSESSION_CHANGE = 0x02B1
WM_POWERBROADCAST = 0x0218

WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8

PBT_APMSUSPEND = 0x4
PBT_APMRESUMESUSPEND = 0x7
PBT_APMRESUMEAUTOMATIC = 0x12
PBT_POWERSETTINGCHANGE = 0x8013

GUID_CONSOLE_DISPLAY_STATE = UUID(
    "6fe69556-704a-47a0-8f24-c28d936fda47"
)


def lock_reason(message, wparam, display_state=None):

    if message == WM_WTSSESSION_CHANGE:

        if wparam in (
            WTS_SESSION_LOCK,
            WTS_SESSION_UNLOCK
        ):
            return "Sejf zablokowano z powodu blokady ekranu."

    if message == WM_POWERBROADCAST:

        if wparam in (
            PBT_APMSUSPEND,
            PBT_APMRESUMESUSPEND,
            PBT_APMRESUMEAUTOMATIC
        ):
            return "Sejf zablokowano z powodu uśpienia komputera."

        if (
            wparam == PBT_POWERSETTINGCHANGE
            and display_state == 0
        ):
            return "Sejf zablokowano z powodu wygaszenia ekranu."

    return None
