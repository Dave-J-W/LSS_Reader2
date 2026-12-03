# The experiment layout's Reflectivity is functional; the Fusion style outlived its window

- **Date, who:** 2026-12-03, GUI manager (asked by the owner on 2026-12-02 for #399: "turn the new experiment
  layout into something functional that I can do immersive testing on")
- **Answer:**
  - `expgui/refl.py` holds one model, `ReflModel`, over `lss_core.Experiment`, and the four Reflectivity pages
    on top of it. A reduction runs in a worker thread. A result is auto-saved to the workbook in the output
    folder, never beside the data. The other five experiments stay mock pages.
  - Both hierarchies hold the same page objects.
  - Reduce on arrival for real files belongs to another session. Its hook is `ReflModel.reduce_series`.
  - The owner's choices of 2026-12-02 were: one experiment, polished; its own window; both hierarchies kept,
    switchable.
- **A crash found on the way:**
  - What happened: deleting the window was an access violation once a matplotlib `NavigationToolbar2QT` was in
    it.
  - Cause: `ngui/theme.apply` made the Fusion style a child of the window. Children are deleted in creation
    order, so the style went first, and the toolbar's buttons then unpolished against a deleted style.
  - Fix: the style is now parented to the application and deleted when the window is destroyed. The same applies
    to the ngui window.
- **How it is known:**
  - tests `tests/test_expgui_refl.py`: the result equals the script's, the workbook and the export are written,
    every page works in both hierarchies, and no exceptions are raised;
  - teardown was bisected in a script: crashes with the toolbar, does not with a plain `QToolBar`, does not
    after the fix;
  - the public NX school file was run by hand through `python -m expgui`: its fullest reflectivity series was
    reduced (87 points) and saved, with no exceptions, and screenshots were checked.
- **Numbers that changed:** none. The pages call the reduction the reader already has.
