"""Help › Documentation and Help › About, shared by both windows (the Help gap, 2026-12-24): moved out of
MainWindow.showDocumentation and showAbout, which call them, so that the Experiment layout's Help menu does the
same. ``resource`` is passed in, so each window's own (and a test's stand-in for it) is the one used."""
import os
import sys
import time

DOCS_URL = 'https://github.com/Dave-J-W/LSS_Reader2/blob/main/docs/manual/quick_start.md'


def documentation_url(resource):
    """The quick-start guide, the first part of the manual (owner, 2026-11-23, Q-UI-A12: "the scripting guide for
    now, the manual when it exists"; 2.0's guide, 2026-11-26): the local file when present, else its page on GitHub
    (a packaged build carries no docs folder)."""
    from PyQt5.QtCore import QUrl
    path = resource(os.path.join('docs', 'manual', 'quick_start.md'))
    return QUrl.fromLocalFile(path) if os.path.exists(path) else QUrl(DOCS_URL)


def open_documentation(resource, notify):
    """Open the guide (``documentation_url``) in the system's viewer; when it cannot be opened, ``notify(text)``
    says where it is. Returns the QUrl."""
    from PyQt5.QtGui import QDesktopServices
    url = documentation_url(resource)
    if not QDesktopServices.openUrl(url):
        notify('Could not open the documentation; it is at %s' % url.toString())
    return url


def about_text(resource):
    """The About box's text: the version, the commit and its time (owner, 2026-12-09), or the newest file date when
    the commit can't be told (a packaged build holds no .py files: dated by its .ui file and logo, or the
    executable), and the copyright."""
    import lss_core
    from lss_core import buildinfo
    built = buildinfo.describe()
    if built is not None:
        when = 'Commit: ' + built
    else:
        cwd = os.path.dirname(resource('mainwindow.py'))
        files = ['mainwindow.py', 'mainwindow.ui', 'LSS_Reader.py', 'mca_routines.py', 'mplwidget.py',
                 'spec_routines.py', 'TwoDDetector.py', 'logo.png']
        fname = [cwd + '/' + f for f in files if os.path.exists(cwd + '/' + f)]
        updated = max([os.path.getmtime(f) for f in fname] or [os.path.getmtime(sys.executable)])
        when = 'Last Update: ' + time.strftime("%m/%d/%Y %I:%M:%S %p", time.localtime(updated))
    return ('LSS-Reader\n Version: ' + lss_core.__version__ + '\n' + when + '\nCopyright belongs to:\n\tWei Bu '
            '<weibu1977@gmail.com>\n\tMrinal K Bera <nayanbera@gmail.com>')
