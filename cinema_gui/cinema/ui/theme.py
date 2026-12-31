"""Colours and fonts. Change the look of the whole app from here."""

BACKGROUND = "#10002B"       # main background
SIDEBAR = "#180636"
SURFACE = "#1E0A40"          # cards and panels
RAISED = "#3C096C"           # second buttons and input boxes
LINE = "#4A2A7A"
TEXT = "#F5F0FF"
MUTED = "#B9A9D6"

PRIMARY = "#C7F464"          # lime: the main action on a screen
PRIMARY_HOVER = "#E0FFB5"
ACCENT = "#7B2CBF"           # violet: what is selected
PINK = "#FF4FA0"             # the neon of the logo, used for VIP
STAR = "#FFC93C"
DANGER = "#D42A45"           # red: cancelling and deleting
DANGER_HOVER = "#EF4560"
ERROR = "#FF9DB0"            # error text on a dark background

# The chairs are PNG files. If these change, run tools/make_assets.py with the new colours.
SEAT_AVAILABLE = "#2FBF6B"
SEAT_BOOKED = "#E23650"
SEAT_SELECTED = "#FFC93C"
SEAT_CLOSED = "#6A5E7D"

DISPLAY = "Bahnschrift SemiBold Condensed"      # condensed, like cinema signs
BODY = "Segoe UI"

HERO = (DISPLAY, 44)
TITLE = (DISPLAY, 32)
HEADING = (DISPLAY, 22)
SUBHEADING = (BODY, 15, "bold")
NORMAL = (BODY, 14)
STRONG = (BODY, 14, "bold")
SMALL = (BODY, 12)
