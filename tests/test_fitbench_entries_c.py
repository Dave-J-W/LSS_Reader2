# tests/test_fitbench_entries_c.py
import csv
import glob
import os

from fitbench import studies

STUDY_IDS = ('shootout', 'shootout_measured', 'shootout_pymca_settings', 'larch_kev', 'blanks', 'real_series',
             'scatter_models', 'line_shapes', 'scatter_energy', 'tuning_synthetic', 'tuning_real',
             'fairness_probes', 'series_step', 'pathologies', 'replicates', 'walkthrough', 'mca_fit_gauntlet')


def test_study_ids():
    assert tuple(s.id for s in studies.STUDIES) == STUDY_IDS


def test_tools_results_and_docs_exist():
    for s in studies.STUDIES:
        for p in s.tools + s.results + s.docs:
            assert os.path.exists(p), (s.id, p)


def test_methods_match_the_committed_scores():
    for s in studies.STUDIES:
        found = set()
        for folder in s.results:
            for f in glob.glob(os.path.join(folder, '**', 'scores.csv'), recursive=True):
                with open(f, encoding='utf-8') as fh:
                    found |= {r['method'] for r in csv.DictReader(fh) if r.get('method')}
        if found:
            assert set(s.methods) == found, (s.id, sorted(found ^ set(s.methods)))
