"""What a list item stands for (the scan and image lists, the Ref Qz list), kept as item data: the roles and the helpers
that read them (moved here from mainwindow.py, #525, so that the window's modules share them; importable from mainwindow
as before)."""
# What a list item stands for is kept as item data, not read back from its text (the
# fragility audit, 2026-11-24): the displayed text can change (the GUI overhaul) without
# breaking any lookup. The text is still read when an item lacks the data.
from PyQt5.QtCore import Qt as _QtNS
SCAN_ROLE=_QtNS.UserRole           # scan and image lists: the scan number
FRAME_ROLE=_QtNS.UserRole+1     # image list: the frame's number (F# for images, mS# for MCA points)
LABEL_ROLE=_QtNS.UserRole+2     # image list: (scan label, frame label), e.g. ('S# 12', 'F# 3'), for file names
QZ_ROLE=_QtNS.UserRole+3        # Ref Qz list: the Qz of the row


def itemScan(item):
    """The scan number of a scan- or image-list item."""
    v=item.data(SCAN_ROLE)
    return int(v) if v is not None else int(str(item.text()).split()[1])


def itemFrame(item):
    """The frame number of an image-list item ('F# 3' or 'mS# 3' -> 3)."""
    v=item.data(FRAME_ROLE)
    return int(v) if v is not None else int(str(item.text()).split('\t')[1].split('#')[1])


def itemLabels(item):
    """(scan label, frame label) of an image-list item, as written in file names."""
    v=item.data(LABEL_ROLE)
    if v is not None:
        return str(v[0]),str(v[1])
    t=str(item.text()).split('\t')
    return t[0],t[1]


def itemQz(item):
    """The Qz of a Ref Qz list row."""
    v=item.data(QZ_ROLE)
    return float(v) if v is not None else float(str(item.text()).split()[1])


def tagImageItem(item,scan,frame,frame_label):
    item.setData(SCAN_ROLE,int(scan))
    item.setData(FRAME_ROLE,int(frame))
    item.setData(LABEL_ROLE,('S# %d' % int(scan),frame_label))
    return item
