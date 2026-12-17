# The tests' window cleanup freed combo-box popups on their own: an access violation (#759)

- **Date, who:** 2026-12-17, GUI manager. Found while doing #759, the issue on a Qt worker that segfaulted in CI's
  quick 4/4 on main after #756 (the per-spectrum centre-error fix), reported in
  `tests/test_ngui_experiments.py::test_the_view_menu_opens_it_on_the_open_file`.
- **Answer:**
  - The fault was in `tests/conftest.py`'s `free_windows`, while the test's main window was freed. That test opens
    the Experiment layout window from the View menu, as a child window of the main window.
  - Qt lists a combo box's popup list (a frame of type `Qt.Popup`, made the first time the list is used) among the
    top-level widgets. `free_windows` deleted each one on its own. The combo box keeps a plain pointer to it, so
    the next thing that touched the combo box (a style, a palette, its own deletion) read freed memory. The
    Experiment layout window leaves about a dozen such popups.
  - The main window's tab widgets were freed with `findChildren`, which also returned the child window's, before
    that window was closed. So its `closeEvent`, which stops its runs and timers, came after its pages were gone.
  - Now `free_windows` takes its windows from `conftest.windows_innermost_first`: no popups (they go with their
    widget), and each child window before its parent. A window frees only its own tab widgets. This extends #733's
    order (close, then the tab widgets, then the window) to child windows.
- **How it is known:**
  - A script, not committed: a lone `QComboBox` under `QT_QPA_PLATFORM=offscreen`, its list made, its popup
    deleted, then its style set. That was an access violation on every run; with the popup left alone, none.
  - Runs, not committed, of the View-menu test repeated in one file. Before: an access violation at the same line
    as CI's, once in 6 repeats in one process and once in 60 at `-n 4`. After the fix: none in 180 at `-n 4`. The
    crash is rare, so these counts only support the script above, which shows the cause every time.
  - Tests `tests/test_test_infrastructure.py::test_free_windows_frees_a_combo_boxs_popup_with_it_never_before`
    (the old `free_windows` freed the popup first) and
    `::test_free_windows_closes_a_child_window_before_any_of_its_tabs_is_freed`.
