"""Labels and tooltips of the Tools window, in one place: the window uses
them and ``render`` lists them in docs/TOOLS.md, so the page describing the
controls is made from the same strings (rules 9 and 11 of AGENTS.md: short
labels, the why in tooltips, a trail for the manual)."""

CONTROLS = (
    # (attribute of ToolPage or ToolsWindow, label, tooltip)
    ('tree', 'Items', 'Every demonstration and figure generator of the repository, by menu.'),
    ('variationCombo', 'Settings', 'The defaults, or a variation the documents describe; choosing one fills the '
                                   'form.'),
    ('sourceButton', 'Source', 'Open the document the chosen variation comes from (its passage is the text after # in the variation\'s tooltip).'),
    ('form', 'Options', "The script's own options; an empty field uses the script's default."),
    ('freeEdit', 'Arguments', 'Arguments typed as on the command line (scripts without options).'),
    ('specButton', 'Open file', "Put the SPEC file open in the reader into the SPEC field."),
    ('needLabel', 'Data', 'What data the run reads.'),
    ('sourceButtons', '', 'Where the data comes from; the choice fills the form.'),
    ('sourceLabel', '', 'The data this run will read, or why the choice cannot be used (then nothing runs).'),
    ('timeLabel', '', 'How long a run with these settings took when it was measured; while it runs, the time so far.'),
    ('quickButton', 'Quick look', 'Choose the variation that gives a quick look (fewer replicates or a smoke '
                                  'run) instead of the full run.'),
    ('commandEdit', 'Command', 'The exact command the run executes from the repository root: copy it to rerun the '
                               'same thing in a terminal.'),
    ('runButton', 'Run', 'Runs the script as it is now, in its own process and its own new folder.'),
    ('stopButton', 'Stop', 'Stop the running script.'),
    ('repoCheck', 'Replace the committed products', "Writes into the folders of this item's committed products "
                                                    'instead of a run folder.'),
    ('statusLabel', '', 'Whether the committed products are older than the code that makes them.'),
    ('docsBox', 'Docs', 'The documents that explain this item; each button opens one.'),
    ('log', 'Output', 'What the script prints, as it runs.'),
    ('runCombo', 'Show', 'Which products to show: a run of this item (newest first) or the committed products in '
                         'the repository.'),
    ('compareCombo', 'Compare with', 'Shows a second set beside the first: the committed products or an earlier '
                                     'run.'),
    ('diffCheck', 'Differences', 'Show where the two images differ (white) instead of the second image.'),
    ('compareAllButton', 'Compare all', 'Compare every image of the shown set with its counterpart and list which '
                                        'are the same, which differ (by how many pixels) and which are new.'),
    ('fileList', 'Files', 'The images and text files of the shown set; = same as the compared set, ≠ different, '
                          '+ not in the compared set.'),
    ('openFolderButton', 'Folder', 'Open the shown folder in the file manager.'),
    ('openSpecButton', 'Open in the reader', 'Open the SPEC file this run wrote in the reader.'),
    ('developerCheck', 'Developer', "Shows the developer's controls: the committed products, their staleness and "
                                    'the comparison of runs.'),
)

TIPS = {name: tip for name, _, tip in CONTROLS}
# the controls whose long explanation is an entry of the manual's Addendum (the others have no more to say)
KEYS = {
    'tree': 'tools.window-items', 'variationCombo': 'tools.window-settings', 'form': 'tools.window-options',
    'needLabel': 'tools.window-data', 'sourceButtons': 'tools.window-data-source', 'timeLabel': 'tools.window-time',
    'runButton': 'tools.window-run', 'repoCheck': 'tools.window-replace-products',
    'statusLabel': 'tools.window-status', 'compareCombo': 'tools.window-compare-with',
    'developerCheck': 'tools.window-developer',
}
LABELS = {name: label for name, label, _ in CONTROLS}

DATA = {
    'synthetic': 'synthetic data (public)',
    'public': 'public data (NX school or committed tables)',
    'any': 'NX school by default; any SPEC file',
    'private': 'private data (not in the repository)',
}
