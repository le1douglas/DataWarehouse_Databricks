"""The Quasar classes of a failure's status, one color per status wherever a failure shows: the grid's highlights, the
tooltip's status line, the load dialog's replaced rows."""

# a cell's highlight, stronger than a whole row's
CELL_CLASSES = {"fail": "bg-red-3", "warn": "bg-orange-2"}
ROW_CLASSES = {"fail": "bg-red-1", "warn": "bg-orange-1"}
# a status written as text: the highlights' colors, dark enough to read
TEXT_CLASSES = {"fail": "text-red-8", "warn": "text-orange-9"}
