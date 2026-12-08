"""The Tools menu: built from the catalogue, so a new item appears in the
menu, in the window and in docs/TOOLS.md at once.

``install(main_window, spec_file=..., open_spec=..., notify=...)`` adds a
Tools menu before Help (or at the end of the menu bar): "All tools…" opens
the Tools window at its overview; "Studies…" opens the Studies window
(``studyview``: the public studies and, once downloaded, the private
repository's); then one submenu per category with one action per item, each
opening the window at that item's page. Each window is made when first asked
for and kept (one per main window).
"""
from PyQt5 import QtWidgets

from . import catalog

STUDIES_TIP = ('The results and figures of the studies: those of docs/studies and, once you have downloaded it, '
               'those of the private repository LSS_Reader2-private (by invitation of the owner)')


def fill(menu, open_item, open_studies=None):
    """Add "All tools…", "Studies…" (when ``open_studies`` is given) and the
    category submenus to ``menu``; each tool action calls
    ``open_item(item_id)`` (None for the overview). Returns {item id, 'all'
    or 'studies': QAction}."""
    actions = {}
    act = menu.addAction('All tools…')
    act.setObjectName('actionToolsWindow')
    act.setToolTip('Every demonstration and figure generator of the repository, run from its current code '
                   '(docs/TOOLS.md)')
    act.setStatusTip(act.toolTip())
    act.triggered.connect(lambda _=False: open_item(None))
    actions['all'] = act
    if open_studies is not None:
        act = menu.addAction('Studies…')
        act.setObjectName('actionStudiesWindow')
        act.setToolTip(STUDIES_TIP)
        act.setStatusTip(STUDIES_TIP)
        act.triggered.connect(lambda _=False: open_studies())
        actions['studies'] = act
    menu.addSeparator()
    from . import packaged, sources
    for cat, name in catalog.CATEGORIES:
        members = [t for t in catalog.in_category(cat) if sources.offered(t, packaged())]
        if not members:
            continue
        sub = menu.addMenu(name)
        sub.setObjectName('menuTools_' + cat)
        sub.setToolTipsVisible(True)
        for t in members:
            a = sub.addAction(t.title + ('…' if t.kind != 'external' else ''))
            a.setObjectName('actionTool_' + t.id)
            a.setToolTip(t.demonstrates)
            a.setStatusTip(t.demonstrates)
            a.triggered.connect(lambda _=False, i=t.id: open_item(i))
            actions[t.id] = a
    menu.setToolTipsVisible(True)
    return actions


def install(main_window, spec_file=None, open_spec=None, notify=None, before=None):
    """Add the Tools menu to ``main_window``'s menu bar (before the menu
    ``before``, default the one titled Help). Returns the QMenu; the window,
    once opened, is ``main_window.toolsWindow``."""
    from . import window as tw
    bar = main_window.menuBar()
    menu = QtWidgets.QMenu('Tools', bar)
    menu.setObjectName('menuTools')
    host = tw.Host(spec_file=spec_file, open_spec=open_spec, notify=notify)
    main_window.toolsWindow = None

    def open_item(item_id):
        if main_window.toolsWindow is None:
            main_window.toolsWindow = tw.ToolsWindow(main_window, host)
            main_window.toolsWindow.resize(1400, 900)
        w = main_window.toolsWindow
        w.show_item(item_id)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    main_window.studiesWindow = None

    def open_studies():
        """The Studies window. In the reader, the clone chosen in it is kept through the reader's own preferences
        (setPreference), so that the reader's next save keeps it too; on another main window, in the
        preferences file."""
        from . import studyview
        if main_window.studiesWindow is None:
            reader = hasattr(main_window, 'setPreference') and hasattr(main_window, 'prefs')
            host = studyview.Host(
                chosen=(lambda: main_window.prefs.get('private_studies_dir')) if reader else None,
                choose=(lambda path: main_window.setPreference('private_studies_dir', path)) if reader else None,
                notify=notify)
            main_window.studiesWindow = studyview.StudiesWindow(main_window, host)
            main_window.studiesWindow.resize(1400, 900)
        w = main_window.studiesWindow
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    menu.toolActions = fill(menu, open_item, open_studies)
    menu.openItem = open_item
    menu.openStudies = open_studies
    if before is None:
        before = next((m for m in bar.findChildren(QtWidgets.QMenu)
                       if m.title().replace('&', '') == 'Help' and m.parent() is bar), None)
    if before is not None:
        bar.insertMenu(before.menuAction(), menu)
    else:
        bar.addMenu(menu)
    return menu
